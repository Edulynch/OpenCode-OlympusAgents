"""Studio Web operations. No user-supplied command lines, paths or download URLs."""
import hashlib
import queue
import secrets
import subprocess
import time
from http.client import HTTPException
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from olympus import cli, models_catalog, profiles, user_config
from olympus.harnesses.opencode import native_session, transition


def _opencode_models():
    # Use the Olympus profile, outside the current project and its plugins.
    exe = native_session.executable()
    env = native_session.profile_environment()
    env.update(OPENCODE_SERVER_USERNAME="opencode", OPENCODE_SERVER_PASSWORD=secrets.token_hex(32),
               GIT_TERMINAL_PROMPT="0", OPENCODE_DISABLE_AUTOUPDATE="1")
    with TemporaryDirectory(prefix="olympus-catalog-") as cwd, \
            native_session.server(exe, env, cwd=cwd, timeout=5) as url:
        port, auth = urlsplit(url).port, transition.authorization(env)
        # Like OpenCode's models command, wait for plugin activation. A one-shot
        # GET on a cold server can return an empty list for a working provider.
        deadline = time.monotonic() + 5
        while not transition.read_data(port, auth, "plugin"):
            if time.monotonic() >= deadline:
                raise TimeoutError("OpenCode catalog unavailable.")
            time.sleep(0.05)
        return transition.read_data(port, auth, "model")


def version():
    # Use the running CLI's version, even if PATH points at another installation.
    value, _ = cli._local_version(None)
    if not cli._RELEASE_VERSION.fullmatch(value):
        raise ValueError("Versión instalada desconocida.")
    return value


def check():
    installed = version()
    latest = cli.latest_release()
    if latest is None:
        return {"installed": installed, "status": "offline"}
    tag = latest["tag_name"]
    status = "available" if cli._version_parts(tag) > cli._version_parts(installed) else "current"
    return {"installed": installed, "status": status, "latest": tag, "notes": latest.get("body") or ""}


def catalog(source):
    try:
        result = {}
        for model in _opencode_models():
            if model.get("enabled") is not True:
                continue
            provider, name = model["providerID"], model["id"]
            variants = [item["id"] for item in model.get("variants", [])]
            if variants and all(isinstance(v, str) and v for v in (provider, name, *variants)):
                result[f"{provider}/{name}"] = variants
        if result:
            return {"models": result, "live": True}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError,
            queue.Empty, HTTPException):
        pass
    return offline_catalog(source)


def offline_catalog(source):
    models = models_catalog.select_catalog(source)[1]["models"]
    result = {key: list(info["efforts"]) for key, info in models.items()
              if info["tool_call"] and info["reasoning"] and info["efforts"]}
    for key in models_catalog._PERSISTENT_MODELS:
        if key in result and "persistent" not in result[key]:
            result[key].append("persistent")
    return {"models": result, "live": False}


def revision(library):
    return hashlib.sha256(library.raw or b"").hexdigest()


def edit_library(library, request):
    if request["revision"] != revision(library):
        raise ValueError("Otra ventana modificó los perfiles. Recarga antes de continuar.")
    if request["action"] == "save":
        library.save(request["name"], request["team"], replace=request.get("replace"))
    elif request["action"] == "delete":
        library.delete(request["name"])


def dispatch(source, request):
    # Windows TEMP can use an 8.3 alias while Core resolves the renderer to its long path.
    source = source.resolve(strict=True)
    op = request["action"]
    if op == "catalog":
        return catalog(source)
    if op == "check":
        return check()
    if op == "validate":
        return profiles.validate(source, request["team"])
    if op not in {"save", "delete", "apply", "load"}:
        raise ValueError("Operación de Studio desconocida.")
    installed = version()
    library = profiles.Library(source)
    if op != "load":
        edit_library(library, request)
    if op == "apply":
        profiles.apply(source, request["team"], request["previous"])
        user_config.settings_progress.get()("refreshingTeam")
    preferences = user_config.read_config(source)
    data = {"templates": profiles.templates(source, library.saved), "saved": library.saved,
            "previous": preferences.get("previous_profile"), "current": profiles.current(source), "revision": revision(library),
            "extensions": preferences.get("extensions", []), "limit": user_config.max_children(source),
            "installed": installed}
    if op == "load":
        data["catalog"] = offline_catalog(source)
    return data
