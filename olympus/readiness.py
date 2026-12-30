"""Render per-operation evidence. An observation never grants a permission."""

import sys


def describe(adapter, route, role, effect, state, reason, recovery, *,
             evidence, version=None, target=None, consent="not_requested", model=None,
             effort=None, sandbox=None, dispatch=False, scope="current invocation"):
    return dict(adapter=adapter, client_version=version, platform=sys.platform,
                route=route, role=role, target_role=target, effect=effect,
                readiness=state, reason=reason, recovery=recovery, evidence=evidence,
                scope=scope, native_consent=consent, model=model, effort=effort,
                sandbox=sandbox, quota=None, dispatch=dispatch)


def show(info):
    actor = info["role"] or "unknown"
    if info["target_role"]:
        actor += " -> " + info["target_role"]
    print(f'{info["readiness"]} · {info["adapter"]} {info["client_version"] or "unknown"} '
          f'· {info["route"]} · {actor} · {info["effect"] or "unknown"}')
    print(info["reason"])
    print(info["recovery"])
    print(f'Evidence {info["evidence"]} · {info["scope"]} · {info["platform"]}')
    print(f'Model {info["model"] or "unknown"} · effort {info["effort"] or "unknown"} '
          f'· sandbox {info["sandbox"] or "unknown"} · quota unknown')
    print(f'Native consent {info["native_consent"]} · dispatch {info["dispatch"]}')
