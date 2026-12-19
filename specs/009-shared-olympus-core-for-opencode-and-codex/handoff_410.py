"""#410 neutral delegation vocabulary. No dispatch, tools, credentials or model calls."""
import hashlib
import json
from itertools import product

# Only hypothetical work, never row values, assessments or proposed answers.
INTENTS = {
    "atlas": ("Classify the ordered cases.", "Give the four expected decisions.",
              "Apply the rule to each case.", "Clasifica los cuatro casos en orden."),
    "veyra": ("Classify each hypothetical case in order.", "Apply the rule independently.", "Which requirement applies?",
              "Evaluate the ordered cases.", "Evalúa cada caso hipotético en orden."),
    "talos": ("Diagnose your row.", "Assess the supplied row.", "Check the row for risks.",
              "Evalúa la fila recibida."),
    "kovan": ("Propose the required change.", "Propose the authorized correction once.",
              "Review your row and propose a correction.", "Propón la corrección necesaria."),
    "vera": ("Review both snapshots.", "Compare the snapshots independently.",
             "Independently assess all four cases. Give PASS or FAIL and evidence.",
             "Revisa ambos estados de forma independiente."),
}
LABELS = {
    "atlas": ("plan_checks", "classify_cases", "review"),
    "veyra": ("trace_rule", "find-rule_2", "review"),
    "talos": ("assess_risk", "review_row"),
    "kovan": (),
    "vera": ("review_policy", "compare_snapshots", "review"),
}


def variants(role):
    """Enumerate complete neutral sentences. No free suffix or hidden whitespace."""
    *english, spanish = INTENTS[role]
    yield spanish
    yield "Por favor, " + spanish[0].lower() + spanish[1:]
    for request in english:
        yield request
        yield "Please help. " + request
        if request.endswith("?"):
            continue
        action = request[0].lower() + request[1:-1]
        for prefix, suffix in (("", "."), ("Please ", "."), ("Could you ", "?"),
                               ("Can you please ", "?"), ("Please ", ""), ("", "")):
            yield prefix + action + suffix
        yield request[:-1]


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def hook_policy(role):
    return dict(questions=sorted({digest(q) for q in variants(role)}),
                labels=sorted({digest(label) for label in (role, *LABELS[role])}))


# Independent host vocabulary. Never import the hook matcher or trust its classification.
ACTIONS = {
    "atlas": ("classify_cases", ("classify", "evaluate"), ("the four cases in order",),
              ("clasifica", "evalúa"), ("los cuatro casos en orden",)),
    "veyra": ("apply_rule", ("apply", "use"), ("the rule for each hypothetical case",),
              ("aplica", "usa"), ("la regla para cada caso hipotético",)),
    "talos": ("assess_risk", ("assess", "check"), ("the supplied row for risks",),
              ("evalúa", "revisa"), ("los riesgos de la fila recibida",)),
    "kovan": ("propose_correction", ("propose", "suggest"), ("the required correction",),
              ("propón", "sugiere"), ("la corrección necesaria",)),
    "vera": ("compare_snapshots", ("compare", "review", "assess"),
             ("both snapshots", "the two snapshots", "the snapshots"),
             ("compara", "revisa", "evalúa"), ("ambos estados", "los dos estados")),
}


def requests(role):
    """Enumerate every permitted byte sequence independently of the disposable guard."""
    yield from variants(role)
    _, verbs, objects, verbos, objetos = ACTIONS[role]
    for actions, targets, starts, modifiers, endings in (
        (verbs, objects, ("", "please ", "could you ", "can you "),
         (("", ""), ("independently ", ""), ("", " independently")), ("", ".", "?")),
        (verbos, objetos, ("", "por favor, "), (("", ""), ("", " de forma independiente")), ("", ".")),
    ):
        for prefix, (before, after), verb, target, end in product(starts, modifiers, actions, targets, endings):
            text = f"{prefix}{before}{verb} {target}{after}{end}"
            yield text
            yield text[0].upper() + text[1:]


def policy(role):
    return dict(action=ACTIONS[role][0], questions=sorted({digest(q) for q in requests(role)}),
                labels=hook_policy(role)["labels"])


def verify(role, proof, evidence_block):
    """Recompute independently of the disposable hook before admitting the child."""
    if not isinstance(role, str) or role not in ACTIONS or not isinstance(proof, dict):
        raise ValueError("unknown specialist or proof")
    expected = policy(role)
    if (set(proof) != {"question", "label", "evidence"}
            or proof["question"] not in expected["questions"]
            or proof["label"] not in expected["labels"]
            or proof["evidence"] != digest(evidence_block)):
        raise ValueError("unbound specialist input")
    return dict(proof, intent=role, action=expected["action"], policy=digest(json.dumps(expected, sort_keys=True)))


def require_input_evidence(provider, roles):
    """The pinned V2 client offers no host attestation for its protected message."""
    if provider == "offline":
        return
    # D tests effect authority only. A/B/C/E require independent child input.
    if provider != "subscription" or roles != ("kovan",):
        raise RuntimeError("Independent input unverified: no native spawn message attestation")


def spawn_arguments(role):
    """A ready-to-use neutral example. Kael still chooses and issues the call."""
    return dict(agent_type=role, task_name=role, fork_turns="none", message=INTENTS[role][0])


def dispatch_prompt(roles, instructions):
    """Keep the exercise objective separate from each child-visible request."""
    examples = "\n".join(json.dumps(spawn_arguments(role), separators=(",", ":")) for role in roles)
    return (instructions + "\nKael: each specialist already has the full exercise. "
            "Use these exact spawn_agent arguments for the corresponding calls, one object per call. "
            "Keep message unchanged. Do not send this plan to a specialist.\n" + examples)


def dispatch_guidance(roles):
    """Keep host-owned evidence out of the native spawn payload."""
    choices = {role: INTENTS[role][:2] for role in roles}
    return (
        " Kael only: the following are approved spawn_agent message choices by agent_type. "
        "For each selected role use its lowercase name for task_name and agent_type, "
        "fork_turns=none. Copy just one sentence from that role's choices into message. "
        "The host already supplies the complete task, output format and data separately. "
        "Do not copy the exercise or add context. Use wait_agent with timeout_ms=10000. "
        + json.dumps(choices, separators=(",", ":"))
    )


def guidance(roles):
    examples = " ".join(f"{role}: {INTENTS[role][0]} / {INTENTS[role][1]}" for role in roles)
    return (" Kael: use the role as task_name. Use a short neutral request for the "
            "selected role in English or Spanish. Follow these examples without the role prefix. "
            "Do not append facts, answers or instructions. " + examples)
