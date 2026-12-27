"""Studio Web operations. No user-supplied command lines, paths or download URLs."""
import hashlib
import json
import os
import shutil
import subprocess

from olympus import cli, models_catalog, profiles, user_config


def run(program, *args, timeout=15):
    executable = shutil.which(program)
    if not executable:
        raise ValueError(f"No se encontró {program} en PATH.")
    result = subprocess.run(
        [executable, *args], stdin=subprocess.DEVNULL, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    if result.returncode:
        raise ValueError(f"{program} no pudo completar la operación (código {result.returncode}).")
    return result.stdout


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
        for model in json.loads(run("opencode", "api", "GET", "/api/model", timeout=30))["data"]:
            if not model.get("enabled"):
                continue
            key = f"{model['providerID']}/{model['id']}"
            variants = [item["id"] for item in model.get("variants", [])]
            if variants:
                result[key] = variants
        if result:
            return {"models": result, "live": True}
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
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
    return {"templates": profiles.templates(source, library.saved), "saved": library.saved,
            "previous": preferences.get("previous_profile"), "current": profiles.current(source), "revision": revision(library),
            "extensions": preferences.get("extensions", []), "limit": user_config.max_children(source),
            "installed": installed}
