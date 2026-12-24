"""Reviewable development tasks on an existing codebase, separate from project installation."""

import json
from pathlib import Path
import tempfile
import unicodedata

from ... import readiness
from . import work_client
from .changes import WorkError, revision, snapshot
from .work_budget import Budget
from .work_session import MODEL, Session, render, require


def _export(patch):
    parent = Path(tempfile.mkdtemp(prefix="olympus-review-"))
    path = parent / "changes.patch"
    try:
        with path.open("xb") as stream:
            stream.write(patch)
    except OSError:
        path.unlink(missing_ok=True)
        parent.rmdir()
        raise
    return path


def _check_workspace(project, files, writable, renderer):
    """Compare the private launch tree with the in-memory render, never a disk manifest."""
    for directory, children in ((".", {".git", ".codex", "AGENTS.md"}), (".git", set()),
                                (".codex", {"agents"})):
        path = project / directory
        renderer._validate_output_path(path, directory=True)
        require({p.name for p in path.iterdir()} == children,
                "Unexpected project configuration or instruction override. Check the isolated work directory.")
    agents = project / ".codex/agents"
    renderer._validate_output_path(agents, directory=True)
    present = {p.name for p in agents.iterdir()}
    expected = {Path(name).name for name in files if name.startswith(".codex/agents/")}
    require(present <= expected, "Unexpected or duplicate specialist in the isolated Codex roster.")
    require(not writable or "kovan.toml" in present,
            "Kovan is missing. Restore the specialist before requesting a proposal.")
    for name, content in files.items():
        if name != "AGENTS.md" and Path(name).name not in present:
            continue  # An absent advisory role cannot invalidate an independent read.
        path = project / name
        renderer._validate_output_path(path, directory=False, boundary=project)
        expected_bytes = content.encode()
        with path.open("rb") as stream:
            require(stream.read(len(expected_bytes) + 1) == expected_bytes,
                    "The isolated instructions or role definition changed. Recheck the work environment.")


def _work(args, root, renderer, report):
    require(args.task and args.task.strip() and len(args.task) <= 4096, "Provide a short --task (1–4096 characters).")
    target = args.target.absolute()
    selection = ([("edit", name) for name in args.file] + [("new", name) for name in args.new]
                 + [("context", name) for name in args.context])
    sources = snapshot(target, selection, renderer)
    session = Session(sources, args.task, renderer.EXPERIMENTAL_EFFORTS)
    files = render(root, renderer, session.writable, limited=args.budget is not None)
    if args.budget is not None:
        require(all(0 < value <= 2**31 - 1 for value in args.budget), "Use three positive 32-bit budget limits.")
        session.efforts = {"kovan": session.efforts["kovan"]}
    if args.run or args.budget is not None:
        session.budget = Budget(args.budget, report)
    report.update(model=MODEL, files=[src.describe() for src in sources.values()],
                  delivery="patch for human review" if session.writable else "advice only",
                  project_modified=False)
    if not args.run:
        return
    original = revision(target)

    def check_inputs():
        require(snapshot(target, selection, renderer) == sources and revision(target) == original,
                "The selected files or Git revision changed. Refresh the task snapshot.")

    require(not Path(tempfile.gettempdir()).resolve().is_relative_to(target.resolve()),
            "Choose a project separate from the temporary directory.")
    home = work_client.profile(renderer)
    require(not renderer._paths_overlap(home, target), "The work profile must be outside the target.")
    with tempfile.TemporaryDirectory(prefix="olympus-work-") as lab:
        project = Path(lab).resolve() / "work"
        project.mkdir()
        (project / ".git").mkdir()
        (project / ".codex/agents").mkdir(parents=True)
        for name, content in files.items():
            (project / name).write_bytes(content.encode())

        def recheck():
            # Compare with the profile and source selection admitted for this task.
            require(work_client.profile(renderer) == home, "The isolated Codex home changed.")
            _check_workspace(project, files, session.writable, renderer)
            check_inputs()

        session.recheck = recheck
        try:
            work_client.run(session, Path(lab), project, renderer)
        finally:
            if session.receipt:
                # Correlate an interrupted handoff without exporting unverified model content.
                rejected = session.trial is not None and session.trial.rejected
                report["proposal_receipt"] = dict(
                    sha256=session.receipt.sha256, exported=False,
                    status="CHECK_FAILED" if rejected else "COMPLETION_UNCONFIRMED")
            if session.turn_requested:
                report["capability"].update(
                    dispatch=True, readiness="READY", evidence="native checks immediately before turn/start",
                    client_version=work_client.VERSION, sandbox="mxc, read-only, network disabled",
                    reason="The isolated route passed preflight for this turn.",
                    recovery="Review the task result separately. Recheck before any new turn.")
    check_inputs()
    session.require_completion()
    report.update(mode="completed", answers={role: session.answers[tid] for tid, role in session.roles.items()})
    if session.patch:
        output = _export(session.patch)
        report["proposal_receipt"].update(exported=True, status="REVIEW_REQUIRED")
        report.update(patch=str(output), changed=session.changed, sha256=session.receipt.sha256, mode="proposed")


