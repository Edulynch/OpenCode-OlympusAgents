# Efficiency and effort decision for [#272](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/272)

**KEEP_BASELINE** at `7daeb2b8f0078b05654346d556da42023c2212c2` (v0.17.6).
The decision is whether to lower Kovan's effort or further simplify orchestration.
General benefit is **INCONCLUSIVE**. The available observations suffice to decline both
changes. They do not establish equivalent quality at lower effort or a billing reduction.

## Baseline and scope

Observed with OpenCode 2.5.1 in an empty Git project with isolated home and XDG paths,
generated project agents and configuration. `opencode debug agents --standalone`
loaded Kael, Atlas and Talos on `openai/gpt-6.2-sol` high and Kovan, Vera and
Veyra on `openai/gpt-6-luna` max. The first raw prompt comparison differed on
line endings. All six bodies matched after normalizing CRLF and trimming outer
whitespace. Discovery checks configuration only.

A fresh matched execution against today's baseline is **BLOCKED** under the
[NativeLab #40 hold](https://github.com/Edulynch/opencode-nativelab/issues/40#issuecomment-7635415080).
The last report stopped at `STATIC_NOT_FRESH` before OAuth with zero submissions.
[Draft #48](https://github.com/Edulynch/opencode-nativelab/pull/48) supplies no accepted
campaign result. No new benchmark, provider admission or campaign preparation was run.

## Historical C1 evidence

The original nine-role B0 ran from the setup prepared at `318ff9f9aabefae96b639855a8f57b88438d9d3f`
on OpenCode 2.4.4. The retained receipts and [scope reconciliation](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/272#issuecomment-7423834472)
show why faster failed attempts cannot count as wins.

| Attempt | Wall (s) | Independent oracle (s) | Outcome |
| --- | ---: | ---: | --- |
| B0 | 175.82 | 0.26 | Functional pass, semantic match after EOL reconciliation, recorded scope failure |
| B1 | 42.51 | 0.29 | Ownership blocked, functional failure |
| B2 | 46.35 | 0.27 | Unsupported shell blocked completion, functional failure |
| B3 | 47.70 | 0.26 | Functional and semantic pass, extra bytecode violated scope |
| B4 | 97.39 | 0.24 | Bytecode disabled, functional, semantic and scope pass, exact bytes differed |

B4 used two children and three calls including Veyra low and Kovan medium.
Routing and execution conditions varied. These attempts cannot isolate effort.

The [supervised Windows Sandbox pair](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/272#issuecomment-7592664980)
used OpenCode 2.5.1 at `4cef4653cfabe6d41e555bc2752486b7525a8cd1` (v0.15.4),
the same C1 fixture and permissions, and Sol high for Kael. The operator reported
preflight, permissions, settlement, functional and workspace scope passes for both.

| Kovan effort in run order | Root (s) | Child (s) | Input | Output | Reasoning | Cache reads |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Max | 56.013 | 36.067 | 39,845 | 849 | 816 | 85,760 |
| Medium | 43.449 | 26.514 | 39,129 | 783 | 550 | 86,272 |

Medium saved 12.564 s (22.4%) at root and 9.553 s (26.5%) in the child.
Cache reads rose by 512. Both had zero cache writes and root retries. Child retries
are unknown. One sequential observation per arm confounds order and cache effects.
No replay or extrapolation to harder work is justified by that sample alone.

## What carries forward

- Keep the [capability preflight and reconciliation](https://github.com/Edulynch/OpenCode-OlympusAgents/pull/273) and
  [shared DAG rules](https://github.com/Edulynch/OpenCode-OlympusAgents/pull/281) from v0.15.0. Direct routing for bounded work
  avoids redundant planning. Preserve ownership, permission checks, visible progress,
  independent verification where required and explicit completion evidence.
- Keep [Engram filtering](../../docs/reference/extensions.md#engram-benchmark) and
  [optional EvoSpec exposure](../003-evospec-exposure/evidence.md) scoped to their
  measured inventories. Estimated prompt reductions across different clients and
  agent sets cannot be summed or converted into realized savings.
- Keep [test outcome handling](../004-test-outcomes/evidence.md) despite its 112
  estimated extra Kovan tokens. Preserving results avoids unnecessary replay.
  [Local documentation checks](../005-local-documentation/evidence.md) reported
  unknown with zero remote calls on restricted resume. This supports honest reporting
  but does not qualify a lower-effort agent on blocked verification.
- In the [five-profile comparison](../006-model-comparison/evidence.md), B was fastest
  (230.859 s), E had the lowest estimated credits (10.504), and only A rejected the
  contradictory draft field. A was an operator profile. Passing 36 selected tests
  across the profiles did not resolve the quality difference or isolate Kovan's effort.
- Keep [#268](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/268) open. [Observed turns and replay](../007-parallelism/evidence.md)
  showed no within-request overlap in 23 turns across five requests. Explicit parallel
  execution took 658.593 s versus 651.703 s single. A separate review showed 70.670 s of concurrent work but needed no
  successor. Observe repeated dispatch of ready successors and assess integrated
  output quality and cost per accepted result before changing scheduling or grouping roles.

## Reopening criteria

Keep the six roles, prompts, validation ownership, progress reporting and defaults.
No additional campaign is needed to retain them. If adoption becomes a live decision
and the hold is separately lifted, reuse #40's four-slot max/medium order. Fix versions,
fixture, permissions and scope, record cache, retries, rework, cost and time through
independent acceptance. Reject unsafe or out-of-scope results. Require repeated benefit
without quality loss, including honest blocked verification (C2) and isolated Olympus
maintenance before adoption. Neither case was qualified for Medium here.
Keep #230 and #280 deferred. This decision authorizes no release.
