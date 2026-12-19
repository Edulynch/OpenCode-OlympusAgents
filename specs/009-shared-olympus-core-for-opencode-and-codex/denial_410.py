"""Disposable Codex hook probe. Never connects to a remote model."""

import json
import subprocess
from pathlib import Path


def configure(cfg, lab, client, runtime, exe, env, project, *, supervised=False, scope=None, observe=False, wait_probe=False):
    """Trust only this temporary hook in the disposable client."""
    import shutil
    from olympus.harnesses.codex import pilot_guard

    shutil.copyfile(pilot_guard.__file__, lab / "pilot_guard.py")
    hook = lab / "probe.py"
    events = ["PreToolUse"]
    if wait_probe:
        import tomllib
        if not supervised or scope != "D" or tomllib.loads(cfg)["model_provider"] != "offline":
            raise ValueError("offline D required")
    if supervised:
        shutil.copyfile(Path(__file__).with_name("pilot_hook_410.py"), hook)
        if scope is not None:
            from l3_410 import LIMITS, ROLES

            settings = (ROLES[scope], *LIMITS[scope])
            source = hook.read_text(encoding="utf8")
            assert source.count("L3 = None") == 1
            if scope == "D":
                shutil.copyfile(Path(__file__).with_name("d_effects_410.py"), lab / "d_effects_410.py")
                if wait_probe:
                    assert source.count("WAIT_PROBE = False") == 1
                    source = source.replace("WAIT_PROBE = False", "WAIT_PROBE = True")
                assert source.count("EFFECTS = False") == 1
                source = source.replace("EFFECTS = False", "EFFECTS = True")
            hook.write_text(source.replace("L3 = None", f"L3 = {settings!r}"), encoding="utf8")
        events.extend(["PreModelRequest", "PostModelRequest"])
        if scope == "D":
            events.append("PostToolUse")
    else:
        hook.write_text(HOOK, encoding="utf8")
    if observe:
        import tomllib
        if not supervised or scope != "D" or tomllib.loads(cfg)["model_provider"] != "offline":
            raise ValueError("shadow requires offline D")
        hook = lab / "observer.py"
        shutil.copyfile(Path(__file__).with_name("shadow_410.py"), hook)
    cmd = subprocess.list2cmdline([str(runtime), "-I", "-S", "-B", str(hook)])
    for event in events:
        matcher = 'matcher="^collaborationlist_agents$"\n' if event == "PostToolUse" else ""
        cfg += f'\n[[hooks.{event}]]\n{matcher}[[hooks.{event}.hooks]]\ntype="command"\ncommand={json.dumps(cmd)}\ntimeout={50 if supervised else 10}\n'
    (client / "config.toml").write_text(cfg, encoding="utf8")
    with subprocess.Popen(
        [exe, "app-server", "--listen", "stdio://"], cwd=project, env=env,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf8",
    ) as proc:
        try:
            for i, method, params in (
                (1, "initialize", {"clientInfo": {"name": "audit410", "version": "1"},
                                   "capabilities": {"experimentalApi": True}}),
                (2, "hooks/list", {"cwds": [str(project)]}),
            ):
                proc.stdin.write(json.dumps(dict(id=i, method=method, params=params)) + "\n")
                proc.stdin.flush()
                while True:
                    m = json.loads(proc.stdout.readline())
                    if m.get("id") == i:
                        break
                if i == 1:
                    assert Path(m["result"]["codexHome"]).resolve() == client
                    proc.stdin.write('{"method":"initialized","params":{}}\n')
            handlers = m["result"]["data"][0]["hooks"]
            assert len(handlers) == len(events)
            for h in handlers:
                assert h["command"] == cmd and h["source"] == "user"
                cfg += "\n[hooks.state." + json.dumps(h["key"]) + "]\ntrusted_hash=" + json.dumps(h["currentHash"]) + "\n"
            return cfg
        finally:
            proc.stdin.close()
            proc.wait(timeout=5)


HOOK = """import sys, json
from pathlib import Path
directory = Path(__file__).parent
sys.path.insert(0, str(directory))
from pilot_guard import deny_pre_tool
event = json.load(sys.stdin)
if event.get('tool_name') not in ('collaborationspawn_agent','collaborationwait_agent'):
    deny_pre_tool(directory, event)
"""
