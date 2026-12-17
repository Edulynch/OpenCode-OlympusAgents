"""Models.dev validation with an independently refreshable, offline-safe cache."""

from __future__ import annotations

import datetime as dt
import hashlib
import http.client
import json
import os
import re
import sys
import tomllib
import tempfile
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener


class CatalogError(ValueError):
    """A model or declared capability is not supported by the offline catalog."""


_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]*/[A-Za-z0-9][A-Za-z0-9._:/-]*\Z")
_EFFORT = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")
# OpenCode variant IDs can differ from Models.dev reasoning efforts.
# Keep exact IDs aligned with scripts/model-catalog.ps1.
_PERSISTENT_MODELS = {"openai/gpt-6.3-astra", "openai/gpt-6.3-astra-fast"}
_MODELS_URL = "https://models.dev/api.json"
_CACHE_NAME = "models-dev-cache.json"
_CACHE_TTL = dt.timedelta(hours=24)
_MAX_BYTES = 32 * 1024 * 1024


@dataclass
class _CatalogSession:
    automatic: bool = False
    attempted: bool = False
    initialized: bool = False
    cached: tuple[Path, dict, dt.datetime] | None = None


_session: ContextVar[_CatalogSession | None] = ContextVar("catalog_session", default=None)


def enable_lazy_refresh() -> None:
    session = _session.get()
    if session is not None:
        session.automatic = True


def unknown_models() -> set[str]:
    return set(_warned_models.get() or ())


def cache_path() -> Path:
    # Use the same isolated user preference root in both Python and PowerShell.
    from .user_config import config_path

    return config_path().parent / _CACHE_NAME


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _fetch_enabled() -> bool:
    return os.environ.get("OLYMPUS_DISABLE_MODELS_FETCH") != "1"


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _download() -> bytes:
    request = Request(_MODELS_URL, headers={"User-Agent": "OlympusAgents", "Accept": "application/json"})
    with build_opener(_NoRedirect()).open(request, timeout=5) as response:
        raw = response.read(_MAX_BYTES + 1)
    if len(raw) > _MAX_BYTES:
        raise CatalogError("Models.dev response exceeds the catalog size limit.")
    return raw


def _valid_key(value: object) -> bool:
    return isinstance(value, str) and bool(value) and not any(
        ord(char) < 32 or 127 <= ord(char) <= 159 for char in value
    )


def _valid_efforts(value: object) -> bool:
    return (isinstance(value, list) and all(isinstance(effort, str) and effort for effort in value)
            and len(value) == len(set(value)))


def _normalize(raw: bytes, captured: dt.datetime) -> dict:
    """Project only explicit upstream capability metadata; never infer effort."""
    providers = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    if not isinstance(providers, dict) or not providers:
        raise CatalogError("Models.dev response is not a nonempty provider catalog.")
    models = {}
    for provider_id, provider in providers.items():
        if not _valid_key(provider_id) or not isinstance(provider, dict) or not isinstance(provider.get("models"), dict):
            raise CatalogError("Models.dev response contains an invalid provider.")
        for model_id, model in provider["models"].items():
            if (not _valid_key(model_id) or not isinstance(model, dict) or model.get("id") != model_id
                    or type(model.get("reasoning")) is not bool or type(model.get("tool_call")) is not bool):
                raise CatalogError("Models.dev response contains an invalid model.")
            options = model.get("reasoning_options", [])
            if not isinstance(options, list) or any(
                not isinstance(item, dict) or not isinstance(item.get("type"), str) for item in options
            ):
                raise CatalogError("Models.dev response contains invalid reasoning options.")
            effort_options = [item for item in options if item["type"] == "effort"]
            efforts = effort_options[0].get("values", []) if effort_options else []
            if len(effort_options) > 1 or not _valid_efforts(efforts):
                raise CatalogError("Models.dev response contains invalid reasoning efforts.")
            key = f"{provider_id}/{model_id}"
            if key in models:
                raise CatalogError("Models.dev response contains a duplicate model identity.")
            models[key] = {"efforts": efforts, "reasoning": model["reasoning"], "tool_call": model["tool_call"]}
    if not models:
        raise CatalogError("Models.dev response contains no models.")
    return {
        "schema_version": 1, "source": _MODELS_URL, "source_sha256": hashlib.sha256(raw).hexdigest(),
        "captured_utc": captured.isoformat(), "snapshot_date": captured.date().isoformat(),
        "provider_count": len(providers), "model_count": len(models), "models": models,
    }


