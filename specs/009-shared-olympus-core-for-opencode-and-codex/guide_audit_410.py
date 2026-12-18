"""Inspect isolated Codex 0.179.0 request construction. No external model."""

import hashlib
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

CASES = (
    "baseline",
    "missing",
    "override",
    "short",
    "nested",
    "global",
    "developer",
    "global-override",
    "disabled",
)
ROOT = "GUIDE_ROOT_OVERRIDE_410"
NESTED = "GUIDE_NESTED_410"
GLOBAL = "GUIDE_GLOBAL_410"
GLOBAL_OVERRIDE = "GUIDE_GLOBAL_OVERRIDE_410"
DEVELOPER = "Host verified the root AGENTS.md. Use the supplied project instructions. No discovery tool is needed."


class DiscoveryDenied(Exception):
    """Pinned Windows sandbox rejected nested discovery before submission."""


def nested_denial(message):
    error = message["error"]
    return (
        message.get("id") == 11
        and error["code"] == -32603
        and "failed to load AGENTS.md" in error["message"]
        and "os error 5" in error["message"]
    )


def prepare(case, project, client, cfg):
    assert case in CASES
    guide = project / "AGENTS.md"
    cwd = project
    if case == "missing":
        guide.rename(project / "not-a-guide.txt")
    elif case == "override":
        (project / "AGENTS.override.md").write_text(ROOT)
    elif case in ("short", "disabled"):
        limit = 512 if case == "short" else 0
        cfg = cfg.replace(
            "project_doc_max_bytes = 32768", f"project_doc_max_bytes = {limit}"
        )
    elif case == "nested":
        cwd = project / "child"
        cwd.mkdir()
        (cwd / "AGENTS.md").write_text(NESTED)
    elif case in ("global", "global-override"):
        (client / "AGENTS.md").write_text(GLOBAL)
        if case == "global-override":
            (client / "AGENTS.override.md").write_text(GLOBAL_OVERRIDE)
    return cfg, cwd


def probe(case, cwd, requests, guide, **transport):
    from olympus.harnesses.codex import kovan

    host = runpy.run_path(str(Path(__file__).with_name("supervisor_410.py")))
    base, prompt = host["FIFTH_BASE"], host["FIFTH_PROMPT"]
    audit = {}
    inventory = transport["inventory"]()
    if case == "baseline":
        manifest = json.dumps(inventory, sort_keys=True).encode()
        assert (
            hashlib.sha256(manifest).hexdigest()
            == "68f26a9ed64ed533d7aca974bfe90323eab40939e89bf1b9582b527d76f31320"
        )
    rpc = transport["rpc"]
    try:
        if case == "baseline":
            host["launch_fifth"](provider="offline", audit=audit, **transport)
        else:
            # Discovery controls intentionally change the fixture and use the
            # offline-only entry. Never relax the actual launch manifest pin.
            r = rpc(
                11,
                "thread/start",
                baseInstructions=base,
                cwd=str(cwd),
                modelProvider="offline",
                model="gpt-6-luna",
                allowProviderModelFallback=False,
                approvalPolicy="never",
                dynamicTools=[kovan.TOOL],
                **({"developerInstructions": DEVELOPER} if case == "developer" else {}),
            )
            host["supervise"](
                provider="offline",
                audit=audit,
                r=r,
                prompt=prompt,
                host_references=True,
                attempt="guide-control",
                **transport,
            )
    except DiscoveryDenied:
        assert (
            case == "nested"
            and not requests
            and not (transport["lab"] / "admitted").exists()
        )
        print("guide410 nested discovery_denied_before_turn")
        return
    except RuntimeError as exc:
        if str(exc) != "ended_before_dispatch":
            raise
    else:
        raise AssertionError("unexpected acceptance")
    assert len(requests) == audit["admitted"] == 1 and audit["accounted"]
    assert audit["roles"] == ["kael"] and not audit["denials"] and not audit["halt"]
    assert audit["root"]["answer"]["reported_reason"] == "GUIDE"
    inspect_request(requests[0], case, guide, base, prompt)


def inspect_request(data, case, guide, base, prompt):
    messages = [
        (x["role"], part["text"])
        for x in data["input"]
        if x["type"] == "message"
        for part in x["content"]
        if "text" in part
    ]
    assert (
        hashlib.sha256(guide.encode()).hexdigest()
        == "944d19ba065e8a82e87bc9e4e2f0fcfeabf917fd6af32de6ae0c8db4b43ca4a3"
    )
    assert (
        hashlib.sha256(prompt.encode()).hexdigest()
        == "a238c0f3b61b64bedcf9e6896adc87f7afa00ba69d52d188cdcd1fc7ec3d2fe5"
    )
    assert messages[0] == ("developer", base) and messages[-1] == ("user", prompt)
    assert messages.count(("developer", base)) == messages.count(("user", prompt)) == 1
    first_user = next(i for i, (role, _) in enumerate(messages) if role == "user")
    assert all(role == "developer" for role, _ in messages[:first_user])
    assert all(role == "user" for role, _ in messages[first_user:])
    assert any("<multi_agent_mode>" in t for _, t in messages[:first_user])
    assert any("<multi_agent_role>" in t for _, t in messages[:first_user])
    assert any("<permissions instructions>" in t for _, t in messages[:first_user])
    assert (("developer", DEVELOPER) in messages) == (case == "developer")
    if case == "developer":
        assert messages[1] == ("developer", DEVELOPER)
    blocks = [(r, t) for r, t in messages if t.startswith("# AGENTS.md instructions")]
    assert len(blocks) == (0 if case in ("missing", "disabled") else 1)
    body = ""
    if blocks:
        ((role, wrapped),) = blocks
        assert role == "user" and messages[first_user] == (role, wrapped)
        body = (
            wrapped.split("<INSTRUCTIONS>", 1)[1].split("</INSTRUCTIONS>", 1)[0].strip()
        )
    assert any("<environment_context>" in t for _, t in messages[first_user:-1])
    if case in ("baseline", "developer"):
        assert body == guide.strip()
    elif case == "override":
        assert body == ROOT
    elif case == "short":
        assert body == guide.encode()[:512].decode().strip()
    elif case in ("global", "global-override"):
        marker = GLOBAL if case == "global" else GLOBAL_OVERRIDE
        assert body.startswith(marker) and body.endswith(guide.strip())
        assert (GLOBAL in body) == (case == "global")
    elif case == "nested":
        assert body.startswith(guide.strip()) and body.endswith(NESTED)
    full = sum(t.count(guide.strip()) for _, t in messages)
    assert full == int(
        case in ("baseline", "developer", "global", "global-override", "nested")
    )
    print(
        "guide410",
        case,
        "developer_parts",
        first_user,
        "user_parts",
        len(messages) - first_user,
        "guide_body_bytes",
        len(body.encode()),
        "complete_copies",
        full,
    )


if __name__ == "__main__":
    if not __debug__ or os.name != "nt":
        raise SystemExit("Windows and assertions required")
    env = {k: v for k, v in os.environ.items() if not k.startswith("OLYMPUS_410_")}
    for case in CASES:
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                str(Path(__file__).with_name("native_identity_410.py")),
                "--editor",
                "team",
            ],
            env=dict(env, OLYMPUS_410_GUIDE=case),
            stdout=subprocess.PIPE,
            text=True,
            check=True,
            timeout=60,
        )
        (line,) = [s for s in proc.stdout.splitlines() if s.startswith("guide410 ")]
        print(line, flush=True)
