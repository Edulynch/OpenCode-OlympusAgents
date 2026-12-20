"""Reviewable development tasks on an existing codebase, separate from project installation."""

import hashlib
import json
from pathlib import Path
import tempfile
import unicodedata

from . import work_client
from .changes import WorkError, snapshot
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


def _work(args, root, renderer, report):
    require(args.task and args.task.strip() and len(args.task) <= 4096, "Provide a short --task (1–4096 characters).")
    target = args.target.absolute()
    selection = ([("edit", name) for name in args.file] + [("new", name) for name in args.new]
                 + [("context", name) for name in args.context])
    sources = snapshot(target, selection, renderer)
    session = Session(sources, args.task, renderer.EXPERIMENTAL_EFFORTS)
    files = render(root, renderer, session.writable, limited=args.budget is not None)
    if args.budget is not None:
        from .work_budget import Budget
        require(all(0 < value <= 2**31 - 1 for value in args.budget), "Use three positive 32-bit budget limits.")
        session.efforts = {"kovan": session.efforts["kovan"]}
        session.budget = Budget(args.budget, report)
    report.update(model=MODEL, files=[src.describe() for src in sources.values()],
                  delivery="patch for human review" if session.writable else "advice only",
                  project_modified=False)
    if not args.run:
        return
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
        work_client.run(session, Path(lab), project, renderer)
    require(snapshot(target, selection, renderer) == sources,
            "The selected files changed during the task. No patch exported.")
    report.update(mode="completed", answers={role: session.answers[tid] for tid, role in session.roles.items()})
    if session.patch:
        output = _export(session.patch)
        report.update(patch=str(output), changed=session.changed,
                      sha256=hashlib.sha256(session.patch).hexdigest(), mode="proposed")


def _safe(text):
    return "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch) not in ("Cc", "Cf"))


def _show(report):
    if "budget" in report:
        print("Shared Kael/Kovan budget", report["budget"], "Usage", report.get("usage", "unavailable"))
    if "error" in report:
        print("Olympus stopped. " + report["error"])
        return
    if report["action"] != "work":
        print(f"Codex {report['action']} · isolated Olympus work profile · {report['mode']}")
        if report["mode"] == "preview":
            print("Add --execute to use the native account command in the separate profile.")
        return
    print(f"Olympus · Codex {report['mode']} · {report['model']} · {report['delivery']}")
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
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        _show(report)
    return int("error" in report)