def _read_cache() -> tuple[Path, dict, dt.datetime] | None:
    try:
        path = cache_path()
        with path.open("rb") as stream:
            raw = stream.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return None
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
        if (not isinstance(data, dict) or type(data.get("schema_version")) is not int
                or data["schema_version"] != 1 or data.get("source") != _MODELS_URL
                or not isinstance(data.get("source_sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", data["source_sha256"])
                or not isinstance(data.get("captured_utc"), str)):
            return None
        captured = dt.datetime.fromisoformat(data["captured_utc"])
        if captured.utcoffset() != dt.timedelta(0) or captured > _now():
            return None
        models = data.get("models")
        if (not isinstance(models, dict) or not models or type(data.get("model_count")) is not int
                or data["model_count"] != len(models)):
            return None
        for model_id, model in models.items():
            if (not _valid_key(model_id) or not isinstance(model, dict)
                    or type(model.get("reasoning")) is not bool or type(model.get("tool_call")) is not bool
                    or not _valid_efforts(model.get("efforts"))):
                return None
        return path, data, captured
    except (OSError, ValueError, TypeError, OverflowError):
        return None


def refresh_catalog() -> tuple[Path, dict, dt.datetime]:
    """Fetch and validate fully before atomically replacing the last valid cache."""
    if not _fetch_enabled():
        raise CatalogError("Models.dev refresh is disabled by OLYMPUS_DISABLE_MODELS_FETCH.")
    try:
        raw = _download()
        captured = _now()
        data = _normalize(raw, captured)
        path = cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = None
        try:
            with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, prefix=".models-dev-", suffix=".tmp",
                                             delete=False) as stream:
                temp = Path(stream.name)
                stream.write((json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
            os.replace(temp, path)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
        return path, data, captured
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise CatalogError(f"Could not refresh the model catalog from Models.dev: {error}") from error


def select_catalog(source: Path, model_id: str | None = None) -> tuple[Path, dict]:
    """Select one cache per CLI invocation; at most one automatic network attempt."""
    bundled = bundled_catalog_path(source)
    fallback = load_catalog(str(bundled.resolve()))
    # Explicit historical sources still use their own bundled metadata: their
    # native verifiers cannot consume the new cache and doctor must not write it.
    if not (source / "scripts/model-catalog.ps1").is_file():
        return bundled, fallback
    session = _session.get()
    if session is None:
        cached = _read_cache()
    else:
        if not session.initialized:
            session.cached = _read_cache()
            session.initialized = True
        cached = session.cached
        stale = cached is None or _now() - cached[2] >= _CACHE_TTL
        unknown = model_id is not None and (cached is None or model_id not in cached[1]["models"])
        if session.automatic and not session.attempted and _fetch_enabled() and (stale or unknown):
            session.attempted = True
            try:
                session.cached = refresh_catalog()
            except CatalogError:
                # An unavailable or malformed upstream must not prevent offline operation.
                pass
            cached = session.cached
    if cached is not None:
        return cached[0], cached[1]
    return bundled, fallback



# Track only notices, never validation results. A new command must report
# unknown IDs again, even when main() is invoked twice in one Python process.
_warned_models: ContextVar[set[str] | None] = ContextVar("warned_models", default=None)


@contextmanager
def warning_scope():
    """Deduplicate unknown-model notices within one CLI invocation."""
    token = _warned_models.set(set())
    session_token = _session.set(_CatalogSession())
    try:
        yield
    finally:
        _warned_models.reset(token)
        _session.reset(session_token)


def _warn_unverified(model_id: str) -> None:
    seen = _warned_models.get()
    if seen is not None:
        if model_id in seen:
            return
        seen.add(model_id)
    print(f"WARNING: {model_id} is not in the local Models.dev catalog; model and effort compatibility are unverified.",
          file=sys.stderr)


def bundled_catalog_path(source: Path | None = None) -> Path:
    root = source if source is not None else Path(__file__).resolve().parents[1]
    return root / "olympus" / "core" / "models-dev.json"


def catalog_path(source: Path | None = None) -> Path:
    return select_catalog(source if source is not None else Path(__file__).resolve().parents[1])[0]


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate key: {key}")
        result[key] = value
    return result


@lru_cache(maxsize=4)
def load_catalog(path: str) -> dict:
    catalog_file = Path(path)
    try:
        data = json.loads(catalog_file.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    except (OSError, UnicodeError, ValueError) as error:
        raise CatalogError(f"Cannot read the bundled Models.dev catalog at {catalog_file}: {error}") from error
    if (not isinstance(data, dict) or data.get("schema_version") != 1
            or not isinstance(data.get("models"), dict)):
        raise CatalogError(f"The bundled Models.dev catalog has an unsupported structure: {catalog_file}")
    return data


def validate_assignment(model_id: str, effort: str, source: Path, *, warn_unverified: bool = True) -> dict:
    """Require exact provider/model identity and declared tool/effort support."""
    if not isinstance(model_id, str) or not _IDENTIFIER.fullmatch(model_id):
        raise CatalogError("Use an exact Models.dev provider/model-id, for example openai/gpt-6-luna.")
    if not isinstance(effort, str) or not _EFFORT.fullmatch(effort):
        raise CatalogError("Use a nonempty, syntactically valid reasoning effort.")

    # Harness support is required even when the model is newer than our catalog.
    capabilities_path = source / "olympus" / "harnesses" / "capabilities.toml"
    try:
        with capabilities_path.open("rb") as stream:
            capabilities = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise CatalogError(f"Cannot read declared harness capabilities at {capabilities_path}: {error}") from error
    declared = capabilities.get("opencode", {})
    if declared.get("PER_ROLE_MODEL") != "SUPPORTED" or declared.get("PER_ROLE_REASONING") != "SUPPORTED":
        raise CatalogError("The opencode harness does not declare per-role model and reasoning support.")

    _, catalog = select_catalog(source, model_id if warn_unverified else None)
    model = catalog["models"].get(model_id)
    if model is None:
        # The cached or bundled snapshot may lag a custom provider or a newer model.
        # Preserve the explicit ID while making unverified capabilities visible.
        if warn_unverified:
            _warn_unverified(model_id)
        return {"catalog_status": "unverified", "model_id": model_id}
    if model.get("tool_call") is not True:
        raise CatalogError(f"{model_id} does not declare tool-call support in Models.dev.")
    if model.get("reasoning") is not True:
        raise CatalogError(f"{model_id} does not declare reasoning support in Models.dev.")
    efforts = model.get("efforts")
    if model_id in _PERSISTENT_MODELS and isinstance(efforts, list) and "persistent" not in efforts:
        efforts = [*efforts, "persistent"]
        model = {**model, "efforts": efforts}
    if not isinstance(efforts, list) or effort not in efforts:
        declared = ", ".join(efforts) if isinstance(efforts, list) and efforts else "none"
        raise CatalogError(f"{model_id} does not declare reasoning effort '{effort}'; declared efforts: {declared}.")

    return model
