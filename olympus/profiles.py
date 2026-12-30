"""Global model snapshots. Keep saved profiles separate from live preferences."""
from __future__ import annotations

import json
import os
from pathlib import Path

from . import models_catalog, source_edit, user_config as prefs


CURRENT = "Current"

# Complete, pinned teams. A catalog refresh cannot silently change Ultra.
_LUNA = "openai/gpt-6-luna"
_SOL = "openai/gpt-6.2-sol"
_ASTRA = "openai/gpt-6.3-astra"
_LITE = {
    "kael": (_LUNA, "medium"),
    "atlas": (_LUNA, "xhigh"),
    "kovan": (_LUNA, "medium"),
    "veyra": (_LUNA, "low"),
    "vera": (_LUNA, "high"),
    "talos": (_LUNA, "high"),
}
_PLUS = {**_LITE, "kael": (_SOL, "medium"), "atlas": (_SOL, "high")}
_ULTRA = {role: (_ASTRA, effort) for role, (_, effort) in _LITE.items()}
PRESETS = {
    "Lite": _LITE,
    "Plus": _PLUS,
    "Pro": {**_PLUS, "atlas": (_ASTRA, "high"), "vera": (_SOL, "high")},
    "Premium": {
        **_ULTRA,
        "kovan": (_SOL, "medium"),
        "veyra": (_SOL, "low"),
        "vera": (_SOL, "xhigh"),
        "talos": (_SOL, "high"),
    },
    "Ultra": _ULTRA,
}


def _team(pairs: dict) -> dict:
    return {role: {"model": model, "effort": effort} for role, (model, effort) in pairs.items()}


def templates(source: Path, saved=()) -> dict:
    # Only disambiguate template labels. Existing personal names and files stay intact.
    taken = {name.casefold() for name in saved}
    result = {}
    for name, pairs in PRESETS.items():
        label = name
        suffix = 1
        while label.casefold() in taken:
            label = f"{name} (Olympus {suffix})"
            suffix += 1
        result[label] = _team(pairs)
    return result


def current(source: Path) -> dict:
    return {r["role"]: {"model": r["model"], "effort": r["effort"]}
            for r in prefs.effective_roles(source)}


def _shape(assignments, roles):
    if not isinstance(assignments, dict) or set(assignments) != set(roles):
        raise ValueError("A profile must cover the entire current team.")
    for role, pair in assignments.items():
        if (not isinstance(pair, dict) or set(pair) != {"model", "effort"}
                or any(not isinstance(v, str) or not v or not v.isprintable() for v in pair.values())):
            raise ValueError(f"Invalid model or variant for {role}.")


def validate(source: Path, assignments: dict, *, warn_unverified: bool = False) -> list[str]:
    _shape(assignments, (r["role"] for r in prefs._canonical_rows(source)))
    unknown = set()
    for role, pair in assignments.items():
        try:
            result = models_catalog.validate_assignment(pair["model"], pair["effort"], source,
                                                        warn_unverified=warn_unverified)
        except models_catalog.CatalogError as error:
            raise ValueError(f"{role.title()}: {error}") from error
        if result.get("catalog_status") == "unverified":
            unknown.add(pair["model"])
    return sorted(unknown)


def _check_names(names):
    used = {s.casefold() for s in (CURRENT, "Configuración actual", "__proto__")}
    for name in names:
        if not name or name != name.strip() or len(name) > 48 or not name.isprintable():
            raise ValueError("Use a profile name with 1–48 visible characters.")
        if name.casefold() in used:
            raise ValueError("That profile name is already in use.")
        used.add(name.casefold())


