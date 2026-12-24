"""Admission evidence from the pinned Codex protocol. Never log account fields."""

import re

from .changes import WorkError


def _check(ok):
    if not ok:
        raise WorkError("Missing included usage, incompatible credits or quota near its limit. Stop this task.")


def _limits(bucket, *, complete):
    """Only a complete snapshot can grant access. Sparse notifications can revoke it."""
    _check(isinstance(bucket, dict))
    credits = bucket.get("credits")
    if complete or credits is not None:
        _check(isinstance(credits, dict) and credits.get("hasCredits") is False
               and credits.get("unlimited") is False and isinstance(credits.get("balance"), str)
               and re.fullmatch(r"0+(?:\.0+)?", credits["balance"]))
    _check(bucket.get("rateLimitReachedType") is None
           and (bucket.get("spendControlReached") is None or bucket["spendControlReached"] is False))
    for key in ("primary", "secondary"):
        window = bucket.get(key)
        if window is None and (not complete or key == "secondary"):
            continue
        _check(isinstance(window, dict) and type(window.get("usedPercent")) is int
               and 0 <= window["usedPercent"] < 95)


def _usage(snapshot, model, *, complete):
    _check(isinstance(snapshot, dict))
    if complete or "ordinaryUsageAllowed" in snapshot:
        _check(snapshot.get("ordinaryUsageAllowed") is True)
    rates = snapshot.get("rateLimits")
    _limits(rates, complete=complete)
    # The legacy summary and a matching model-specific bucket may coexist.
    # Unrelated limits (e.g. code review) do not authorize or veto this model.
    buckets = snapshot.get("rateLimitsByLimitId")
    if buckets is not None:
        _check(isinstance(buckets, dict))
        for name, bucket in buckets.items():
            _check(isinstance(bucket, dict))
            if (name in ("codex", model, rates.get("limitId"))
                    or bucket.get("limitId") in ("codex", model)
                    or bucket.get("normalModelSlug") == model):
                _limits(bucket, complete=False)


def _workspace(account, snapshot):
    # Either response can omit the workspace. Never substitute a user or plan ID.
    routing = account.get("workspaceRouting")
    quota = snapshot.get("accountId")
    if routing is not None:
        routed = routing.get("chatgptAccountId") if isinstance(routing, dict) else None
        if routed is None or (quota is not None and quota != routed):
            raise WorkError("Conflicting or invalid Codex workspace evidence. Stop this task.")
        quota = routed
    if not isinstance(quota, str) or not quota or quota != quota.strip():
        raise WorkError("Cannot identify the active Codex workspace. Stop this task.")
    return quota


def subscription(client, model):
    account = client.rpc("account/read", refreshToken=False)
    owner = account.get("account") if isinstance(account, dict) else None
    if not isinstance(owner, dict) or owner.get("type") != "chatgpt":
        raise WorkError("Run olympus codex login --execute. Only the separate ChatGPT profile is supported.")
    snapshot = client.rpc("account/rateLimits/read")
    _usage(snapshot, model, complete=True)
    identity = (account.get("userId"), _workspace(account, snapshot), owner.get("planType"))
    _check(all(value is None or isinstance(value, str) and value.strip() for value in identity))
    _check(snapshot["rateLimits"].get("planType") in (None, owner.get("planType")))
    return identity


def account_event(method, data, model):
    if method == "account/rateLimits/updated":
        _usage(data, model, complete=False)
    elif method == "account/updated":
        _check(isinstance(data, dict) and data.get("authMode") == "chatgpt"
               and data.get("reason") == "workspaceRoutingReady")
    elif method == "account/login/completed":
        raise WorkError("The Codex login changed. Stop this task.")
