"""One native Kael turn. Attribute proposals to the original child, never to a summary."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from .changes import MAX_EDITS, WorkError, materialize
from .work_access import account_event

MODEL = "gpt-6-luna"


def assignment(writable):
    if writable:
        return ("Kael, delegate this scoped proposal once to Kovan using native spawn_agent "
                "with agent_type kovan and fork_turns none. The user need not name Kovan. "
                "Only Kovan may submit a patch. Respect prohibitions and report blocked work.")
    return ("Advisory only. Explain existing code directly. Delegate any authorized code example "
            "to Kovan. Never request a managed patch or broaden the file scope.")


def require(condition, message="Incomplete native session evidence. No patch exported."):
    if not condition:
        raise WorkError(message)


def check_sandbox(sandbox):
    """Require the protection fields. Additional inert metadata is not a permission."""
    require(isinstance(sandbox, dict) and sandbox.get("type") == "readOnly"
            and sandbox.get("networkAccess") is False,
            "Codex must confirm read-only access with networking disabled.")
    for key, value in sandbox.items():
        if key not in ("type", "networkAccess"):
            require(value is None or value is False or value == [] or value == {},
                    "Unknown active sandbox capability. Check the Codex permission profile.")


def render(root, renderer, writable, *, limited=False):
    models, _, adapters, identities, roles = renderer.checked_sources(root)
    efforts = renderer.EXPERIMENTAL_EFFORTS
    require("codex" in adapters and roles == {"kael", *efforts}
            and models["families"]["luna"]["codex"] == MODEL
            and (set(efforts.values()) | {"low"}) <= set(models["efforts"]["codex"][MODEL]),
            "The shared Codex role or model roster is incompatible.")
    adapter = root / "olympus/harnesses/codex"

    def instructions(role, template, **values):
        source = adapter / template
        body = renderer.read_text(root / "olympus/roles" / f"{role}.md").strip()
        require(body, "Empty Core role.")
        return renderer.replace_tokens(renderer.read_text(source), dict(role=body, **values), source)

    authority = renderer.read_text(root / "olympus/policies/authority.md").partition("\n\n")[2].partition("\n\n")[0]
    require(all(f"**{key}**" in authority for key in ("ALLOW", "ASK", "DENY")))
    if limited:
        efforts = {"kovan": efforts["kovan"]}
    roster = "\n".join(f"- {role} ({identities[role]})" for role in efforts)
    files = {"AGENTS.md": instructions("kael", "work.md", authority=authority, roster=roster,
                                       code_authorship=renderer.read_text(adapter / "code-authorship.md").strip(),
                                       assignment=assignment(writable))}
    for role, effort in efforts.items():
        operation = "Read and advise only. You cannot submit a proposal."
        if role == "kovan" and writable:
            operation = (
                "For implementation, after reading sources call olympus.propose once with all edits. "
                "In Code Mode use tools.olympus__propose({edits: [{file, search, replace}]}). "
                "Use unique literal original fragments with enough context. Fix a rejected anchor only if asked "
                "by the tool. On success report the changes. Do not repeat a successful submission."
            )
        files[f".codex/agents/{role}.toml"] = renderer.codex_agent(
            name=role, description=identities[role],
            developer_instructions=instructions(role, "work-specialist.md", identity=identities[role],
                                                  operation=operation),
            model=MODEL, model_reasoning_effort=effort)
    return files


def _object(**properties):
    return dict(type="object", properties=properties, required=list(properties), additionalProperties=False)


def tools(writable):
    read = dict(type="object", additionalProperties=False, properties={
        "file": {"type": "string"}, "offset": {"type": "integer", "minimum": 0},
        "diff": {"type": "boolean"}})
    operations = [dict(type="function", name="read_sources", deferLoading=False,
                       description="Read the task and snapshot. Optional file, character offset or diff=true.",
                       inputSchema=read)]
    if writable:
        string = {"type": "string"}
        edit = _object(file=string, search=string, replace=string)
        operations.append(dict(
            type="function", name="propose", deferLoading=True,
            description=("Kovan only. Submit one batch of literal search/replace edits for human review. "
                         "Use exact editable file names, LF, non-overlapping unique searches in the original. "
                         "For new or empty files use empty search and the full content as replace."),
            inputSchema=_object(edits=dict(type="array", items=edit, minItems=1, maxItems=MAX_EDITS))))
    return [dict(type="namespace", name="olympus", description="Approved project snapshot.", tools=operations)]


@dataclass(frozen=True)
class ProposalReceipt:
    worker: str
    call: str
    binding: tuple
    sha256: str


class Session:
    budget = None
    trial = None
    turn_requested = False
    recheck = None

    def __init__(self, sources, task, efforts):
        self.sources = sources
        self.task = task
        self.efforts = efforts
        self.writable = any(x.mode != "context" for x in sources.values())
        self.roles = {}
        self.spawned = {}
        self.turns = {}
        self.answers = {}
        self.finished = set()
        self.calls = {}
        self.readers = {}
        self.patch = None
        self.receipt = None
        self.changed = []
        self.rejections = 0

    def start(self, client, project, provider):
        self.client = client
        self.project = project
        self.provider = provider
        # No thread or dynamic tools until the isolated directory and active backend are verified.
        # Repeat after thread creation to catch drift before exposing the task.
        client.check_project(project, provider, specialists=self.writable)
        reply = client.rpc("thread/start", cwd=str(project), modelProvider=provider, model=MODEL,
                           allowProviderModelFallback=False, approvalPolicy="never", ephemeral=True,
                           developerInstructions=("Use the project Olympus roles. Only the primary thread is Kael. "
                                                  "Primary thread only: " + assignment(self.writable)),
                           dynamicTools=tools(self.writable))
        check_sandbox(reply.get("sandbox"))
        require(reply.get("approvalPolicy") == "never" and reply.get("model") == MODEL
                and reply.get("modelProvider") == provider, "Unexpected model, provider or approval policy.")
        self.parent = reply["thread"]["id"]
        self.session = reply["thread"]["sessionId"]
        require(self.parent and self.session)
        client.check_hooks(threadId=self.parent)
        self.roles[self.parent] = "kael"
        self.identity(self.parent)
        client.check_project(project, provider, specialists=self.writable)
        client.check_servers()
        mode = ("A reviewable proposal was requested. Only Kovan can submit one." if self.writable
                else "Advisory task only. No changes.")
        request = f"{mode} Read the scoped snapshot via olympus.read_sources.\n\n{self.task}"
        self.recheck()
        self.turn_requested = True
        reply = client.rpc("turn/start", threadId=self.parent,
                           input=[{"type": "text", "text": request, "text_elements": []}])
        self.root_turn = reply["turn"]["id"]
        while self.parent not in self.finished:
            self.observe(client.next_event(self))
        self.require_completion()
        return self

    def require_completion(self):
        require(self.turn_requested and self.finished == set(self.roles) == set(self.turns)
                == set(self.answers) == {self.parent, *self.spawned}
                and not self.calls, "A specialist or tool did not close. No patch exported.")
        require(self.readers, "No agent read the selected sources.")
        if self.writable:
            require(self.patch and self.receipt, "Kovan did not submit a valid proposal. No project file was changed.")
            tid, call = self.receipt.worker, self.receipt.call
            require(tid in self.spawned and self.roles[tid] == "kovan" and call
                    and self.receipt == self._receipt(tid, call), "The original Kovan proposal could not be verified.")
        else:
            require(self.patch is None and self.receipt is None)

    def _receipt(self, tid, call):
        binding = (self.session, self.parent, self.root_turn, self.turns[tid], self.task,
                   tuple(self.sources.items()), tuple(self.changed))
        return ProposalReceipt(tid, call, binding, hashlib.sha256(self.patch).hexdigest())

    def identity(self, tid, *, active=False):
        meta = self.client.rpc("thread/read", threadId=tid)["thread"]
        require(meta["id"] == tid and meta["sessionId"] == self.session and meta["ephemeral"] is True
                and Path(meta["cwd"]) == self.project and meta["model"] == MODEL
                and meta["modelProvider"] == self.provider)
        if active:
            require(meta["status"]["type"] == "active")
        if tid == self.parent:
            require(meta["parentThreadId"] is None and meta["reasoningEffort"] == "low")
            return
        spawn = self.spawned[tid]
        source = meta["source"]["subAgent"]["thread_spawn"]
        role = meta["agentRole"]
        require(role in self.efforts and source["agent_role"] == role
                and meta["parentThreadId"] == source["parent_thread_id"] == self.parent
                and source["depth"] == 1 and type(source["depth"]) is int
                and source["agent_path"] == spawn["agentPath"] and spawn["model"] == MODEL
                and spawn["reasoningEffort"] == meta["reasoningEffort"] == self.efforts[role],
                "Cannot verify the assigned native specialist.")
        if tid in self.roles:
            require(self.roles[tid] == role)
        else:
            require(role not in self.roles.values(), "Repeated specialist in a single task.")
            self.roles[tid] = role

    def observe(self, event):
        method = event["method"]
        data = event["params"]
        account_event(method, data, MODEL)
        tid = data.get("threadId")
        require("id" not in event or method == "item/tool/call", "Unexpected request for an external effect.")
        if self.budget and method in {"hook/started", "hook/completed"}:
            require(tid in self.turns and self.turns[tid] == data["turnId"])
            self.budget.observe(method, data)
            return
        require(method not in {"error", "hook/started", "thread/compacted"}, "Native turn interrupted.")
        if method == "turn/started":
            turn = data["turn"]["id"]
            require(tid not in self.turns and turn and turn not in self.turns.values())
            if tid == self.parent:
                require(turn == self.root_turn)
            else:
                require(tid in self.spawned)
                self.identity(tid)
            self.turns[tid] = turn
        elif method == "turn/completed":
            require(tid in self.turns and tid not in self.finished
                    and data["turn"]["id"] == self.turns[tid] and data["turn"]["status"] == "completed"
                    and tid in self.answers and not any(key[0] == tid for key in self.calls),
                    "Native turn did not finish with an original answer.")
            self.finished.add(tid)
        elif method in ("item/started", "item/completed", "item/tool/call"):
            require(tid in self.turns and tid not in self.finished and data["turnId"] == self.turns[tid])
            if method == "item/tool/call":
                self.dispatch(event)
            else:
                self.item(tid, data["item"], method == "item/completed")

    def item(self, tid, item, completed):
        kind = item["type"]
        if kind == "agentMessage":
            if completed and item.get("phase") != "commentary":
                require(item["text"].strip() and tid not in self.answers)
                self.answers[tid] = item["text"]
        elif kind == "subAgentActivity":
            require(tid == self.parent)
            if completed and item["kind"] == "started":
                child = item["agentThreadId"]
                require(child and child != tid and child not in self.spawned
                        and len(self.spawned) < len(self.efforts))
                self.spawned[child] = item
        elif kind == "collabAgentToolCall":
            require(tid == self.parent and item["senderThreadId"] == tid
                    and item["tool"] in {"wait", "listAgents", "spawnAgent"})
        elif kind == "dynamicToolCall":
            key = (tid, item["id"])
            stamp = (item["namespace"], item["tool"], item["arguments"])
            if not completed:
                require(key not in self.calls and item["status"] == "inProgress")
                self.calls[key] = (stamp, None)
            else:
                expected, delivered = self.calls.pop(key)
                require(expected == stamp and delivered is not None
                        and item["success"] is delivered and item["status"] == ("completed" if delivered else "failed"))
        else:
            require(kind in {"userMessage", "reasoning", "plan"}, "Unsupported native operation. Session stopped.")

    def read(self, tid, args):
        require(isinstance(args, dict) and set(args) <= {"file", "offset", "diff"})
        name = args.get("file")
        offset = args.get("offset", 0)
        require(type(offset) is int and offset >= 0 and type(args.get("diff", False)) is bool)
        size = 8000
        if args.get("diff"):
            require(self.patch and name is None, "No proposal available to read.")
            diff = self.patch.decode()
            result = {"proposedDiff": diff[offset:offset + size]}
            if offset + size < len(diff):
                result["nextOffset"] = offset + size
            return result
        require(name is None or name in self.sources, "File not in the approved snapshot.")
        require(name or offset == 0)
        batch = [self.sources[name]] if name else self.sources.values()
        files = []
        for source in batch:
            row = {"file": source.name, "access": source.mode, "characters": len(source.text)}
            if size > 0:
                text = source.text[offset:offset + size]
                row["text"] = text
                if text or not source.text:
                    self.readers.setdefault(tid, set()).add(source.name)
                if offset + size < len(source.text):
                    row["nextOffset"] = offset + size
                size -= len(text)
            else:
                row["nextOffset"] = 0
            files.append(row)
        return {"task": self.task, "sources": files, "hasProposal": self.patch is not None}

    def dispatch(self, event):
        data = event["params"]
        tid = data["threadId"]
        key = (tid, data["callId"])
        stamp, delivered = self.calls[key]
        args = data["arguments"]
        require(stamp == (data["namespace"], data["tool"], args) and data["namespace"] == "olympus"
                and delivered is None and data["supportedResultFormat"] == "structuredContent")
        self.identity(tid, active=True)
        require(callable(self.recheck), "Missing check for the approved task.")
        self.recheck()
        if data["tool"] == "read_sources":
            result = dict(success=True, structuredContent=self.read(tid, args))
        else:
            require(data["tool"] == "propose" and self.writable and self.roles[tid] == "kovan"
                    and tid in self.readers and set(args) == {"edits"} and self.patch is None,
                    "Only the assigned Kovan can submit one batch after reading the snapshot.")
            try:
                patch, updated = materialize(self.sources, args["edits"])
                require(set(updated) <= self.readers[tid], "Read each affected source before proposing a change.")
            except WorkError as exc:
                require(not self.budget or self.budget.limits is None,
                        "Rejected proposal. Budgeted work stops without a retry.")
                self.rejections += 1
                require(self.rejections <= 1, "Kovan could not produce unambiguous edits.")
                result = dict(success=False, errorMessage=str(exc))
            else:
                self.patch, self.changed = patch, list(updated)
                self.receipt = self._receipt(tid, data["callId"])
                if self.trial is not None:
                    self.trial.capture(self, updated)
                result = dict(success=True, structuredContent=dict(
                    proposed=self.changed, sha256=self.receipt.sha256, applied=False))
        self.calls[key] = (stamp, result["success"])
        self.client.send(id=event["id"], result=result)
