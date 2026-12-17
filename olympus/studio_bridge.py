"""Shared Studio operations. No user-supplied command lines, paths or download URLs."""
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from olympus import cli, models_catalog, profiles, user_config

REPOSITORY = "https://github.com/Edulynch/OpenCode-OlympusAgents.git"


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
    value = json.loads(run("olympus", "version", "--json"))["data"]["local_version"]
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


def update(request):
    state = check()
    if (state["status"] != "available" or state["latest"] != request["latest"]
            or state["installed"] != request["installed"]):
        raise ValueError("La versión cambió. Vuelve a buscar actualizaciones.")
    tool = Path(run("uv", "tool", "dir", "--bin").strip()) / ("olympus.exe" if os.name == "nt" else "olympus")
    if not tool.samefile(shutil.which("olympus")):
        raise ValueError("Olympus no pertenece a la instalación de uv seleccionada.")
    run("olympus", "doctor", "--scope", "global", timeout=60)
    try:
        run("uv", "tool", "install", f"git+{REPOSITORY}@{state['latest']}", timeout=240)
        if version() != state["latest"]:
            raise ValueError("La versión instalada no coincide.")
        run("olympus", "install", timeout=180)
        run("olympus", "doctor", "--scope", "global", timeout=60)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise ValueError("Comprueba la actualización con olympus version, olympus install "
                         "y olympus doctor --scope global.") from exc
    return check()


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
    if op == "update":
        return update(request)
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
    preferences = user_config.read_config(source)
    return {"templates": profiles.templates(source), "saved": library.saved,
            "current": profiles.current(source), "revision": revision(library),
            "extensions": preferences.get("extensions", []), "limit": user_config.max_children(source),
            "installed": installed}