def _safe(text):
    return "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch) not in ("Cc", "Cf"))


def _show(report):
    if "capability" in report:
        readiness.show(report["capability"])
    if "budget" in report:
        print("Shared Kael/Kovan budget", report["budget"], "Usage", report.get("usage", "unavailable"))
    if report.get("receipts_complete") is False:
        print("Usage is incomplete. The total is unknown.")
    if "error" in report:
        print("Olympus stopped. " + report["error"])
        if "proposal_receipt" in report:
            receipt = report["proposal_receipt"]
            reason = "Failed check." if receipt["status"] == "CHECK_FAILED" else "Unconfirmed proposal."
            print(reason, "No patch exported. SHA-256", receipt["sha256"])
        return
    if report["action"] != "work":
        print(f"Codex {report['action']} · isolated Olympus work profile · {report['mode']}")
        if report["mode"] == "preview":
            print("Add --execute to use the native account command in the separate profile.")
        return
    print(f"Olympus · Codex {report['mode']} · {report['model']} · {report['delivery']}")
    if report["delegation_policy"] == "strict":
        print("Strict · Only a patch with a verified Kovan receipt can be exported for review.")
    for item in report["files"]:
        print(f"  {item['access']:7s} {item['file']} ({item['bytes']} bytes)")
    if report["mode"] == "preview":
        print("No client started. Check the files for secrets before sharing.")
        print("Adding --run sends the task and selected files to Codex and consumes ChatGPT quota.")
        return
    for role, answer in report["answers"].items():
        print(f"\n{role.title()} · model response")
        for line in _safe(answer).splitlines():
            print(f"  | {line}")
    if "patch" in report:
        quoted = "'" + report["patch"].replace("'", "''") + "'"
        print("\nReview the patch from the project root. Nothing has been applied or tested.")
        print(f"Get-Content -Raw -LiteralPath {quoted}")
        print(f"git -c core.autocrlf=false apply --check -- {quoted}")
        print("Only after reviewing the changes, apply them with")
        print(f"git -c core.autocrlf=false apply -- {quoted}")


def run(args, root, renderer):
    report = {"action": args.action, "mode": "preview"}
    try:
        if args.action == "work":
            report["route"] = "isolated_proposal"
            proposal = bool(args.file or args.new)
            report["delegation_policy"] = "strict" if proposal else "advisory"
            report["capability"] = readiness.describe(
                "codex", report["route"], "kael", "propose" if proposal else "read",
                "LIMITED", "Preview checks selected files and prepares instructions only.",
                "Review scope and budget before requesting a turn.",
                evidence="local preflight", target="kovan" if proposal else None,
                model=MODEL, effort="low", scope="selected snapshot")
            _work(args, root, renderer, report)
        elif args.execute:
            with tempfile.TemporaryDirectory(prefix="olympus-login-") as lab:
                work_client.authenticate(args.action, renderer, Path(lab))
            report["mode"] = "completed"
    except WorkError as exc:
        report["error"] = str(exc)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, renderer.RenderError):
        report["error"] = "Check the source, local paths and native client contract."
    if "error" in report:
        report["mode"] = "blocked"
        if "capability" in report and not report["capability"]["dispatch"]:
            report["capability"].update(readiness="BLOCKED", reason=report["error"],
                                        recovery="Stop here. Resolve the reported condition before a new request.")
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        _show(report)
    return int("error" in report)
