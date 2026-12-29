"""Optional provider-side catalog for the mediated Codex pilot.

The host must bind the role independently. Presentation never authorizes a call.
Only the loopback provider uses this projection. No transport or credentials.
"""

from copy import deepcopy

from .kovan import TOOL, require


def project_request(request: dict, role: str) -> dict:
    """Narrow the pinned Responses input without changing history or the source."""
    require(role in {"kael", "atlas", "veyra", "talos", "kovan", "vera"})
    require(request.get("model") == "gpt-6-luna" and not request.get("tools"))
    items = request.get("input")
    require(isinstance(items, list) and all(isinstance(i, dict) for i in items))
    catalogs = [i for i in items if i.get("type") == "additional_tools"]
    require(len(catalogs) == 1 and catalogs[0].get("role") == "developer")
    catalog = catalogs[0]
    tools = catalog.get("tools")
    require(isinstance(tools, list))
    selected = []
    if role == "kael":
        ns = _one(tools, "namespace", "collaboration")
        calls = [_one(ns.get("tools"), "function", name) for name in ("spawn_agent", "wait_agent")]
        selected = [{**ns, "tools": calls}]
    elif role == "kovan" and not any(i.get("type") == "function_call" for i in items):
        # Once a proposal appears in history, even an unknown outcome is final.
        # This build describes dynamic tools inside functions.exec. Present only
        # the registered function, never the general-purpose executor.
        ns = _one(tools, "namespace", "functions")
        executor = _one(ns.get("tools"), "custom", "exec")
        require("olympus_policy__set_flag" in executor.get("description", ""))
        spec = TOOL["tools"][0]
        call = {
            "type": "function",
            "name": spec["name"],
            "description": spec["description"],
            "parameters": spec["inputSchema"],
            "strict": True,
        }
        selected = [{**TOOL, "tools": [call]}]
    result = [i for i in items if i is not catalog]
    if selected:
        result.insert(items.index(catalog), {**catalog, "tools": selected})
    return deepcopy({**request, "input": result})


def _one(entries, kind, name):
    require(isinstance(entries, list) and all(isinstance(x, dict) for x in entries))
    found = [x for x in entries if x.get("name") == name]
    require(len(found) == 1 and found[0].get("type") == kind)
    return found[0]