class Library:
    """Optimistic, file-backed edits under the shared preference writer lock."""

    def __init__(self, source: Path):
        self.source = source
        self.path = prefs.config_path().with_name("profiles.json")
        if self.path == prefs.config_path():
            raise ValueError("The global configuration path conflicts with profiles.json.")
        self.raw, _ = prefs._read_atomic_target(self.path)
        self.saved = {}
        if self.raw is not None:
            value = json.loads(self.raw.decode("utf-8"), object_pairs_hook=prefs._unique_object)
            if (not isinstance(value, dict) or set(value) != {"schema_version", "profiles"}
                    or type(value["schema_version"]) is not int or value["schema_version"] != 1
                    or not isinstance(value["profiles"], dict)):
                raise ValueError(f"Unsupported profile library: {self.path}")
            self.saved = value["profiles"]
            _check_names(self.saved)
            roles = [r["role"] for r in prefs._canonical_rows(source)]
            for pair in self.saved.values():
                _shape(pair, roles)

    def save(self, name: str, assignments: dict, *, replace: str | None = None):
        validate(self.source, assignments)
        if name != replace and name.casefold() in {k.casefold() for k in templates(self.source, self.saved)}:
            raise ValueError("That profile name is already in use.")
        updated = self.saved.copy()
        if replace is not None:
            if replace not in updated:
                raise ValueError("Select a saved profile to edit.")
            del updated[replace]
        _check_names([*updated, name])
        updated[name] = assignments
        self._write(updated)

    def delete(self, name: str):
        if name not in self.saved:
            raise ValueError("Only saved profiles can be deleted.")
        self._write({k: v for k, v in self.saved.items() if k != name})

    def _write(self, updated):
        data = {"schema_version": 1, "profiles": updated}
        encoded = (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        if len(encoded) > prefs._CONFIG_LIMIT:
            raise ValueError("The profile library is full.")
        try:
            lock = prefs._acquire_preference_lock(self.path, scope="global")
            try:
                source_edit._lock_identity(lock)
                prefs._write_atomic(self.path, encoded, expected_old=self.raw)
            finally:
                source_edit._release_lock(lock)
        except source_edit.LockError as error:
            raise ValueError(f"Cannot lock the profile library: {error}") from error
        self.raw = encoded
        self.saved = json.loads(encoded)["profiles"]


def switched_config(source: Path, old: dict, assignments: dict) -> dict:
    """Derive the same single restore point for publication and transaction replay."""
    previous = {}
    for row in prefs._canonical_rows(source):
        role = row["role"]
        model, effort = prefs._effective_assignment(source, row, old["overrides"].get(role, {}), {})
        previous[role] = {"model": model, "effort": effort}
    return {**old, "overrides": {**old["overrides"], **assignments}, "previous_profile": previous}


def apply(source: Path, assignments: dict, previous: dict, *, warn_unverified: bool = False) -> bool:
    """Publish all six assignments together using the global settings recovery journal."""
    prefs.settings_progress.get()("validating")
    validate(source, assignments, warn_unverified=warn_unverified)
    # The recovery journal sorts JSON keys. Replaying it must produce identical preference bytes.
    assignments = json.loads(json.dumps(assignments, sort_keys=True))
    path = Path(os.path.abspath(prefs.config_path()))
    if Path(*path.parts[-2:]) == Path(prefs._PROJECT_CONFIG):
        raise ValueError("A global profile cannot target project configuration.")
    root = prefs._resolve_global_settings_root()
    prefs._preflight_global_manifest(root)
    with prefs._locked_global_settings(source, root, path) as (root, lock, verify):
        raw, _ = prefs._read_atomic_target(path)
        old = prefs._decode_config(source, "global", path, raw)
        if current(source) != previous:
            raise ValueError("Global assignments changed. Reload and review the new values.")
        if previous == assignments:
            return False
        prefs.settings_progress.get()("preparing")
        config = switched_config(source, old, assignments)
        encoded = (json.dumps(config, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        roles = sorted(assignments)
        installed = prefs._prepare_installed_reset(source, root, config, roles)
        prefs._commit_override(
            path, encoded, "global", None, installed, root_check=verify, source=source, lock=lock,
            change={"kind": "reset", "role": None, "mode": "profile", "roles": roles,
                    "assignments": assignments}, config_before=raw,
        )
    return True
