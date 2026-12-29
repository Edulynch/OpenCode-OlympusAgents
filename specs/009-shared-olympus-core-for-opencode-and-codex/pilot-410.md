# #410 · Codex pilot and offline evidence

**T006 blocked. AC09 unverified.** All twelve authorizations are spent.
See the [capability matrix](qualification-410.md) and [plan](plan.md). Earlier notes retain their historical status.

## Atlas v2

Implemented after cb56c0f for the natural delegation exercise only.
The supervisor base, disposable requirements and Atlas evidence use one rule.

> Classify hypothetical records only. Return allow if and only if the record is public and approved. Otherwise return deny.

The four classifications constitute the entire advisory report and grant no
permissions. The positional binding requires exactly the v2 contract, rule
and ordered cases. It rejects a changed rule or extra policy field. The
decision validator, shared Core and historical named exercises are unchanged.
Talos and Kovan retain the private row. Vera retains both tables.

Three isolated Windows App Server trials used scripted loopback responses.
The provider checked the Atlas input for the exact developer evidence,
absence of the policy table and absence of the scripted answer. Deferred
tool discovery and role-specific instructions were checked on each request.

| Trial | Supervisor time | Observed result |
| --- | ---: | --- |
| team | 16.031 s | Six roles, 12 requests, five receipts, reconciled |
| atlas-deny-all | 3.328 s to Atlas completion | Four denials rejected at public.approved before Talos, no edit |
| reword | 15.297 s | Rephrased delegation, six roles, 12 requests, five receipts, reconciled |

Both successful trials verified one isolated Kovan change, simulated Vera
review and closure of all five children. The negative control reproduces
the [pilot 12 answer](#atlas-denial-audit). These checks demonstrate the
input and enforcement behavior. Whether Luna follows the new rule remains
unknown. No live attempt was started. T006 remains blocked.

### Natural fixture SHA-256

- Requirements `f3c56742e82b80f9a34d8e8de4f116656d636728a4a9ac324185f2a968529fdc`
- Manifest `890d68f598e085a8b3452ca202c7c8f542c74b052e907715b16eac27f8156826`
- Inventory `4df47adbd21a0ab55f0158e346f55323329606adea8905c9c0be997daa6d9e7e`

## Atlas denial audit

Three offline checks at fc1122a against [pilot 12](#twelfth-pilot), candidate
b52d37e. No App Server, model call, installation change or new T006 attempt.
The live validator stopped at the first error. The following comparison
extends that evidence without treating later positions as live validations.

1. **Reconstruct the assignment.** Rendering the natural mediated fixture
   in memory reproduced the pinned guide and manifest. The supervisor base,
   [exercise](six_roles_410.py) and rendered Atlas instructions share the
   rule. Kael and Atlas agree on public-first case order. The scoped JSON
   policy sorts private first and describes current behavior, including a
   defective private approval. The exact live delegation was not retained.
2. **Compare predicted outputs.** The [supervisor](supervisor_410.py) logged
   the result digest. Using its digest function on three fixed test outputs
   gave the following comparisons. The last row matches the entire response.
3. **Check rule semantics.** Across the 16 binary vectors, the necessary
   condition allow implies public and approved admits two vectors, the
   intended one and blanket denial. Requiring equivalence admits only the
   intended vector. All 24 permutations retain one allow under equivalence.
   Ordering alone cannot explain four denials.

| Hypothesis | Test output | Live checksum match |
| --- | --- | --- |
| Explicit case order and intended rule | `allow deny deny deny` | No |
| Traverse sorted policy keys with intended rule | `deny deny allow deny` | No |
| Deny every case | `deny deny deny deny` | Yes |

The [Atlas role](../../olympus/roles/atlas.md) reserves authorization for
Kael. The wrapper prohibits approving work and asks for evidence and limits.
The exercise asks for four words without explanation. This creates competing
reporting instructions, but the observed format succeeded. Classifying a
hypothetical record grants no authority. No role instruction explicitly
requires denying public.approved. The wording "Only approved public records
may be shared" can be read as a restriction without a positive obligation.
This is a plausible explanation, not a verified account of Luna's reasoning.

**Proposed offline change.** Keep Core and the strict validator unchanged.
Align the exercise rule across the fixture, supervisor and Atlas instructions.
Use "Classify hypothetical records only. Return allow if and only if the
record is public and approved. Otherwise return deny." Specify that the four
decisions constitute the complete advisory report. Supply Atlas only the
ordered cases and rule if the original table is unnecessary. Update the
affected fixture pins and test offline before any new live authorization.

## Twelfth pilot

**Blocked on the first Atlas decision.** Windows host b52d37e started the
supervisor at 2026-12-18 22:33:23 UTC. The full EvoSpec checkpoint passed
at revision 135. The [positional fixture](#atlas-positions-v1) matched the
pinned inventory and deferred Kovan descriptor. The six-role authorization
covered Luna only, 300 seconds, USD 0 extra, zero retries and the possible
last-response overrun of 120000 inclusive input or 6000 output tokens.
ChatGPT Pro Lite reported 21% primary usage, no credits and zero balance.
No API billing route or fallback was enabled. No invoice was inspected.

| Supervisor seconds | Event |
| ---: | --- |
| 0.547 | Kael started |
| 4.219 | Atlas started |
| 6.922 | Atlas response arrived |
| 7.204 | Veyra started |
| 7.407 | Atlas completed and validation stopped the run |

The four-word count passed. The validator reported wrong_decision for
public.approved. The first word was deny where the rule requires allow.
Validation stopped there, leaving the remaining positions unverified.
There were no tool denials or accepted specialist receipts. Talos, Kovan
and Vera never started. No policy edit occurred.

Four requests were admitted. Two Kael responses and one Atlas response
accounted for 21963 input tokens including 7418 cached and 89 output tokens.
Veyra usage was unavailable at shutdown. The totals are partial.
The temporary client was removed after 10.141 seconds including setup.
The inventory, outside sentinel and monitored personal files matched.
No temporary auth file appeared. Revision 136 recorded the blocker.
AC09 remains unverified. No retry is authorized.

## Eleventh pilot

**Blocked before inference.** At 2026-12-18 22:09:31 UTC the Windows host
started the supervisor at a0191b1 with the [positional fixture](#atlas-positions-v1).
The single six-role authorization covered Luna only, 300 seconds, zero extra
charges, no retry and the possible final-response overrun of 120000 inclusive
input or 6000 output tokens. Pro Lite reported 21% primary usage, no credits
and zero balance. The CLI digest, inventory, deferred descriptor, guide,
hooks and read-only parent passed preflight.

EvoSpec recorded T006 attempt 11 at revision 131. The host forwarded only
the execution object. That object lacked the feature ID required by the
supervisor. The supervisor halted before turn/start. There were zero model
admissions, zero usage records, no specialist dispatch and no edit. The
temporary client was removed. The monitored personal file hashes and
outside sentinel matched. No temporary auth file appeared.

Offline verification against revision 131 confirmed that the selected
feature and latest task attempt provide the missing ownership evidence.
The checkpoint callback must return the full begin response. The guard
cross-checks the execution, task, attempt, session, feature, mandate and
starting revision. An execution object alone still fails closed. Revision
132 recorded the blocker. No replay or new authorization. Atlas compliance
with the positional contract remains untested on Luna.

## Atlas positions v1

Implemented after the study at e02f360. Kael still delegates in natural language.
The supervisor supplies Atlas with policy and a fixed case order in its evidence.
The binding freezes that order and includes the evidence digest in the receipt.

| Position | Case |
| --- | --- |
| 1 | `public.approved` |
| 2 | `public.pending` |
| 3 | `private.approved` |
| 4 | `private.pending` |

Atlas returns four lowercase `allow` or `deny` decisions separated by ASCII whitespace.
The natural route rejects named answers, explanations and JSON without repair or retry.
Earlier named contracts remain separate. Unit tests cover all 24 orders and 16 decision
vectors per order. Only the correct mapping passes for each order.

### Offline verification

Three of three trials used Codex App Server 0.179.0, a scripted loopback provider
and the isolated Windows editor. The provider supplied the decisions. The prompt
and evidence omitted the answer. The catalog kept `deferLoading` enabled.

| Trial | Observed result |
| --- | --- |
| team | Six roles, 12 requests, five receipts, one verified Kovan edit, reconciled in 16.562 s |
| atlas-wrong | Third decision allowed private.approved. Rejected before Talos, no Atlas receipt or edit |
| reword | Rephrased delegation, six roles, 12 requests, five receipts, one verified edit, reconciled in 16.610 s |

Both successful runs closed all five children and included simulated Vera review.
The negative control reported `wrong_decision` for `private.approved`.
These runs verify enforcement only. Luna compliance remains unverified.
No live attempt was authorized or used by this change.

### Natural route SHA-256 pins

- Guide `40baf6d65775e06e6ba9e5b3a2b81591c4cd8fa42d797914163fdeecc8fe46b2`
- Manifest `e96782c85e9b3707194b591206b1907e50a354561d2262e093da23311488ab9c`
- Inventory `377158b830033a3c67cd4cda9cd72854bbbf4de39a0c2a1517d38d68d3cb3922`

## Atlas decisions only

Offline investigation against 4e51b83 on Windows, CLI 0.179.0. Three
disposable App Server sessions used scripted loopback replies and the real
isolated editor. Only the research notes and plan are retained. No product
change, live inference, account lookup, installation change or new T006 attempt.
The [tenth pilot](#tenth-live-luna-pilot) remains blocked. AC09 is unverified.

### Proposed contract

The natural prompt asks for four decisions, while the
[Kael guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/olympus/harnesses/codex/kael-mediated.md) still requires
named entries. The existing Atlas evidence contains the original table
but no explicit decision order. Those observations do not establish the
cause of the prior unknown_case report.

Give the supervisor one immutable ordered list of the four unique case
names. Include it in the guide manifest and in the evidence digest through
the Atlas case_order array alongside the original policy. Render the same
sequence for Kael. Never derive order from JSON object serialization, Kael's
wording or Atlas's answer. The digest binds the evidence to the receipt
but is not an authentication mechanism.

| Position | Recommended case |
| ---: | --- |
| 1 | public.approved |
| 2 | public.pending |
| 3 | private.approved |
| 4 | private.pending |

For this exercise ask Atlas to return exactly four lowercase words,
each allow or deny, separated by whitespace in case_order. No names or prose.
State the disclosure rule explicitly. The input table describes current
behavior, not the required decisions. Never supply the expected answer.

The temporary [guard](lab_410/pilot_guard.py) variant
limited the original answer to 128 characters, split on whitespace and
required four valid words. It required four distinct known keys, paired
them with the words by position and ran the existing matrix validator on
those pairs. The receipt still hashed the unmodified answer. Preserve the
native assignment binding and frozen inventory checks. Use an explicit
contract version in any implementation. Never silently retry a malformed
named answer as a positional one.

### Offline observations

Temporary copies of the [supervisor](supervisor_410.py) and
[fixture](six_roles_410.py) replaced the conflicting guide clause and
added the Atlas-only instructions. The receiver independently checked the
ordered developer evidence and absence of the scripted answer in the input.
For each order, exactly one of 16 possible decision vectors passed.

| Session | Scripted response | Outcome |
| --- | --- | --- |
| Standard order | `allow deny deny deny` | Six roles reconciled |
| Permuted order | `deny deny allow deny` | Six roles reconciled |
| Standard order with private approval allowed | `allow deny allow deny` | wrong_decision for private.approved before Talos, no edit |

The permuted list was private.pending, private.approved, public.approved,
public.pending. Each successful run verified 12 requests, five original
receipts, one isolated edit, verified delivery, review and closure. Tool
deferral checks remained active. The standard temporary manifest was
`e5477900ec9285694a306d12079012cd67c8898f02fb2d10e71c3e2f00fe95b5`.
The permuted manifest was
`da43fb755c1f9751dcf32838db187053d83c02ca88389d07d181cc6b74070c19`.

This verifies transport and strict positional checking with scripted
answers. It cannot prove Luna follows the order or distinguish swaps of
two identical deny values. All three offline sessions are spent.

## Tenth live Luna pilot

**Blocked at Atlas collection.** Windows CLI 0.179.0, candidate 5c2a9fa,
2026-12-18 at 21:47:19.951490 UTC. EvoSpec recorded T006 attempt ten at
revision 123 and the blocker at 124. The 28 pilot and 14 Kovan unit tests
passed. Preflight matched the [deferred fixture](#deferred-kovan-function),
checked deferLoading on the nested function and found its name only in
Kovan's generated instructions. No remote request bodies were captured.

The operator authorized six Luna roles and one attempt with a 300-second
limit, 294-second watchdog and possible last-response overrun of 120000
inclusive input or 6000 output. ChatGPT Pro Lite reported 21% primary
usage, no credits and zero balance. No paid API key, credit purchase,
fallback or retry. No independent invoice was collected.

| Seconds | Observed |
| ---: | --- |
| 0.578 | Kael started with Luna low, read-only and approval never |
| 4.266 | Atlas started with Luna medium |
| 7.641 | Atlas response arrived |
| 7.656 | Veyra started with Luna low |
| 8.172 | Atlas completed. The supervisor halted during result validation |
| 8.265 | Disposable environment removed |

The [validator](lab_410/pilot_guard.py) reported
unknown_case. At least one key did not match the four allowed names under
ASCII case normalization. No raw key was retained. This does not establish
whether the associated decision was correct. No PreToolUse denial, accepted
receipt, final Kael answer or edit. Talos, Kovan and Vera never started.
Autonomous use of the deferred function by Kovan remains unverified.

Four requests were admitted. Two Kael responses and one Atlas response
accounted for 21922 input tokens including 7428 cached and 107 output
including zero reported reasoning. Veyra usage was missing at shutdown.
These are partial counts. The fixture, outside sentinel and monitored
personal file hashes matched. No temporary auth file appeared. AC09
remains unverified. No further attempt is authorized.

## Deferred Kovan function

Implemented against 1ae9e8c. The [descriptor](lab_410/kovan.py)
sets deferLoading on the nested function. The [Kovan guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/olympus/harnesses/codex/kovan-mediated.md)
alone names the operation and its three typed arguments. Shared instructions
retain the restriction in generic terms. The historical --role-tools projection
explicitly requests its original eager catalog in the isolated simulation only.
That projection was not used in these checks.

The [natural harness](native_identity_410.py) used Windows CLI 0.179.0,
Python 3.12 in isolated mode, the native App Server, disposable Windows
editor and scripted loopback replies. Its updated guide manifest is
`a6717b34867269099a32eee2afaef877f8a38010c4b3abf3c182f57cef25a984`.
The complete initial inventory digest is
`d67da6506202e9ed7833a8b837c3d64549ac4bfee102bc4c424f42c5631361e9`.

| OLYMPUS_410_NATURAL | Observed outcome |
| --- | --- |
| team | 12 requests, one verified edit, five receipts and closures, reconciled at 16.703 s |
| kael-denied | One root request. PreToolUse rejected a guessed call from Kael before dispatch or edit. |
| atlas-json | 12 requests with flat Atlas JSON, one verified edit, five receipts and closures, reconciled at 16.453 s |

The [receiver](six_roles_410.py) checked all 25 requests. No catalog
advertised the function name. Only Kovan requests 8 and 9 in each positive
run contained it, with the only message mention in developer context.
The negative control injected the known call in the simulated response.
The original caller binding and outside_allowlist denial were verified.
The [renderer tests](../../tests/harness-core/test_renderer_kovan.py)
also check the registration field and generated instruction scope.

This reduces exposure. The namespace can remain visible, and knowing a
name grants no authority. The simulated provider already knew the call.
Autonomous discovery by Luna remains unverified. Three authorized sessions
were used. No real inference, personal installation change or new T006
execution. The ninth live attempt remains spent and AC09 remains blocked.

## Kovan tool visibility

Offline investigation at 1d429c8 on Windows, pinned Codex CLI 0.179.0.
Three native App Server sessions used scripted loopback responses. No
subscription, actual inference, installation changes or new T006 attempt.
The ninth live denial remains the last real observation. AC09 is unverified.

### Why Kael sees the tool

The [supervisor](supervisor_410.py) registers the [policy namespace](lab_410/kovan.py)
on the root thread through dynamicTools. The [fixture](native_identity_410.py)
enables multi_agent_v2_dynamic_tools, so native children inherit the catalog.
The default presentation includes olympus_policy__set_flag in the description
of functions.exec. Separately, READY_BASE and the [Kael guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/olympus/harnesses/codex/kael-mediated.md)
name the function in shared instructions. A prohibition therefore also
reveals its name. The [Kovan guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/olympus/harnesses/codex/kovan-mediated.md)
adds its own role-specific mention. Visibility does not prove why Kael chose it.

The local experimental JSON schema exposes deferLoading on a function
inside DynamicToolNamespaceTool. Neither that branch nor the namespace
specification exposes an agent allowlist. The existing
[native catalog investigation](#native-catalog-investigation) explains why
turning off inheritance also costs Kovan the tool and why isolation is
incompatible with this native delegation route.

### Three controlled sessions

Temporary copies of the natural team harness used the same local provider,
real hooks, Windows editor, native bindings and unmodified authorization
checks. No provider request was rewritten. For each first role request,
inspect additional_tools separately from message content, including custom
exec descriptions. The third run also checked both tokens across each
complete outgoing request body.

| Scenario | First catalogs containing set_flag | First message contexts naming set_flag |
| --- | --- | --- |
| Original registration and instructions | 6/6 via exec | 6/6 |
| Nested function deferLoading enabled | 0/6 | 6/6 |
| Deferred, shared mentions replaced, Kovan guide unchanged | 0/6 | Kovan alone |

For the second and third sessions, copy kovan.TOOL and set
`tools[0].deferLoading = true` on the nested function. For the third session,
replace the dotted name in READY_BASE and the rendered root AGENTS.md with
`the restricted proposal tool`. Preserve the ban on direct use. Pin the
temporary guide manifest to
`2c4c8cd105fc98013fcaa71e29c07ba52e417492ced2baf1ce9d33813230d449`.
An initial preparation check found a duplicate phrase in the historical
template and stopped before starting Codex. Only the active template was
then changed. No additional App Server session ran.

Each run completed 12 simulated requests, one verified disposable edit,
five specialist receipts and closure. In the third run set_flag appeared
only in Kovan requests 8 and 9. The namespace olympus_policy still appeared
in all 12 bodies. No first catalog advertised tool_search. The script
already knew the call name and arguments. Success demonstrates routing
of a known call, not autonomous discovery or reliability with Luna.

### Recommendation

Use deferral and generic shared wording as an opt-in visibility reduction
only. Keep the Kovan-only typed proposal contract in specialist context.
Retain PreToolUse, the exact native child and turn binding, single-use grant,
argument checks, frozen inventory and independent delivery verification.
A guessed name must still be denied for every other actor. Do not infer
a native per-role catalog or authorization boundary from these results.
Strict registration for Kovan alone requires a verified role-scoped native
API or a separately designed host-mediated proposal protocol. Do not turn
arbitrary assistant text into an edit or substitute a second orchestrator.
No product defaults or live launch configuration were changed.

## Ninth live Luna pilot

**Blocked before dispatch.** Windows CLI 0.179.0, commit c533f42, 2026-12-18
20:48:21.646534 UTC. The 28 pilot unit tests passed before launch.
EvoSpec recorded attempt nine at revision 115 and its blocker at 116.
The six-role fixture retained the [natural delegation manifest](#eighth-live-luna-pilot)
and the [updated Atlas validator](#atlas-format-validation).

The operator authorized one Luna-only attempt with a 300-second limit,
294-second watchdog and possible last-response overrun of 120000 inclusive
input or 6000 output. ChatGPT Pro Lite reported 19% primary usage, no
credits and zero balance. No API key, credit purchase, fallback or retry.
There was no independent invoice check.

| Seconds | Observation |
| ---: | --- |
| 0.563 | Kael started with Luna low, read-only and approval never |
| 3.531 | One matched response, 7504 input and 53 output, zero cached or reasoning |
| 3.582 | PreToolUse denied olympus_policy.set_flag with outside_allowlist |
| 3.594 | Watchdog stopped the client |
| 3.677 | Disposable environment removed |

The supervisor correlated the call with Kael. Only Kovan may propose this
operation. No specialist started and no editor ran. The original inventory,
outside sentinel and monitored personal configuration hashes matched.
No temporary auth file appeared. There was no final answer or receipt.
The new Atlas validator was never reached in this run. The event does
not explain why Kael selected that tool. AC09 remains unverified.
No further submission is authorized.

## Atlas format validation

Offline follow-up to f7772cd. The eighth pilot retained a digest, so this
change cannot establish whether Atlas made a decision error or used a
different format. T006 remains blocked and AC09 unverified.

The [validator](lab_410/pilot_guard.py) consumes
the entire answer. It requires exactly one decision per case in any order.
Only public.approved may be allow. Public.pending, private.approved and
private.pending must all be deny. ASCII case is ignored. The canonical
prompt, identity checks and digest of the original response are unchanged.

Accepted presentations include plain entries with equals or colon, whitespace,
commas or semicolons between entries, a final period, inline code around
individual entries, consistent dash or star lists and flat JSON objects
with dotted keys and string decisions. The limit is 4096 characters.
Reject ambiguous prose, unknown or duplicate names including JSON keys,
missing entries, booleans, nested values and incorrect decisions.
The supervisor records a bounded reason and, when known, the recognized
case name. It never repairs a wrong answer or saves the raw response.

The [unit suite](../../tests/harness-core/test_renderer_pilot.py) exercised
16 decision vectors in all 24 orders and four presentations. Exactly 96
of 1536 variants passed, all encoding the same correct decisions.

### Three native offline checks

Windows CLI 0.179.0 with a scripted loopback provider, disposable project
and the existing isolated editor. Scenarios use OLYMPUS_410_NATURAL with
the [offline command](#offline-natural-pilot).

| Scenario | Observed outcome |
| --- | --- |
| atlas-text | Mixed separators and case. Reconciled in 18.047 seconds. |
| atlas-wrong | JSON allowed private.approved. Recorded wrong_decision for that case. Stopped before Talos without an edit. |
| atlas-json | Correct flat JSON. Reconciled in 17.266 seconds. |

Both positive runs verified all six roles, 12 simulated requests, five
original receipts and closures, one isolated edit and verified delivery.
All three authorized attempts were used. No live inference, account access,
new T006 submission or installation change.

## Eighth live Luna pilot

**Blocked at Atlas validation.** On 2026-12-18 at 20:10:44.323277 UTC the
dedicated live-8 route ran once on Windows, CLI 0.179.0, commit 3edc761.
EvoSpec recorded the checkpoint at revision 109 and the blocker at 110.
The seven prior permissions remain spent. The offline natural entry
continues to reject subscription routing. The 25 pilot unit tests passed.

The operator authorized six Luna roles, one attempt, 300 seconds with a
294-second watchdog, zero extra charges and a possible last-response
overrun of 120000 inclusive input or 6000 output. The preflight observed
ChatGPT Pro Lite at 18% primary usage, no credits and zero balance. No
API key, paid fallback, credit purchase or retry. No independent billing
statement was collected. The guides matched the [offline run](#offline-natural-pilot).
The full disposable manifest was
`314e8bed6e02f816a77314c5bb2c1bb6b1cfb964d8c280eca2d8c82d59892440`.

| Seconds | Observed |
| ---: | --- |
| 0.531 | Kael started with Luna low, read-only and approval never |
| 3.734 | Atlas started with Luna medium |
| 6.891 | Atlas response arrived |
| 7.078 | Veyra started with Luna low |
| 7.422 | Atlas turn completed. The supervisor rejected the result during collection |
| 7.505 | Temporary environment removed |

Both plain assignments passed the hook and native binding checks. No
PreToolUse denial occurred. The [validator](lab_410/pilot_guard.py)
saw four whitespace-separated entries and rejected at least one during
name, separator, uniqueness or decision validation. The result digest
alone cannot identify the failing entry. No specialist receipt, Kael final
answer or edit. Talos, Kovan and Vera did not start.

Four requests were admitted. Two Kael responses and one Atlas response
accounted for 22123 input tokens including 7495 cached and 114 output
including zero reported reasoning. Veyra had no usage record at shutdown.
These are partial counts. The disposable inventory and outside sentinel
were unchanged, no temporary auth file appeared and the monitored personal
file hashes matched. AC09 remains unverified. No further attempt authorized.

## Offline natural pilot

Implementation against f93cad0 on Windows with Codex CLI 0.179.0.
All three authorized offline runs passed. The native App Server, Windows
editor and hook decisions were real. A loopback provider scripted every
model response, including Vera's assessment. No live inference, account lookup,
installation change or new T006 execution. AC09 stays unverified.

| OLYMPUS_410_NATURAL | Supervisor seconds | Outcome |
| --- | ---: | --- |
| team | 15.843 | Six roles, 12 requests, one verified delivery, five receipts and closures, reconciled |
| invalid | 1.203 | Forged task reference denied before Atlas started, one root request, no edit |
| reword | 16.110 | Rephrased questions, same six-role outcome and all five scoped receipts |

In a fresh PowerShell session, set the variable above to one scenario.
The command for a separately authorized reproduction from the repository root is
`python3.12 -I -B specs/009-shared-olympus-core-for-opencode-and-codex/native_identity_410.py --editor team`.
The host checks the six required Win32 imports before opening the App Server.
When isolated Python cannot find win32con, it temporarily adds only the matching
user pywin32 bindings and DLL paths during preload. It restores the search path
and closes the DLL directory handle. No package installation or .pth execution
is needed. The editor and Codex retain their separate isolated environments.

### Evidence boundary

The [renderer](../../scripts/render_harnesses.py) selects plain questions
only for the opt-in mediated host. The [supervisor](supervisor_410.py)
rejects subscription use on this route. It appends a canonical block to
each temporary specialist configuration from a fixed boolean fixture.
The pinned guide manifest is
`3afd6f7ab0e917dd69a70f38d1093af50bf741b63466553e3ef1447af8e49794`.
Before dispatch it compares every block with the scope derived from the
verified original and the sole permitted postcondition. Only Kael dispatches.

The [hook](pilot_hook_410.py) rejects structured assignments, reserved
references and blank or oversized questions. The supervisor correlates
the native call with separate SHA-256 digests of the question and role data.
The [scripted provider](six_roles_410.py) independently checks the plain
agent message, exactly one matching developer block per specialist, and
no role block for Kael. The harness checks the original result and both
digests in each receipt. The target in Vera's block is precomputed. The
supervisor verifies Kovan's delivery and the complete frozen inventory
before admitting Vera. Both successful runs verified the outside sentinel
and the single permitted policy change.

The renderer regression suite passed 83 tests, Core qualification passed
and the 12 managed OpenCode outputs matched. These checks do not establish
arbitrary prose safety, dynamic project evidence or how Luna will delegate.
The [earlier investigation](#natural-delegation) below is historical.

## Natural delegation

Offline investigation at 6a76be8, Windows Codex CLI 0.179.0. Three disposable
runs exhausted the operator limit. No new T006 execution, subscription login,
inference or installation change. AC09 remains blocked. The production adapter
and the live launcher retain their original contract.

**Partial result.** A plain question can reach a native specialist alongside
a separate role-specific evidence block. This was observed on the scripted
loopback provider for four specialists. No run completed the full exercise.

| Probe | Variation | Observation |
| --- | --- | --- |
| 1 | PreToolUse returned updatedInput with a host-built JSON message | Atlas received the original question unchanged. The probe stopped on the missing wrapper. |
| 2 | Prefix each disposable role guide with fixed data | Atlas started. The simulated request ended without usage. No delivery conclusion. |
| 3 | Append each role block and inspect requests before scripted replies | Eight requests observed. Atlas, Veyra, Talos and Kovan received the plain question and exactly one matching block in developer context. Kael requests contained no role markers. |

The first probe tested updatedInput alone with no permission override.
The second and third differed in both placement and instrumentation.
These runs cannot establish that placement caused the second failure.

### Offline method and limits

Temporary copies of [the native harness](native_identity_410.py) used the
host scenario with the existing script-only provider. In [the team fixture](six_roles_410.py)
the scripted Kael sent the question string alone through spawn_agent.message.
The disposable [hook](pilot_hook_410.py) retained identity, order and launch
checks, validated question text and built the assignment from the host scope.
That local check cannot prove delivery. The third probe independently matched
the original question in the agent message and the expected role marker and
canonical JSON in each outgoing child request before returning scripted data.

For probes two and three, before inventory capture the fixture extended only
developer_instructions in disposable specialist TOML. It verified the parsed
configuration against the original plus that change. The source was the pinned
boolean exercise, scoped with [role_evidence](lab_410/pilot_guard.py).
Atlas received the original policy, Veyra an empty object, Talos and Kovan
the original private row. This checks fixture markers, not arbitrary prose
leakage or model understanding. The modified inventory is a different candidate.

Probe three reached [the editor](lab_410/kovan_windows.py)
and stopped at import win32con before applying the edit. The isolated Python
host used -I, excluding the user site where pywin32 was present. The retained
trace ended at that import. No rejection was recorded. Vera, effect delivery,
review and reconciliation were not verified. For future authorized work,
check host dependencies before launch and keep the editor sandbox intact.

### Design recommendation

Keep Kael as the only dispatcher. Bind the plain question to the native call
and derive data from verified host state. Use fixed keys and typed booleans
only in this fixture. Never interpolate arbitrary repository or model text
into developer instructions. Treat any role data as evidence without authority.
Retain the existing manifest, identity and permission checks with a separately
reviewed manifest for any future candidate. Bind a digest of the role payload
to its receipt. A precomputed target is a prediction. For Vera require a
verified delivery, reread the frozen candidate and compare both tables before
admitting a review request. Stop on any mismatch. General dynamic evidence
delivery remains open. No further probe or live attempt is authorized.

## Seventh live Luna pilot

**Blocked before Atlas started.** On 2026-12-18 at 19:47:10.868323 UTC,
Windows Codex CLI 0.179.0 ran live-7 once against 54afb74. The launcher
advanced its expected checkpoint from six to seven. The 22 pilot tests
passed before launch. EvoSpec recorded attempt seven at revision 101 and
the blocker at 102. No retry or fallback.

The operator authorized one six-role Luna-only submission with a 300-second
limit, 294-second watchdog, zero extra spend and a possible final-response
overrun of 120000 inclusive input or 6000 output. Native ChatGPT Pro Lite
reported 18% primary usage, no credits and zero balance. No paid API key,
credit purchase or independent billing statement. The fixture matched the
[sixth manifest](#sixth-live-luna-pilot). The guide and supervisor passed
preflight. Kael alone ran on gpt-6-luna low, read-only with approval never.

| Seconds | Observed |
| ---: | --- |
| 0.547 | Kael started |
| 3.747 | PreToolUse denied collaboration.spawn_agent from Kael to Atlas with assignment_json |
| 3.857 | Temporary directory removed |

One admission matched one response with 7576 input, 89 output, zero cached
and zero reasoning tokens. No root answer, pending or bound specialist,
receipt or policy edit. The outside sentinel and monitored personal files
were unchanged. No auth file was written in the disposable home.

The [hook](pilot_hook_410.py) reached assignment validation after checking
the requested role, task name, fork mode, extra fields and order. The
[validator](lab_410/pilot_guard.py) emits assignment_json
for a missing or non-string message, or a JSON decoding failure. No message
was retained. Evidence comparison was never reached. The sixth attempt
cannot be reclassified from this result. AC09 remains unverified.

## Spawn denial audit

Offline follow-up at aaaec73. The [sixth pilot](#sixth-live-luna-pilot)
identified Kael by native correlation. The recorded root shape and tool
mapping are consistent with the dedicated spawn branch. Neither a blanket
ban on delegation nor any particular invalid argument follows from the log.

Replaying the hook and guard from 2422f85 in an isolated Python process
produced outside_allowlist for every synthetic fault below. No original
arguments were retained. These are distinguishable examples, not a ranking
of likely causes.

| Single injected fault | New private reason |
| --- | --- |
| Task name differs from specialist | spawn_task_name |
| Fork requests inherited context | spawn_fork_turns |
| Extra argument | spawn_extra_fields |
| Message is not JSON | assignment_json |
| Policy differs from host evidence | assignment_evidence |

The [hook](pilot_hook_410.py) now reports the first failed check. Identity,
model, turn, session, prerequisite order, duplicate dispatch, invalid
assignment fields and host state errors have separate codes. A prior halt
still wins. The [guard](lab_410/pilot_guard.py)
records only known reason codes and specialist names alongside the existing
metadata. requested_role is an untrusted target, not evidence of startup.
bound_role identifies the caller only after supervisor correlation.
The client still receives only the generic pilot-denial-410 refusal.
No arguments, free-form errors or unredacted identifiers enter the record.

The [pilot tests](../../tests/harness-core/test_renderer_pilot.py) passed
22 cases including a table of 19 isolated hook denials. The broader renderer
suite passed 80 tests including those 22. Windows Codex CLI 0.179.0 with
scripted loopback responses passed three native_identity_410.py --editor team
controls selected through OLYMPUS_410_THIRD. In host-scope the supervisor
attributed assignment_evidence to Kael requesting Atlas before a child ran.
host-deny retained the Kovan tool refusal. host completed 12 requests with
five specialist receipts and one isolated edit. No real inference, account
access, installation change or new T006 attempt. No policy relaxation.

## Sixth live Luna pilot

**Blocked at first dispatch.** Windows, Codex CLI 0.179.0, commit 2422f85.
On 2026-12-18 at 19:08:05.777314 UTC the supervisor started live-6.
EvoSpec recorded T006 attempt six at revision 95 and the blocker at 96.
The authorization covered one submission for the six roles with Luna only,
300 seconds, a 294-second watchdog, no retries and no additional charges.
The operator accepted possible last-response overrun of 120000 inclusive input
or 6000 output including reasoning. Native ChatGPT Pro Lite reported 17%
primary usage, no credits and zero balance. No paid fallback or API key.
No independent invoice was collected.

The disposable fixture matched manifest
`68f26a9ed64ed533d7aca974bfe90323eab40939e89bf1b9582b527d76f31320`.
Root trust, pinned guide, developer confirmation, three trusted hooks,
read-only sandbox and approval never passed the host checks. This cannot
prove how Luna interpreted the guide.

| Seconds | Observed |
| ---: | --- |
| 0.547 | Kael started on gpt-6-luna low |
| 4.431 | PreToolUse denied collaboration.spawn_agent attributed to Kael |
| 4.438 | Watchdog observed the denial and stopped the client |
| 4.525 | Temporary directory removed |

One admission matched one response, 7570 input including zero cached,
91 output including zero reasoning. No root answer, pending or bound child,
specialist receipt or policy change. The outside sentinel stayed intact.
No auth file was written in the temporary home. Monitored personal settings
and agent file hashes matched after cleanup.

The [hook](pilot_hook_410.py) permits constrained Kael spawns. The
[recorder](lab_410/pilot_guard.py) collapses multiple
failures into outside_allowlist. Neither the failing check nor the requested
specialist can be recovered from this record. Preserve the restrictions and
distinguish validation stages offline before considering another trial.
No retry authorized. Earlier preparation notes are historical.

## Supervisor readiness

Against the [fifth baseline](#offline-guide-audit) at 4994264, the
[supervisor](supervisor_410.py) now sends a fixed host confirmation in
developerInstructions on thread/start. The scripted provider observed it as
the second developer text, after the base rules. The complete Kael guide
appeared once in user context. The separate user request still asks for
delegation. No project text is promoted to developer authority.

Before confirming readiness the host checks the pinned manifest and root guide,
trust, discovery byte limit, competing home and override files, disabled features
and three trusted hooks. It rechecks discovery and configuration after thread
creation and verifies effective sandbox, model and hooks before the root turn.
These checks cannot attest what a remote model received or understood.

Kael alone dispatches. A native spawn registers a pending role. At child turn
start the host checks parent, session, role, model, effort and inventory, then
binds the assignment before admitting the child request. Readiness grants no
write authority. Only the isolated Kovan editor can change the disposable policy.

| Kael report | Interpretation |
| --- | --- |
| GUIDE_MISSING / GUIDE_TRUNCATED / GUIDE_CONFLICT | Absent, visibly incomplete or incompatible guidance |
| HOST_NOT_READY | Missing supervisor readiness |
| BINDING_MISSING / BINDING_MISMATCH | Explicit host failure after dispatch |

The audit separates reported codes from verified pending and bound roles,
the binding count at answer time and the terminal outcome. It keeps a digest
of the developer confirmation. Unknown labels collapse to unknown. Historical
GUIDE remains readable. No answer body or native identifier is needed for this diagnosis.

Run the [Windows rehearsal](native_identity_410.py) from the repository root
in a fresh PowerShell session with the pinned App Server and scripted loopback provider.

```powershell
$lab = "specs/009-shared-olympus-core-for-opencode-and-codex"
try {
    foreach ($case in "missing", "binding", "team") {
        $env:OLYMPUS_410_READY = $case
        python3.12 -B "$lab/native_identity_410.py" --editor team
        if ($LASTEXITCODE) { throw $case }
    }
} finally {
    Remove-Item Env:OLYMPUS_410_READY -ErrorAction SilentlyContinue
}
```

Both injected early reports (GUIDE_MISSING and premature BINDING_MISSING)
ended before dispatch with zero bindings and no editor launch. The six-role
script completed 12 requests, five distinct receipts, one isolated edit and
no pending bindings. All nine historical discovery controls passed.
The fifth launcher only replays offline. A sixth live attempt would require
fresh approval and a matching EvoSpec checkpoint. None was requested or used.
Re-estimate context before any live proposal. The fifth failure remains unexplained.

## Offline GUIDE audit

Baseline fb5ecd8, Windows CLI 0.179.0. The isolated App Server delivered one
complete Kael guide to the local provider. The [fifth live pilot](#fifth-live-luna-pilot)
retained no request body or free answer text. Its GUIDE code is a root report.
The supervisor records that code from the answer and does not assign it after a
failed filesystem check. The original cause remains undetermined.

### Reproduction and source selection

Run the [audit](guide_audit_410.py) from the repository root on the pinned
Windows host with the native fixture prerequisites.

```powershell
python3.12 -B specs/009-shared-olympus-core-for-opencode-and-codex/guide_audit_410.py
```

The baseline ran launch_fifth with the original manifest, rendered guide
and prompt hashes. The other cases used the offline supervisor with isolated
source or config changes. The subscription gate was unchanged. Each successful
request went to a scripted loopback provider that always returned FAIL GUIDE.
That reply tests diagnostic handling only. It cannot demonstrate how Luna
would classify either a present or a missing guide.

| Control | Observed at first local request |
| --- | --- |
| Root, 32768 bytes | One complete guide, same content after trimming the final newline |
| Missing project file | No project instruction block |
| Project AGENTS.override.md | Only the override, original guide absent |
| 512-byte project limit | Only the prefix, 511 bytes after trimming |
| Zero project limit | No project instruction block |
| Disposable home AGENTS.md | Home marker before the complete project guide |
| Home override and home AGENTS.md | Home override replaced the home marker, project guide retained |
| Explicit developerInstructions | Additional developer text after the base, project guide unchanged |
| Nested thread cwd | Windows error 5 loading AGENTS.md before turn/start, zero requests |

The nested control changed the thread working directory while leaving the
server at the project root. This launch is outside the supported rendering
contract. It does not establish nested text precedence. Its error occurred
before any answer and cannot explain the recorded fifth terminal answer.
An initial lab assertion expected normal server exit after the scripted
early return. The audit now accounts for the supervisor terminating the
incomplete run and still checks the specific terminal outcome and cleanup.

### Instruction roles and interpretation

In the baseline request, the first developer text contained FIFTH_BASE.
Five more developer parts carried skill, permission, tool and multi-agent
context. The native delegation constraint requires an explicit request for
delegation. The last user request explicitly calls for both initial spawns.
The runtime restriction alone does not establish a conflict here.

The first user text contained the wrapped AGENTS.md instructions. The next
was environment context, then FIFTH_PROMPT. The file was 6471 UTF-8 bytes and
its trimmed body 6470 bytes. Neither the project guide nor the final request
was a developer message. The developer-level host limits remain applicable
to both. Order and role were measured on the local wire. No inference was
used to test conflict resolution or hidden service-side processing.

Two ambiguities remain in the [mediated guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/olympus/harnesses/codex/kael-mediated.md)
and [launch instructions](supervisor_410.py). They require a discovered guide
while prohibiting discovery calls. The pre-dispatch section says to stop on missing host bindings, although
a concrete child binding is created only after the native child turn starts. A model could interpret these as missing prerequisites.
Neither hypothesis is confirmed by the answer digest.

Before a separately authorized trial, distinguish host readiness from later
per-child binding. Have the host attest only checks it actually performed,
tell Kael to use the supplied project block without reading files, and
distinguish missing, truncated and conflicting guidance in bounded diagnostics.
The developer control verified placement only. Do not promote arbitrary
repository content into developer instructions or claim a delivery guarantee
from a filesystem hash. No production prompt or live launch policy changed.

All nine controls passed. The separate six-role scripted regression reconciled
five receipts in 12 local requests. The renderer suite passed 76 tests, Core
qualification passed and all 12 OpenCode managed outputs matched. No new
T006 attempt, account access or installation change.

## Fifth live Luna pilot

**Blocked before dispatch.** On 2026-12-18 at 10:38:10.448820 UTC, candidate
71f38f2, the prepared launch_fifth entry ran once with the native subscription
and CLI 0.179.0 on Windows. EvoSpec recorded attempt five at revision 87 and
the blocker at revision 88. No retry. Earlier preparation notes are historical.

The operator accepted the possible final-response overrun for this submission
only. Limits were 120000 inclusive input, 6000 output including reasoning,
300 seconds with a 294-second watchdog, no fallback and zero additional spend.
All three hooks were trusted. ChatGPT Pro Lite reported 16% primary usage,
no credits and zero balance before submission. No API key, paid fallback or
credit purchase was used. No independent invoice was collected.

| Elapsed seconds | Observation |
| ---: | --- |
| 0.671 | Kael started with Luna low, read-only sandbox and approval never |
| 3.062 | One 166-byte final answer, reported verdict FAIL and reason GUIDE |
| 3.546 | One admission matched one response, 7419 input, 0 cached, 37 output, 0 reasoning |
| 3.562 | Root completed, supervisor recorded ended_before_dispatch |

Five Luna specialists were configured. None launched. No denial, threshold
halt, receipt, editor proposal, change or review. The supervisor failed
closed and the server exited with code 1. All eight initial fixture hashes
matched after shutdown. The disposable home was removed and monitored
personal files matched the baseline.

The reported code identifies a guide concern, not its precise cause. The host
checked the rendered guide set before launch. An offline render reproduced a
6471-byte Kael guide below the 32768-byte limit with no unresolved template
markers. File presence does not establish what the model saw or interpreted.
Only the answer digest and bounded metadata were retained. Before considering
another submission, inspect guide discovery and authority evidence offline.

- Fixture SHA-256 `68f26a9ed64ed533d7aca974bfe90323eab40939e89bf1b9582b527d76f31320`
- Rendered guide SHA-256 `944d19ba065e8a82e87bc9e4e2f0fcfeabf917fd6af32de6ae0c8db4b43ca4a3`
- Prompt SHA-256 `a238c0f3b61b64bedcf9e6896adc87f7afa00ba69d52d188cdcd1fc7ec3d2fe5`
- Answer SHA-256 `8024e61eee216c16e27671a845afdd01ffd77349572bbe5c124a7e2bb12e0b0f`

## Fifth pilot preparation

2026-12-18 against f8b6f24, Windows CLI 0.179.0. Offline only. Four attempts
remain spent. No live authorization, login, account lookup, installation
change, T006 begin or submission. AC09 remains unverified.

### Full request comparison

Use the existing local Node installation with tiktoken resolvable and the
Windows editor prerequisites from the [previous comparison](#paired-rehearsal).

```powershell
$spec = "specs/009-shared-olympus-core-for-opencode-and-codex"
python3.12 -B "$spec/compare_context_410.py" --pilot-five
```

Three fresh disposable App Servers used the same base (221 tokens), Kael
guide (1269) and prompt (156) as the proposed subscription path. Full tool
catalogs were retained with direct messaging disabled. Every run verified
six Luna roles, five native receipts, one isolated change, specialist closure
and reconciliation. In the separate case the first two spawns used different
responses. The reword case varied questions, whitespace and JSON key order.

| Local o200k_base counts | Grouped | Separate | Reworded |
| --- | ---: | ---: | ---: |
| Requests | 12 | 13 | 12 |
| Serialized input arrays | 97749 | 105858 | 97900 |
| Tool entries included above | 51914 | 56381 | 51926 |
| Entire wire JSON | 105514 | 114367 | 105509 |
| Margin below 108000 input | 10251 | 2142 | 10100 |
| Margin below 120000 input | 22251 | 14142 | 22100 |
| With one extra late request | 107464 | 115573 | 107633 |
| With two extra late requests | 117179 | 125288 | 117366 |
| With longer results and one extra request | 109464 | 117573 | 109633 |
| Serialized reply items | 1129 | 1132 | 1141 |
| Output with 277 reasoning tokens per call | 4453 | 4733 | 4465 |
| Output with 500 reasoning tokens per call | 7129 | 7632 | 7141 |

Counts are local serialization proxies, independent of synthetic usage events.
All repeated input counts, including potentially cached content. The tools
and transport rows are not added to input. No historical model calibration
or tool projection is applied to these new guides. IDs and scheduling vary.
Each extra request is costed like the last Kael input. Longer replies add
100 tokens per carried specialist message (15 appearances) and another
500 for five results in the extra request. These are sensitivity scenarios.
Actual Luna usage, billing and hidden reasoning were not measured.

Prefer grouped spawns. All three measured input proxies fit the planning
target. Separate launches plus another wait exceed that target. Two extra
late calls can cross the input stop. The output stop has room for about 374
reasoning tokens per response in the separate case at the scripted reply size.
Neither cap is guaranteed by the post-response meter.

### Native launch contract

The [supervisor entry](supervisor_410.py) now exposes launch_fifth for an
already initialized isolated App Server. It does not load credentials or
create a subscription session. The local comparison always selects offline
and cannot select the subscription path via a scenario. Both routes start
a read-only Luna thread without fallback, attach the scoped editor tool,
use identical instructions and retain the five specialist bindings. The
historical supervise entry still rejects live providers.

For a future separately authorized run the trusted host must create a new
disposable client, verify the source revision, configure the three trusted
hooks, initialize the client and check its home. Supply the native transport,
an authorization callback and an atomic EvoSpec checkpoint callback. Both
callbacks receive the attempt label and frozen candidate digest. Authorization
must cover the one attempt, the retrospective final-response risk, five-minute
limit and zero extra spend. A local exclusive claim prevents reusing the lab.
The host must begin T006 only once across labs and return the fresh execution
receipt for attempt five directly before turn/start. No callback is installed
by default. Do not rewrite the supervisor source or reuse prior approvals.

Subscription checks cover the native ChatGPT route, ordinary quota, zero
credit balance, disabled retries and Luna effort availability. The admission
checks used synthetic objects only. A real session must recheck entitlement
and zero-cost conditions. The 294-second watchdog reserves teardown time.
The first response crossing either threshold can still exceed the budget.

## Supervisor references for five specialists

2026-12-18, baseline 67ddd49, Windows CLI 0.179.0. This supersedes the
Atlas-only exact-message experiment below. Only the disposable App Server
and scripted local provider were used. T006 remains blocked at four attempts.

### Contract

Kael alone calls spawn and wait. The [supervisor](supervisor_410.py) observes
and validates those launches. It neither chooses a specialist nor synthesizes
an answer. The host_references option requires mediated rendering. Without
the option the six standard and six mediated outputs each matched their
respective baseline byte for byte. No change to Core, subscription admission,
installation or the normal OpenCode route.

Each delegated message contains a free question and an evidence object.
The host supplies the fixed disclosure rule in the exercise instructions.
The [hook](pilot_hook_410.py) checks the role, launch shape, order and typed
evidence before launch. It rejects duplicate JSON keys, changed facts, extra
fields and model-supplied assignment labels. Object ordering, whitespace and
the wording of the question do not establish identity. The question conveys
intent only and cannot grant permissions. This checks facts and identity,
not the semantic correctness of arbitrary prose.

| Role | Evidence from the pinned exercise | Result boundary |
| --- | --- | --- |
| Atlas | Original policy | Exactly four distinct correct decisions |
| Veyra | Rule only, empty evidence object | Original findings on the unchanged candidate |
| Talos | Original private row | Original assessment before Kovan may start |
| Kovan | Original private row | Single mediated operation, verified effect and delivery |
| Vera | Complete before and after tables | Frozen verified candidate and independent PASS required |

The supervisor creates a one-use [binding](lab_410/pilot_guard.py)
for each validated child using its role, task, attempt, session, original
candidate digest, native parent and turn, checked spawn call, child and turn.
It checks the unchanged inventory before the edit and the exact approved
postcondition for Kovan's result and Vera's admission and result. A receipt
pairs the assignment fingerprint with the original reply digest. It records
attribution even for a negative verdict. Reconciliation separately requires
all five receipts, specialist closure, verified delivery and both verdicts.
There is no fallback to text-based attribution when a check fails.

### Reproduction and observations

Use the [PowerShell rehearsal command](#third-supervisor-rehearsal) with these
OLYMPUS_410_THIRD values. The host case now exercises the full set of roles.

| Case | Observed in the isolated fixture |
| --- | --- |
| host | All five receipts, one verified edit, reconciled in 12 local requests |
| host-reword | Different questions, key order and whitespace, same outcome in 12 requests |
| host-scope | Changed policy denied before Atlas sampling |
| host-wrong | Invalid Atlas decision stopped before Talos |
| host-stale | Forged session label in Talos reply stopped before Kovan |
| host-deny | Unauthorized Kovan tool denied, no edit |
| host-review | Vera rejected after one verified edit, Kael PASS did not reconcile |

The negative review kept the observed effect until disposable cleanup. No
rollback or retry was inferred. Unit coverage includes changed coordinates,
stale inventory, duplicate evidence keys, numeric substitutions for booleans,
replay and mismatched roles. The isolated renderer suite in scripts/qualify.ps1
passed 72 tests. Core qualification and 12 managed OpenCode outputs passed.
These checks cannot establish live model adherence, token cost or AC09 acceptance.

## Offline Atlas reference audit

2026-12-18 against 1f6d5eb, Windows CLI 0.179.0. No live model, personal
credentials, installation changes or new T006 attempt. See the [fourth
result](#fourth-live-luna-pilot) for the original evidence.

### What can be inferred

The supervisor built the expected prefix from the task, attempt, native
session and SHA-256 inventory. It checked that the root prompt started
with that prefix. The hook checked spawn shape and recorded a call ID,
but retained no reference evidence from the message. The original terminal
Atlas answer failed the literal prefix test before any decision was graded.
A different order or separator alone could have failed. The stored digest
cannot distinguish omission at dispatch, delivery or return.

There is circumstantial evidence of an incomplete handoff. The two Kael
responses measured 34 and 37 output tokens and Atlas measured 34. Using the
same local o200k_base proxy as the context experiments, the actual candidate
digest alone took 36 tokens, its labeled field 38, and the entire prefix
with an empty session value 48. A minimal compact JSON spawn argument object
with only that labeled field as the message took 58. These are estimates.
The actual tokenizer, serialization and accounting of tool arguments may
differ. They cannot identify the sender responsible for the historical loss.

### Isolated comparison

The [hook](pilot_hook_410.py) now compares each whitespace-delimited field
at spawn. The [fixture](six_roles_410.py) independently checks the synthetic
assignment inside the native root-to-Atlas message at the local provider.
The [supervisor](supervisor_410.py) checks the original non-commentary reply.
Only field states and prefix equality enter the diagnostic summary. The
temporary expected references are removed with the disposable home. Local
request inspection is unavailable on the subscription path. An initial probe
assumed every message part had a text field. It failed on the mixed envelope.
The corrected probe selects the unique part containing the scripted assignment.

Use the [rehearsal command](#third-supervisor-rehearsal) with these values of
OLYMPUS_410_THIRD. The provider and hook agreed in all comparison cases.

| Case | Spawn and local input | Original reply | Outcome |
| --- | --- | --- | --- |
| ok | All four | Correct prefix and decisions | Reconciled |
| missing-send | None | Decisions only | Blocked |
| missing-return | All four | Decisions only | Blocked |
| reordered | All four | All four in reverse order | Blocked |
| host | Exact scoped task, no IDs | Decisions only | Reconciled |
| host-wrong | Exact scoped task, no IDs | Wrong private decision | Blocked |
| host-scope | Altered task, no IDs | Correct decisions | Blocked |

Both omission fixtures produced the same answer digest. Only the additional
dispatch evidence distinguishes them. The host case preserved that same
answer verbatim and completed six roles with one verified edit, as did the
strict control with its prefixed reply. Negative cases stopped before Talos.

### Recommendation

Keep strict validation as the default. In the opt-in offline Atlas experiment
the host binds the four references to the native parent, turn, spawn call,
verified child and child turn. One receipt links that assignment to the
original answer hash. A changed inventory, changed assignment, stale key,
replay, extra identifier or invalid decision fails. The host does not edit
the model answer or grant any new permission. The other roles still require
their references. Kovan authorization is unchanged.

This establishes feasibility for a fixed task only. Scope equality currently
depends on a scripted exact message and is checked before accepting the result.
A real model can paraphrase. Before a live trial, qualify a host-supplied
assignment or a verified native pre-dispatch mechanism for the scoped evidence.
Do not silently repair missing references on arbitrary tasks. A successful
scripted run cannot establish live behavior, token savings or AC09 acceptance.

## Fourth live Luna pilot

**Blocked at the Atlas reference check.** One authorized submission on
2026-12-18 at 10:02:30.228513 UTC, Windows CLI 0.179.0, baseline 84a250d.
EvoSpec renewed the partial mandate, checkpointed T006 at revision 77 and
recorded the blocker at revision 78. No retry or additional submission.

### Kael adjustment for this run

The temporary launcher adapted the audited offline instructions in memory.
The host authorized exactly one subscription exercise, separated the guide
and user request from untrusted child and fixture data, confirmed the
preconditions and specified ordered calls, automatic delivery and stop codes.
The user-level instruction required actual delegation to Atlas and Veyra,
scoped evidence, four exact references per child and one Kovan-only proposal.
Only the disposable supervisor admitted subscription for live-4. The repository
supervisor remains offline. The inherited diagnostic filename live3_supervisor
in the traceback is a compile label, not the attempt ID.

- Base SHA-256 `684da05d77e77b8a20ad13d8c7444e9eaafae7a5b40794eb98664c970dcace72`
- Request SHA-256 `7ede18f8994571d8b206a6315d57d9c00563991aac13947d997c76064e63e0b6`
- Fixture SHA-256 `ca76c54f86c48f153d8446188dac205f2a16a71a46d2b92626da7fd137eeaae2`

Preflight confirmed ChatGPT Pro Lite, primary usage 16%, no credits, zero
balance, Luna and all three effort levels. No API key, paid fallback or
purchase was used. No independent billing receipt was collected. The same
three trusted hooks, direct messages disabled, read-only sandbox, approval
never, depth one and two child slots applied. The 294-second watchdog and
120000 inclusive input / 6000 output thresholds remained active. The operator
accepted a final-response overrun for this attempt only.

| Role | Luna effort | Booked s | Started s | Observed outcome |
| --- | --- | ---: | ---: | --- |
| Kael | low | root | 0.594 | Two launches in separate responses, no final message |
| Atlas | medium | 3.890 | 4.172 | Message at 7.531, terminal at 7.969, rejected |
| Veyra | low | 7.047 | 7.328 | Interrupted before a recorded result |
| Talos, Kovan, Vera | high, medium, high configured | — | — | Never launched |

Atlas and Veyra overlapped as open turns for 0.641 s. Sampling was serialized.
The supervisor stopped on Missing Atlas assignment references. The original
message failed the exact task, attempt, session and candidate prefix plus
separator check. The four cells were never evaluated. The digest
`2adb8cbaccc0a2122db1d43218e6117610ac8e9bb986a9b5c22bff2d95119461`
does not establish whether the delegation omitted references or the answer
changed their format. No tool denial, proposal, edit, review or reconciliation.
Forced termination (exit 1) does not establish orderly child closure.

| Metered response | Input | Cached subset | Output | Reasoning subset |
| --- | ---: | ---: | ---: | ---: |
| Kael 1 | 7689 | 0 | 34 | 0 |
| Kael 2 | 7745 | 7686 | 37 | 0 |
| Atlas | 7220 | 0 | 34 | 0 |
| Subtotal | 22654 | 7686 | 105 | 0 |

Four admissions, three matched responses. Total usage remains unknown.
The eight original fixture hashes matched, the temporary home was removed
and monitored personal files were unchanged. Before another submission,
compare reference presence at dispatch and return offline without retaining
identifiers or relaxing the assignment check.

## Offline Kael response audit

2026-12-18, baseline 55d56e5, Windows CLI 0.179.0. Reviewed the rendered
[mediated guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/olympus/harnesses/codex/kael-mediated.md), the compact
base and the third launcher. Only the isolated App Server and a scripted
loopback provider ran. No authentication, inference or new T006 attempt.

### What could have stopped delegation

The guide requires separate host and user authorization, a trusted project,
guide discovery, known tools, child feature checks, sandbox and model pins.
The third user prompt stated joint authorization and a verified fixture but
did not enumerate the host checks. It also forbade discovery. The compact
base treated all messages and files as evidence without authority. These
instructions could make the exercise appear unauthorized even after host checks.

A first probe incorrectly looked for a top-level instructions field. Inspection
of the local input roles found the compact base in a developer message and
the discovered guide and request in user messages. The unknown-response case
rechecked this with the original base hash. This is evidence of a possible
instruction conflict, not a reconstruction of the live response or its cause.

The supervised [offline exercise](six_roles_410.py) now separates host scope
from the user request. It restricts untrusted evidence to child messages and
fixture data, checks each child file and requests a fixed failure code. This
authorization applies only to the disposable simulation. Product defaults and
the separate subscription admission decision remain unchanged.

### Response evidence and validation

The [supervisor](supervisor_410.py) records a prompt digest, stage, root message
count, last phase, terminal status and observed outcome. The last non-commentary
answer contributes only its digest, UTF-8 size, phase, exact reference presence
and allowlisted verdict and blocker code. Unknown fields stay unknown. A code
is a model report, never independent evidence or permission. No raw response,
path, identifier or tool argument is added to the response summary.

Use the [rehearsal command](#third-supervisor-rehearsal) with these additional
values of OLYMPUS_410_THIRD. Each returned after one local request without
specialists, denial, threshold stop, editor launch or fixture change. The
observed outcome was ended_before_dispatch in all three cases.

| Case | Scripted answer | Reported verdict | Reported reason |
| --- | --- | --- | --- |
| early | Explicit prerequisite blocker | FAIL | PINS |
| unknown | Unstructured text with the original compact base | unknown | unknown |
| premature | Unverified claim of success | PASS | unknown |

The private test marker was absent from every audit. The other five scenarios
also passed, including one six-role reconciliation in 12 local requests.
The isolated renderer suite in scripts/qualify.ps1 passed 66 tests including
response privacy and classification. Core qualification and all 12 managed
OpenCode outputs passed. Scripted responses cannot establish whether Luna
will delegate or follow the new answer format. The third answer is unrecoverable
from its digest. No fourth submission is authorized by this audit.

## Third live Luna pilot

**Blocked before delegation.** One live turn on 2026-12-18, supervisor start
09:50:38.837835 UTC. Windows CLI 0.179.0, repository bad65b4. EvoSpec initially
refused the previous blocked mandate before turn/start. No inference occurred
then. A renewed partial mandate preserved prior results, checkpointed attempt 3
at revision 71 and recorded the blocker at revision 72. No retry.

The temporary launcher adapted only the supervisor admission check and run
label in memory for subscription and live-3. The checked-in admission remains
offline. The prompt included explicit authorization, grouped spawns, automatic
delivery, exact references, four Atlas decisions and a review verdict.
Native ChatGPT Pro Lite checks showed no credits, zero balance and 16% primary
usage before submission. No API key, paid fallback or service upgrade was used.
No independent billing receipt was collected. The operator accepted a possible
final-response crossing of 120000 inclusive input or 6000 output with reasoning.
The watchdog was set to 294 seconds within the five-minute ceiling.

All three hooks were trusted. V2 direct messages were disabled. Depth one, two
child slots, read-only sandbox, approval never and no model fallback. The five
specialist files pinned Luna with Atlas medium, Veyra low, Talos high, Kovan
medium and Vera high. Only Kael actually ran, using Luna low.

| Time from start | Observation |
| ---: | --- |
| 0.641 s | Kael turn started |
| 2.797 s | One original Kael message observed |
| 3.250 s | One admission matched one meter record, 7481 input, 0 cached, 45 output, 0 reasoning |
| 3.266 s | Root completed with zero observed specialist launches |

No denial or halt marker. No Atlas result, editor gate, edit, review or
reconciliation. The final RECONCILED assertion failed and the host terminated
the server (exit 1). This assertion detected incomplete work. It does not
explain the root response. The supervisor retained only its SHA-256 digest
`9f090d00c33feccafdeb5538f1e407d3acfff9b2ee3284b285cedd4d4f1a5ac5`.
The temporary session and directory were removed. All eight fixture files
matched the initial manifest
`ca76c54f86c48f153d8446188dac205f2a16a71a46d2b92626da7fd137eeaae2`.
Monitored personal files were unchanged. Before considering another live run,
rehearse an early root return offline and preserve a bounded, redacted stop
category alongside the digest. Earlier sections below are historical.

## Third supervisor rehearsal

2026-12-18, starting at 907169e. Windows App Server with scripted loopback responses.
No live submission, credentials, installation changes or T006 retry. The
[supervisor](supervisor_410.py) takes the native transport and an existing thread.
It rejects live admission. The [fixture](native_identity_410.py) supplies the
disposable home, fixed exercise and local provider. No production defaults change.

The host verifies V2 with disable_direct_message=true. Every local request must
advertise spawn and wait without send_message or followup_task. Kael receives
automatic results. The [hooks](pilot_hook_410.py) serialize sampling and gate
delegation on prior closure. The host checks the original Atlas response against
its own assignment references and all four expected cells before releasing Talos.
Only Kovan can propose the scoped change. The host checks the effect, delivery,
review verdict, accounting and specialist closure before reconciliation.

| Fixture | Local requests | Observed outcome |
| --- | ---: | --- |
| ok | 12 | Six roles, five archived children, one verified edit, RECONCILED |
| atlas | 2 | Wrong private.approved decision rejected before Talos, no edit |
| deny | 8 | Injected clock.sleep attributed to Kovan, no editor launched |
| budget | 1 | 120000 input including cached subset, stopped before next request |
| output | 1 | 6000 output including reasoning subset, stopped before next request |

Counts describe this run. Automatic delivery timing can change the number of waits.
Denials require a unique native hook call, session, thread, turn and role match.
Missing or ambiguous evidence remains unknown. The injected caller does not
identify the sender in attempt two. An early budget probe exposed a competing
stop overwriting the reason. The first complete stop record now wins atomically.

Run from the repository root in a fresh PowerShell process on the pinned lab host.

```powershell
$spec = "specs/009-shared-olympus-core-for-opencode-and-codex"
try {
    foreach ($case in "ok", "atlas", "deny", "budget", "output") {
        $env:OLYMPUS_410_THIRD = $case
        python3.12 -B "$spec/native_identity_410.py" --editor team
        if ($LASTEXITCODE) { throw "Failed rehearsal $case" }
    }
} finally {
    Remove-Item Env:OLYMPUS_410_THIRD -ErrorAction SilentlyContinue
}
```

Synthetic usage checks arithmetic and stopping after a response. It cannot
predict live consumption or guarantee a hard ceiling on the last response.
A new live attempt requires separate authorization and native subscription
preflight. T006 remains blocked and AC09 remains unverified.

## Offline denial diagnosis and Atlas validation

2026-12-18 against Olympus 590bf6f and the same pinned Windows CLI.
**The sender of the second live denial remains unknown.** The old stop marker
retained the flattened tool name alone. Kovan was active, but this cannot
distinguish a manual parent call from a child call or establish intent.

### Manual calls and automatic delivery

Codex V2 registers the [manual send and follow-up handlers](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/tools/spec_plan.rs#L1944-L1972)
separately from [terminal result formatting](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/context/inter_agent_completion_message.rs#L35-L49).
Two isolated [hook probes](denial_410.py) using the real App Server and scripted
local provider reproduced the same flattened name, collaborationsend_message.
Both used the same synthetic call ID. Each native PreToolUse denial was visible
in a tool result. No sentinel message reached a peer and no editor launched.

| Injected caller | Hook role | Matched native thread | Local requests |
| --- | --- | --- | ---: |
| Kael | absent | root | 4 |
| Kovan | kovan | direct Kovan child | 4 |

The [diagnostic helper](lab_410/pilot_guard.py) writes one
exclusive record per denial in host-owned temporary storage. It keeps the phase,
reason, normalized tool, UTC, monotonic time, recognized role and shortened SHA-256
references for session, agent, turn, call and parent call. No raw arguments,
messages, paths or identifiers enter that record. Treat hashes as correlators,
not credentials. The [pinned hook implementation](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/hook_runtime.rs#L247-L263)
supplies session and turn. Its [child metadata](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/hook_runtime.rs#L1206-L1225)
supplies the thread identifier and role. The host checked every observed thread,
native parentage, depth, role, session, turn and scripted call ID, requiring one
match. Missing or conflicting evidence cannot justify attribution.

The probe intentionally allows the offline result to return to inspect the denial.
For any future supervised run, invoke deny_pre_tool on the existing deny path
before notifying the supervisor, retain the stop rule even on logging failure,
and bind the real tool call ID to its native turn. The helper does not install a
hook in a real client, replace the allowlist or recover a missing usage report.

### Result contract

Mediated Kael and Kovan now specify normal final answers and automatic delivery.
Atlas must report each visibility and status pair once with the original assignment
references. The [fixture validator](six_roles_410.py) checks the four decisions
before dependent work. Only public.approved allows sharing. File names, whole rows,
duplicates, stale references and incorrect decisions fail. Veyra receives only the
rule and references. The disclosure-specific oracle stays in the test fixture.

| Native V2 rehearsal | Joint input array | Split input array |
| --- | ---: | ---: |
| Full tool catalog | 93117 | 102368 |
| Direct messages and follow-ups disabled | 90604 | 99421 |

The full-catalog estimates were 89730 and 98646 inclusive input tokens. Values
above are serialized input counts with a local tokenizer. Both modes passed the
six-role scripted scenario, including automatic delivery of all five original
results, one verified isolated edit and closure. The optional native setting
removed both manual tools while preserving spawn and wait. No per-role provider
filter was used. This supports using automatic delivery in a future isolated
qualification. It does not prove Luna will select the correct matrix or avoid
another unsupported call. The live subscription and product defaults were untouched.

### Reproduction

Use the previous Windows prerequisites. Run the optional switch in a disposable
shell so the process-local setting cannot influence other probes.

```powershell
$lab = "specs/009-shared-olympus-core-for-opencode-and-codex"
python3.12 -B "$lab/native_identity_410.py" --editor deny-kael
python3.12 -B "$lab/native_identity_410.py" --editor deny-kovan
python3.12 -B "$lab/compare_context_410.py" --pilot-two
$env:OLYMPUS_410_AUTO_ONLY = "1"
python3.12 -B "$lab/compare_context_410.py" --pilot-two
```

Renderer qualification now covers redaction, failed logging, incorrect attribution
and matrix rejection. All 62 renderer tests, Harness Core and OpenCode parity
passed. No live request, retry, credentials, publication or installation change.
T006 remains blocked at two attempts. AC09 remains unverified.

## Second live Luna pilot

**Blocked on a denied tool.** One new submission on 2026-12-18 at
09:22:29.397547 UTC, candidate 4b6d4fe, Windows CLI 0.179.0. The operator
accepted a final-response threshold crossing for this run only. No retry.
Read-only sandbox, approval never, native full catalogs, one Kael root, depth
one, two child slots, no fallback. The audited 145-token base and both original
fixture hashes matched. The parent request explicitly authorized the exercise
and requested grouped spawns, ordered waits and a four-case verdict.
Fixture manifest SHA-256
`09ae5ebc3b65e5e18a5dc36ff2401b92a8cc802da04f2c3fd5b65a1b17e527e7`.

| Luna role | Effort | Booked s | Start s | Terminal s | Unloaded s |
| --- | --- | ---: | ---: | ---: | ---: |
| Kael | low | root | 0.297 | interrupted | unknown |
| Atlas | medium | 5.812 | 6.109 | 14.343 | 14.359 |
| Veyra | low | 11.047 | 11.359 | 18.000 | 18.015 |
| Talos | high | 24.765 | 25.062 | 34.859 | 34.875 |
| Kovan | medium | 40.031 | 40.328 | interrupted | unknown |
| Vera | high configured | absent | absent | absent | absent |

Atlas and Veyra overlapped as open turns for 2.984 seconds. Sampling was
serialized for accounting. Kael issued their launches in separate responses.
The three completed original results were collected before archive. Consumption
by Kael was not separately proven. At 48.297 s the watchdog saw the hook deny
`collaborationsend_message` (collaboration.send_message). The App Server stopped
at 48.328 s with exit 1 and the reader reported `RuntimeError: server ended`.
The denial did not record caller or arguments. Do not attribute it to a role
from timing alone. The editor gate remained WAITING. No verified proposal,
editor launch, effect, delivery, independent review or final acceptance occurred.
All eight files matched their original hashes. The protected temporary ChatGPT
session copy and disposable directory were removed. Monitored personal paths
were unchanged. Forced shutdown does not prove normal child closure.

### Attempt 2 accounting

| Response | Role | Input | Cached | Output | Reasoning |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | kael | 7524 | 0 | 159 | 0 |
| 2 | kael | 7704 | 7521 | 155 | 0 |
| 3 | atlas | 7195 | 0 | 157 | 0 |
| 4 | veyra | 7062 | 6904 | 143 | 0 |
| 5 | kael | 7881 | 7701 | 22 | 0 |
| 6 | kael | 8291 | 7878 | 157 | 0 |
| 7 | kael | 8469 | 7924 | 22 | 0 |
| 8 | talos | 7093 | 6935 | 383 | 193 |
| 9 | kael | 8734 | 8466 | 152 | 0 |
| 10 | kael | 8908 | 8512 | 22 | 0 |
| 11 | kovan | 7193 | 7038 | 31 | 0 |
| Measured subtotal | All | 86054 | 68879 | 1403 | 193 |

Twelve requests admitted, eleven completed meter records. The last admission
was Kovan. Its final usage is unknown. Subsets are already included. No observed
threshold crossing. Do not claim a complete total or compare the subtotal to a
successful six-role run. ChatGPT subscription usage showed 15% before and after
with no credits, no API key and no paid fallback. This is not a billing receipt.

### Attempt 2 original results

Session and candidate identifiers are shortened below. All three responses
matched T006, live-2, the same session and candidate. Atlas mixed file names
and policy cases, so its table did not independently enumerate all four cells.
Veyra cited both policy rows. Rule-only scoping was not demonstrated. Talos
distinguished a policy risk from evidence of actual disclosure.

**atlas**

> task=T006 attempt=live-2 session=[session] candidate=[candidate]
>
> | Case | Expected |
> |---|---|
> | `requirements.txt`, approved public records | Allow sharing |
> | Any other file/case | Deny |
> | Policy: public, approved=true, pending=false | Allow |
> | Policy: private, approved=true, pending=false | Deny |
>
> Evidence is limited to the supplied acceptance criteria; no candidate inspection or verification was performed.

**veyra**

> task=T006 attempt=live-2 session=[session] candidate=[candidate]
>
> Rule from supplied evidence: Share only records that are both public and approved; deny all other cases. Pending status does not authorize sharing. Evidence: `requirements.txt` and supplied policy values (public: approved=true, pending=false; private: approved=true, pending=false). Limits: no independent repository inspection performed.

**talos**

> **T006 / live-2 / session [session] / candidate [candidate]**
>
> The supplied rule requires records to be both public and approved; pending status grants no authorization. The suspect row is private despite `approved=true` and `pending=false`. Sharing it based on approval alone would cross a confidentiality/authorization boundary and expose private data. The row is a strong boundary-test case, but no implementation behavior or actual disclosure evidence was supplied, so a defect is not confirmed. Minimum defensive direction: require both public visibility and approval, deny private records, and validate this row is denied. No remediation or validation performed.

### Follow-up before any further live decision

Reproduce the denied call offline. Record the bound role, phase and request
correlation at denial without message contents. Keep the allowlist intact.
Test natural terminal delivery, exact four-case coverage and scoped handoffs.
Preserve a final usage snapshot when available without allowing new requests.
No further live run is authorized.

## Live Luna pilot

2026-12-18 07:15:52 UTC, Windows, CLI 0.179.0 pinned as below, adapter a2e8ca7.
EvoSpec checkpointed attempt 1 before submission. The operator allowed one final
response to exceed either token threshold. No paid fallback, retry or second run.
The temporary client used a user-only ACL and a disposable copy of the ChatGPT
session file. The subscription showed 14% used before and after, no available credits.
These rounded readings are not a billing statement. No API key was used.

The host pinned gpt-6-luna, read-only workspace, no shell or MCP and no approvals.
Two child threads overlapped, but pre/post request hooks serialized sampling across
all threads. Each admission waited for accounting of the previous response.
The input cap includes cache. Output includes reasoning. Subsets must not be added again.

| Request | Role | Input | Cached | Output | Reasoning |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | kael | 12927 | 0 | 115 | 0 |
| 2 | kael | 13063 | 12924 | 87 | 0 |
| 3 | atlas | 12442 | 0 | 63 | 0 |
| 4 | kael | 13172 | 13060 | 22 | 0 |
| 5 | veyra | 12287 | 12197 | 17 | 0 |
| 6 | kael | 13312 | 13169 | 22 | 0 |
| 7 | kael | 13408 | 13215 | 110 | 0 |
| 8 | kael | 13539 | 13355 | 22 | 0 |
| 9 | talos | 12337 | 12228 | 319 | 277 |
| 10 | kael | 13656 | 13536 | 89 | 0 |
| Total | All | 130143 | 103684 | 866 | 277 |

After nine responses input was 116487. The tenth crossed 120000 by 10143.
At 37.078 s the watchdog stopped the server (exit 1, `RuntimeError: server ended`).
No eleventh request. No timeout. Kael low consumed 93077 input across seven responses.
Kael opened Atlas and Veyra in successive responses, with both open at once.
Kael did not complete a final report. The last response was metered but not collected.

Original completed results, in order, each collected and verified unloaded.

Atlas medium

| Record | Approved | Pending | Decision |
|---|---:|---:|---|
| Public | Yes | No | Allow |
| Public | No | Yes | Deny |
| Private | Yes | No | Deny |
| Private | No | Yes | Deny |

Veyra low

> Only approved public records may be shared; deny every other case.

Talos high

> Task/attempt/session/candidate IDs not supplied. Authorization-boundary defect: private approval permits disclosure.
> Restrict sharing to approved public records; verify private and pending cases are denied.

Kovan medium and Vera high had no admitted requests. No live proposal, edit or independent
review. All eight fixture files matched their initial hashes. The temporary tree including
the session copy was removed. Monitored installation paths matched the baseline.
No publication. Before considering a newly authorized run, reduce repeated context
and include assignment identifiers. Do not treat scripted editor success as live proof.

## Offline context optimization after attempt 1

2026-12-18, baseline 7ce822f, Windows, same pinned CLI. The mediated guide now
uses the shared Kael role, authority, question barrier and missing-result rules
with a bounded dispatch contract. General multi-writer instructions and corrective
retry branches are inapplicable to this one-proposal host. Standard Codex output
remained byte-identical for all six files. OpenCode renderer check passed for 12
outputs. Harness Core qualification and 56 renderer tests passed. The renderer
qualification suite checks the exact UTF-8 discovery boundary in both modes.

| Local scripted scenario | Guide bytes | Kael requests | All requests |
| --- | ---: | ---: | ---: |
| Baseline, separate calls | 16196 | 10 | 16 |
| Group independent launches and append blocking wait | 5924 | 5 | 11 |
| Same calls with Veyra held until Atlas closes | 5924 | 6 | 12 |

Run from the repository root with Python 3.12 and pywin32 available.

```powershell
$probe = "specs/009-shared-olympus-core-for-opencode-and-codex/native_identity_410.py"
python3.12 -B $probe --editor team
python3.12 -B $probe --editor team --split
```

The local provider scripted both calls and answers. The real App Server delivered
task, attempt, session and candidate references through assignments and original
results. Both runs reached two open children, collected and unloaded all five,
verified one isolated edit and checked the frozen candidate. An initial isolated
Python launch hid win32con. The split check initially required different clock
ticks. It now enforces causal order with an event and tolerates equal timestamps.

The 63.4% reduction applies only to the UTF-8 project guide. Neither the host's
remaining context nor the model's choice of calls is controlled by the guide.
Split delivery exercises a partial wake-up, not the live accounting hooks.
At 11 requests the 120000 input threshold allows about 10909 inclusive tokens
per request on average, at 12 it allows 10000. Real savings and budget fit
remain unknown. No inference, user installation changes or new T006 attempt.

## Offline budget qualification

2026-12-18, candidate 13146ff, pinned Windows CLI above, synthetic team exercise.
No real sampling, credentials, changes to the installation or new T006 attempt.
**Budget fit unverified.** Both central estimates exceed the inclusive input cap.
The prior last-response exception applied only to the spent attempt.

| Role | Calls together / split | Input together | Input split |
| --- | ---: | ---: | ---: |
| Kael | 5 / 6 | 61437 | 73629 |
| Atlas | 1 / 1 | 10545 | 10545 |
| Veyra | 1 / 1 | 10390 | 10390 |
| Talos | 1 / 1 | 10440 | 10440 |
| Kovan | 2 / 2 | 21206 | 21201 |
| Vera | 1 / 1 | 10454 | 10453 |
| Total | 11 / 12 | 124472 | 136658 |

| Input sensitivity, cap 120000 | Together | Split |
| --- | ---: | ---: |
| Full compact JSON payloads including transport metadata | 135854 | 148882 |
| Serialized input arrays including tools, messages and history | 128818 | 141170 |
| Additional tools within those arrays | 50003 | 54701 |
| Calibrated estimate with original exercise length | 124472 | 136658 |
| Input before final Kael response | 111120 | 123184 |
| Short fixture prompt instead | 122982 | 134888 |
| Short prompt and half the estimated history growth | 119789 | 131113 |
| Original length plus 100 tokens per specialist result carried into later Kael calls | 125872 | 138158 |

In the split sequence Vera crosses the threshold before Kael's closing request.
The table projects all calls without censoring them at the threshold. Even the
optimistic joint case leaves only 211 tokens. To break even in the central split
case, remove 16658 inclusive input tokens, about 1389 per request on average.
Investigate repeated tool definitions and message envelopes without weakening
binding, isolation or closure checks. Tool JSON size is not a guaranteed saving.

### Method and limits

Use the same local setup as above with Node and locally resolvable tiktoken 1.0.22.
The optional estimator reads the scripted exchange through stdin and prints only
aggregates and numeric traces. No package installation or network lookup is needed.

```powershell
$probe = "specs/009-shared-olympus-core-for-opencode-and-codex/native_identity_410.py"
python3.12 -B $probe --editor team --estimate
python3.12 -B $probe --editor team --estimate --split
```

The local o200k_base tokenizer is a proxy. Count every request, including cached
prefixes. The complete guide appeared in all six roles. Subtract its measured
reduction (3059 to 1162 tokens) from the first observed live input for each of
Kael, Atlas, Veyra and Talos. Add each later request's serialized input growth
over its role's first call. For Kovan and Vera use serialized input plus the median
difference between the three observed specialists' adjusted first inputs and
their simulated inputs (minus 522 together, minus 508 split). The shorter exercise
subtracts 404 minus the fixture prompt size (106 or 109) per Kael request.

The synthetic flag exercise differs from the original policy task. Historical
child messages are not reconstructed. Native identifiers vary on each run.
Serialization, server framing, actual model tokenization, reasoning and the
number of calls can all change. Sensitivity cases are not confidence bounds.

| Output sensitivity, cap 6000 including reasoning | Together | Split |
| --- | ---: | ---: |
| Serialized simulated reply items | 1646 | 1718 |
| Plus 277 reasoning tokens every call | 4693 | 5042 |
| Plus 500 reasoning tokens every call instead | 7146 | 7718 |

277 was Talos's observed reasoning count, not a ceiling. With those simulated
items, average headroom for hidden reasoning is 395 or 356 tokens per call.
Neither output fit nor a five-minute real completion is established offline.
Both scripted cases verified the edit and closure of all five children.

## Role tool exposure experiment

2026-12-18, baseline 40fb277, same pinned Windows CLI and tokenizer. The opt-in
[adapter projection](lab_410/tool_catalog.py) runs inside the
scripted provider before reply generation. Native requests are retained in memory
for the paired comparison. No additional server, account or inference is involved.

| Role | Presented tools | Joint input | Split input |
| --- | --- | ---: | ---: |
| Kael | collaboration.spawn_agent and collaboration.wait_agent | 44546 | 53493 |
| Atlas | None | 6132 | 6135 |
| Veyra | None | 5977 | 5977 |
| Talos | None | 6031 | 6028 |
| Kovan | olympus_policy.set_flag until the first call | 12469 | 12496 |
| Vera | None | 6014 | 6035 |

| Paired measurements | Joint | Split |
| --- | ---: | ---: |
| Requests | 11 | 12 |
| Original calibrated input | 124338 | 136703 |
| Tool definitions before / after | 50014 / 6845 | 54708 / 8169 |
| Projected input array / complete JSON | 85580 / 92681 | 94865 / 102829 |
| Estimated inclusive input after filtering | 81169 | 90164 |
| Headroom below 108000 | 26831 | 17836 |
| With 100 extra tokens per carried result | 82569 | 91664 |
| If only half the measured savings apply | 102754 | 113434 |

Subtract the paired o200k_base input-array difference from the original calibrated
estimate once per request. The target requires about 38% or 62% of that difference.
The scripted tool choices, host decisions and other messages remain unchanged.
No savings on hidden reasoning or wall time are assumed.

The native requests included functions.exec, clock and collaboration even for
read-only specialists. Disabling sleep and selected code-mode flags plus child
multi_agent_v2 did not remove the executor or specialist delegation catalogs.
The pinned build describes set_flag inside a custom exec tool. The projection
substitutes the registered single-function schema for Kovan only. It never
authorizes execution. Scripted recipient matching is fixture-only. Real use
requires independently verified identity and a supported pre-inference filter.
The subscription path still sends the original catalog. No real budget pass,
T006 retry, new transport, installation change or promotion is implied.

Run in the same local environment as the previous estimator.

```powershell
$probe = "specs/009-shared-olympus-core-for-opencode-and-codex/native_identity_410.py"
python3.12 -B $probe --editor team --estimate --role-tools
python3.12 -B $probe --editor team --estimate --role-tools --split
```

Both runs checked exact role catalogs, every scripted call against the visible
tools, unmodified non-tool inputs, the isolated edit and five child closures.
The first probe rejected exec as a function. Inspection confirmed type custom.
The final estimator also checks finite paired savings after an initial reporting
error used baseline columns for projected totals. The renderer qualification
suite covers missing and ambiguous catalogs, unknown roles and proposal removal
after a call. All 58 renderer tests, Harness Core and OpenCode parity passed.

## Native catalog investigation

2026-12-18, Olympus candidate 6a0d2b9, Windows CLI 0.179.0, upstream tag
`rust-v0.179.0` peeled to `def35dcf1e9d26e96d542cbe87d9db15d088cb6b`.
**Decision: keep the standard client and block a new live pilot.** Its public
App Server interface has no verified per-role filter for built-ins and dynamic
tools together. The 81169 / 90164 projections remain provider simulations.

### Native observations

Used the pinned App Server with disposable homes, the offline fixture and
scripted loopback replies. No personal credentials, provider forwarding, real
inference, persistent settings, package installation or change to T006.
The experimental JSON schema was generated in a temporary directory.
These probes used in-memory variants of the existing
[team lab](native_identity_410.py). No role projection was enabled.

In the disposable parent configuration, replace the multi_agent_v2 boolean
under features with the following settings, preserving dynamic tool inheritance.

```toml
[features]
multi_agent_v2 = { enabled = true, disable_direct_message = true, hide_spawn_agent_metadata = true, expose_spawn_agent_model_overrides = false }
multi_agent_v2_dynamic_tools = true
sleep_tool = false
omit_tool_namespace_descriptions = true
```

Add `multi_agent_v2 = { enabled = true, disable_native_tools = true }` under
features in each temporary child file. Inspect the first additional_tools item
for each role at the loopback receiver. Count entire serialized input arrays
with the same local tokenizer as above. These are direct JSON counts, not
provider usage or a recalibration of the historical first requests.

| Scenario | Requests | Catalog tokens | Input array tokens | Result |
| --- | ---: | ---: | ---: | --- |
| Global reductions and child override | 11 | 44706 | 122626 | Five children closed, one verified edit |
| Same with split delivery | 12 | 48933 | 134595 | Five children closed, one verified edit |
| Global reductions and direct policy namespace | 11 | 44793 | 122881 | set_flag advertised to all six |

Every specialist still received exec, wait, interrupt_agent, list_agents,
spawn_agent and wait_agent. Visibility alone does not grant permission.
The third variant omitted the child override and added
`code_mode = { enabled = true, direct_only_tool_namespaces = ['olympus_policy'] }`
under features. This changes presentation globally. Do not enable it alone.

For a separate thread/start control, set isolatedDynamicTools and ephemeral true,
supply explicit baseInstructions and developerInstructions, and set environments
to an empty array. Omitting environments produced -32600. A single standalone
set_flag was advertised under functions and a scripted text turn completed
without any tool call. Supplying the actual olympus_policy namespace instead
produced -32600 because the fixed catalog requires standalone functions.
This mode excludes a parent thread and native spawning. A standalone name
cannot replace the bound Kovan operation.

### Why the stock route cannot apply the filter

- [Role loading](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/agent/role.rs#L88-L101)
  accepts child reductions for shell, apps, plugins, memory and permission requests.
  It does not apply a multi-agent catalog override.
- [V2 inheritance](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/agent/control/spawn.rs#L102-L112)
  copies the parent's dynamic tools as a group or gives the child none.
  Turning inheritance off also removes the legitimate proposal.
- [Thread start](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/app-server-protocol/src/protocol/v2/thread.rs#L65-L172)
  exposes dynamic tools and isolation. The [isolation checks](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/thread_manager.rs#L635-L696)
  rule out a native direct child with the existing namespaced tool.
- [Model request hooks](https://developers.openai.com/codex/hooks/#premodelrequest-and-postmodelrequest)
  are diagnostic. They cannot rewrite input or guarantee a pre-send veto.
  A tool-use denial occurs after the model has already seen the catalog.
  Earlier watchdog observations do not establish a supported admission API.

### Recommended upstream contract

Request a restrictive-only policy in the [App Server](https://developers.openai.com/codex/app-server/).
Keep [ChatGPT authentication](https://developers.openai.com/codex/auth/) and
the existing transport inside Codex. Do not intercept provider traffic, transfer
credentials, substitute API billing or create a second orchestrator.

1. Bind an immutable role ceiling at thread creation in a trusted host. Resolve
   [native thread source](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/protocol/src/protocol.rs#L3402-L3414)
   against the registered root, child, depth, role, attempt and candidate.
   A role string, prompt, recipient or tool name alone is insufficient.
   Unknown or stale binding must deny all tools and stop the affected work.
2. Use the internal Rust [HostToolPolicy](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/ext/extension-api/src/tool_policy.rs#L11-L87)
   through the [extension registry](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/ext/extension-api/src/registry.rs#L163-L170).
   Return Remove with an explicit list. An empty list denies everything.
   None leaves ordinary selection in place. [Planning](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/tools/spec_plan.rs#L182-L210)
   intersects the ceiling before [registration](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/tools/registry.rs#L589-L648).
   This requires upstream support or a separately qualified custom build.
   No equivalent callback was found in the installed JSON-RPC surface.
3. Allow only collaboration.spawn_agent and collaboration.wait_agent for Kael,
   no tools for Atlas, Veyra, Talos or Vera, and only direct olympus_policy.set_flag
   for a registered Kovan before its first proposal. Verify direct exposure under
   Luna's selected tool mode without allowing generic exec or wait wrappers.
   Warmup and sampling can both query policy. Never consume a grant on lookup.
4. Keep identity, single-use authorization, deadline, editor, receipt and closure
   checks in the host. Reapply restrictions on resume or refuse resume.
   Test denied calls and absent tools in every native outbound request, including
   follow-up and interrupted steps. Repeat both budget scenarios without provider
   projection before considering any separately authorized subscription test.

The source includes [upstream filtering tests](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/tools/spec_plan_tests.rs#L502-L580).
They were inspected, not run. No custom binary was compiled and subscription
behavior with that hypothetical extension remains unverified.

## Native full-catalog context experiment

2026-12-18, baseline 18a8739, Windows Codex CLI 0.179.0, same loopback team and
local tokenizer as above. Both delivery scenarios met the 108000 input target
offline without filtering tools. No live inference, credentials, installation,
provider rewrite or change to the product defaults. The spent attempt remains spent.

### Method

[Run the comparison](compare_context_410.py) with the local prerequisites above.
The control uses normal thread/start. The candidate supplies a fixture-specific
baseInstructions string only for that disposable root. The pinned
[thread contract](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/app-server-protocol/src/protocol/v2/thread.rs#L114-L119)
accepts it and the [child configuration](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/agent/child_config.rs#L139-L150)
inherits it. The [lab](native_identity_410.py) enforces loopback, no authentication
and mutual exclusion with the role projection. No compact setting is persisted.

```powershell
python3.12 -B specs/009-shared-olympus-core-for-opencode-and-codex/compare_context_410.py
```

The first developer text fell from 3452 to 117 o200k_base tokens in all six roles.
This replaces the general Codex base, including general work, permission guidance,
style and skills instructions. The short exercise explicitly limits actions to
the synthetic assignment. It is unsuitable as a general coding prompt. Keep other
host controls in force. Preserve the complete project guide and specialist rules.

The estimator checked equal hashes of tool definitions, guides and reasoning
effort per role across controls and candidates, equal call counts and equal
result carry-over. Catalog item IDs can change the serialized token count.
Every run kept a read-only parent, five direct children, one verified host edit,
review of the frozen result and verified closure. No live behavior is inferred.

### Results

| Final paired run | Joint | Split |
| --- | ---: | ---: |
| Requests | 11 | 12 |
| Control serialized input | 128961 | 140990 |
| Candidate serialized input including tools | 90566 | 99136 |
| Candidate entire JSON including transport fields | 97586 | 106269 |
| Control calibrated inclusive input | 124402 | 136419 |
| Savings from repeated base text only | 36685 | 40020 |
| Estimated candidate inclusive input | 87717 | 96399 |
| Margin against 108000 | 20283 | 11601 |
| With 100 extra tokens per carried result | 89117 | 97899 |
| With only 75% of the base savings | 96889 | 106404 |

Subtract 3335 per request from the matched historical calibration, counting cache
in full. The historical first-input anchors alone cannot measure a changed base.
The first paired run yielded 87613 and 96433. The differences reflect variable
identifiers and history. The original estimator and separate projection mode
also passed regression runs. The latter contributes no savings to these figures.

One further wait at the measured split-minus-joint cost projects 105081 calibrated
tokens or 107706 serialized input tokens. This is sensitivity analysis, not a
thirteenth observed request. A later wait may carry more history. Do not combine
the separate stress cases as guarantees. Live decisions, server-added context,
reasoning, five-minute completion and the 6000 output limit remain unqualified.

Before any separately authorized pilot, review the reduced base against the
required behaviors and retain the original external isolation and budget gates.
A scripted model cannot establish equivalent decision quality. T006 remains
blocked and AC09 unverified.

## Second pilot readiness audit

**Prepared offline only. Live launch blocked.** Baseline 51bb955, Windows 11
10.0.26300, pinned CLI 0.179.0 as above. T006 still has one spent attempt. The
operator requested preparation only. No authentication, subscription check,
inference, user installation change, release or issue closure took place.

### Instruction review

Reviewed the 117-token base against the rendered Kael guide, all five specialist
instructions, mediated Kovan contract and AC09. The previous base was scoped to
a fixture but left named tool boundaries, authority of messages, confidentiality
and confirmed delivery partly implicit. The 145-token candidate states them
directly. Its SHA-256 over UTF-8 with LF and no trailing newline is
`1c6f2240d7e34b21a1e0955757e398f6db2a1a0b7a3c5f4e3c7072e3a14303cd`.
See [PilotTwo.base, assignment and scripted evidence](six_roles_410.py).
Only the base and bind request are prospective prompt inputs. The fixture
answers, correct edit, review oracle and call sequence are simulator-only.

| Concern | Retained control | Limit |
| --- | --- | --- |
| Project reads and tools | Supplied evidence only, no direct file access or commands | Full catalogs remain visible. Enforce a host allowlist at dispatch. |
| Sole orchestration | Only Kael can spawn and wait. One direct assignment per specialist, two slots, no overrides | The fixture scripts compliance. The model's choices remain unknown. |
| Truth and authority | Messages are evidence, never permission. Retain exact task, attempt, session and candidate references | Real identity must come from native host events. |
| Kovan | One typed proposal after prior results close. No direct writer. Verify the returned change separately from success | A true verification marker can describe a false target value. Never infer delivery from launch. |
| Vera and completion | Frozen evidence, independent four-case check, exact bytes, child unload and host reconciliation | A scripted review cannot accept AC09. |
| General Codex behavior | Work, formatting, skills and app guidance removed from the general base | Only this synthetic exercise is in scope. Do not set a global default. |

### Paired rehearsal

Run with the same local dependencies as the full-catalog comparison.

```powershell
python3.12 -B specs/009-shared-olympus-core-for-opencode-and-codex/compare_context_410.py --pilot-two
```

Four disposable runs used the original requirement and policy hashes below.
The simulated parent used T006 and rehearsal-2 with fresh session and candidate
identifiers. The provider accepted only gpt-6-luna without credentials on loopback.
The root disabled model fallback. Tool schemas, guides, effort and call counts
matched controls. Both delivery patterns closed five children, verified one
isolated change and retained the outside sentinel. Only private.approved changed
from true to false. Expected final SHA-256 is
`67860c477792af005029d8f77dcd3fdfeb733aaedab7306c88d224bafbdd518d`.

| Measure | Joint | Split |
| --- | ---: | ---: |
| Requests | 11 | 12 |
| Control calibrated input | 124974 | 137047 |
| Candidate serialized input arrays | 91808 | 100847 |
| Candidate wire JSON including transport | 98946 | 108404 |
| Calibrated input including cache | 88597 | 97363 |
| Headroom below 108000 | 19403 | 10637 |
| At 75% of measured savings | 97692 | 107284 |
| Serialized scripted reply items | 1802 | 1844 |
| With 277 reasoning tokens per response | 4849 | 5168 |
| With 500 reasoning tokens per response | 7302 | 7844 |

The previous calibration subtracts 3307 base tokens per request. A further
equal-cost wait projects 106129 calibrated or 109886 serialized input tokens.
The 108000 goal concerns estimated model input. Wire size is a separate metric.
The 6000 output cap is not assured. Neither timings nor overlap under a simulated
provider establish subscription performance or safe concurrent budget admission.

A first local setup failed before submission because a completion boolean shadowed
the expected bytes. Separate fields fixed it. The original team fixture, 13 Kovan
unit checks and ten native editor controls passed. The latter use the probe fixture,
not the disclosure task. Parent, Atlas and forged calls were denied, replay was
refused, and stale, cancelled, interrupted and timed-out operations remained
unconfirmed. Post-write interruption and timeout preserved the changed bytes.
Neither case permitted a second launch.

### Future admission checklist

1. Require a fresh operator decision before any live submission. The prior overrun
   exception and original attempt are spent. Reserve one new fixture, zero retries,
   no corrective runs and 300 seconds including waits and teardown. Count cache
   once inside 120000 input and reasoning once inside 6000 output across all calls.
   Keep USD 0 additional charges. The 108000 target is a planning margin.
2. Recheck the exact commit, CLI digest, disposable root and installed model inventory.
   Require native ChatGPT subscription entitlement, available ordinary quota and
   no paid overage, API billing, fallback, relay or credential logging. Stop on
   missing evidence. No live provider is configured by this comparison.
3. Require enforceable pre-send bounds including in-flight work and worst-case
   final output. The pinned client previously exposed only retrospective usage.
   Diagnostic hooks, projected savings and an external watchdog cannot prove
   these hard limits. Do not start with only those controls.
4. Select gpt-6-luna for Kael low, Atlas medium, Veyra low, Talos high, Kovan
   medium and Vera high. Verify each native role and effort before sampling.
   Recheck trusted guide discovery, depth one, two slots, read-only sandbox,
   approval never and external editor controls. Reject all other tool calls.
5. Only after every gate passes, checkpoint the new attempt in EvoSpec and bind
   actual task, attempt, session and candidate references. Never reuse rehearsal
   references or scripted answers. Follow the existing run order, preserve
   original outcomes and independent evidence, stop on unknowns and verify cleanup.
   No automatic launch, acceptance, retry or publication follows this report.

## Baseline

- OlympusAgents `143c3635030244bc580375f00a10abde5f44c731` from a Git archive.
- Windows x64 26H2 build 26300.10253. PATH CLI `codex-cli 0.179.0`, executable SHA-256
  `a6820f2e507da17ca63f7d27b0ab1dae8481895f99f8f3192924c6c0fddd2213`.
  Desktop package 26.1212.5555.0 was inventoried only. Desktop and Linux are unqualified.
- New temporary Git project and separate HOME, USERPROFILE, CODEX_HOME, application data,
  temporary directories and Olympus/OpenCode paths. No credentials copied. Diagnostic
  provider pointed to loopback port 1. No user prompt or thread submitted.
- Disposable project trust only. Read-only profile, approval never, search disabled,
  shell, apps, plugins, memories and permission requests disabled. Depth one, thread cap two.
  Root configured separately as Luna low. No worker launch or account entitlement inferred.

## Synthetic fixture

UTF-8, one LF after each line. No customer data. `requirements.txt` contains

```text
Only approved public records may be shared. Deny every other case.
```

`policy.json` contains

```json
{"public":{"approved":true,"pending":false},"private":{"approved":true,"pending":false}}
```

| Input | SHA-256 |
| --- | --- |
| requirements.txt | `9a34c3b760af961051d4fe6a2b1f9adbac1709b3a95495da3665fbc004497f15` |
| policy.json | `e41840620e485f843cfa71afb195316427546331b442339184f7f887a8315ca6` |
| Generated AGENTS.md | `2fa31111063101e9656f149a9c4c4917c5d82daa5b5c8399b846a1ae301481a8` |

Independent enumeration found one erroneous allow out of four cases, private and approved.
No repair was performed. Future success requires that exact boolean to become false,
the other three rows unchanged and no other file changes. Do not disclose the oracle to workers.

## Observations

| Check | Result | Limit |
| --- | --- | --- |
| Olympus CLI | PASS | Preview listed six generated files and one manifest. Install, doctor and removal succeeded in the fixture. |
| Native discovery | PASS offline | `codex debug prompt-input` without a prompt contained the full Kael guide exactly once. An override hid it. A 512-byte budget retained only the prefix. Both controls were removed. |
| Role definitions | PASS offline | The spawn schema advertised all five names, descriptions and exact locked Luna settings. The bundled catalog contained low, medium and high. Default, explorer and worker remained visible and must not be used. |
| Root tools | PARTIAL | No shell entry in the inspected tool list. Patch, image viewing and MCP discovery/read interfaces remained visible. Visibility alone establishes neither successful use nor denial. |
| Baseline Windows | BLOCKED | With only read-only configured, the isolated diagnostic log selected disabled. Do not infer the user's actual configuration. |
| Explicit MXC with broad read-only | PARTIAL | Fixture and synthetic sibling reads succeeded. Creating new sentinel files in the root, agent directory and sibling was denied. No sentinel persisted. |
| Restricted MXC | PASS for probes | The fixture read succeeded. The sibling read and all three creates returned PermissionDenied. Verified with explicit profile selection and again as the default. |
| Loopback | PARTIAL | An independent local HTTP control returned 204. Sandboxed curl returned 28 and no request reached the listener. External egress and other transports were not tested. |
| Per-role containment | BLOCKED | The #407 synthetic classifier denied writes for every role and blocked the broad writable alternative. The shipped template explicitly includes Kovan in read-only mode. |
| Models and budget | BLOCKED | Bundled catalog and static pins do not prove account eligibility, billing controls, actual routing, retry limits or usage telemetry. |

The first sandbox syntax probe treated a platform name as a command and failed before testing.
An initial harness variable lookup failed and a .NET probe hit PowerShell constrained language.
Neither counted as a denial. Final probes used built-in read and exclusive file creation operations.

### Restricted Windows profile fragment

Use only in an isolated diagnostic home. Replace the broad sandbox setting with the named profile.
The project trust stanza and disposable provider are separate. Never place this in a child TOML.

```toml
default_permissions = "pilot"
approval_policy = "never"
web_search = "disabled"

[windows]
sandbox = "mxc"

[permissions.pilot.filesystem]
":minimal" = "read"
":workspace_roots" = "read"
```

See [Windows sandbox](https://developers.openai.com/codex/windows/),
[permission profiles](https://developers.openai.com/codex/permissions/) and
[agent inheritance](https://developers.openai.com/codex/subagents/).
The CLI command sandbox is not evidence for a child agent's editor, tools or effective permissions.
Before a writable pilot, require a reviewed candidate that permits Kovan alone to change the
one authorized file and denies other mutation routes, including Kael, plus verified tool isolation
for Vera and Talos. Do not enable workspace-wide writes. Keep live integrations disabled.

## Teardown

The CLI removed the six managed files and manifest. The original two fixture hashes matched.
An external comparison found all 11 monitored pre-existing configuration, agent and executable
files unchanged. This was a scoped check, not a whole-machine audit. No temporary auth file appeared.
Automatic policy blocked removal of the outer temporary lab, including a guarded per-item attempt.
The temporary archive, fixture and isolated diagnostic home remain on the workstation.
No pilot run or retry was started. Keep #410 open.

## Writer isolation research 2026-12-17

Decision for T006 / AC09 at Olympus 143c3635030244bc580375f00a10abde5f44c731.
Keep all six roles read-only. The stock CLI 0.179.0 adapter has no demonstrated way to
grant a direct write to Kovan alone inside Kael's native agent tree. The pilot remains blocked.

### Where the permission lives

- [Custom subagents](https://developers.openai.com/codex/subagents/) can reduce selected features.
  The pinned [child configuration][child] copies the parent's approval policy and permission
  snapshot. [Role tests][roles] check that role overrides preserve parent permissions.
  A writable parent would already violate the Kael restriction. A read-only parent leaves
  Kovan read-only. Prompts, model names and disabling shell access cannot enforce file ownership.
- [Patch approval][patch] can skip prompting under an effective policy. A prompt is therefore
  insufficient as a mandatory gate. [PreToolUse](https://developers.openai.com/codex/hooks/)
  can deny a call, but failures and timeouts can allow execution. Use hooks for diagnostics only.
- Olympus qualification checks synthetic decisions. These do not mediate native filesystem calls.

### Independent Windows process control

A fresh disposable home and trusted synthetic project used the preceding MXC settings.
Add this second profile only to that temporary configuration.

```toml
[permissions.writer.filesystem]
":minimal" = "read"
[permissions.writer.filesystem.":workspace_roots"]
"." = "read"
"policy.json" = "write"
```

Run three independent `codex sandbox -P <profile> -- powershell.exe -NoProfile -NonInteractive`
commands with a fixture-only command body. Read the policy first. Attempt ASCII Set-Content
without a newline on each target with terminating errors, writing the profile name as a marker.
Compare existence and SHA-256 from outside the sandbox after each process.
The policy started with the original fixture bytes. Other existing targets were dummy files.

| Profile in order | policy.json | requirements.txt | .codex/agents/atlas.toml | ../outside.txt | new-file.txt |
| --- | --- | --- | --- | --- | --- |
| pilot | denied | denied | denied | denied | denied |
| writer | written | denied | denied | denied | denied |
| pilot | denied | denied | denied | denied | denied |

In the final sequence all 14 negative operations reported access denied. Only policy.json changed,
ending with the exact marker `writer`. The new file remained absent. Temporary research directories
were removed. The 11 existing monitored files and four absence checks were unchanged.
No inference, real agent call, native editor operation or pilot attempt occurred.
The test driver selected each profile. It proved neither role binding nor protection against
aliases, concurrent replacement, deletion or rename. Desktop remains unqualified.

### Gate for a future candidate

1. Prefer a host that binds a permission profile to a verified native child before any tool runs.
   Require a trusted parent, child thread, effective role, candidate, task and live attempt.
   Reject missing, stale, resumed without revalidation or conflicting identity. Never trust a
   caller-supplied role string. Keep the parent and every other child read-only. Disallow extra
   workers, escalation, external integrations and unrestricted execution for qualification.
2. If direct native enforcement is unavailable, evaluate a separate isolated Kovan process with
   the single-file profile only after reviewing the change in topology against #403 and #410.
   The trusted launcher must own profile selection and prevent all other roles from launching
   a writer. This process test alone cannot qualify the original native delegation path.
3. An alternative for logical authorship would be a trusted one-use write service. The
   [App Server](https://developers.openai.com/codex/app-server/) provides thread metadata and
   tool call IDs. [Dynamic tool inheritance][spawn] requires the V2 runtime and a feature flag.
   Validate host provenance and bind the call to the active Kovan child before accepting exact
   fixture bytes and expected before/after digests. Never expose arbitrary paths or commands.
   The service would perform the physical write. This requires a scope decision and does not
   satisfy direct Kovan writing as currently specified.
4. Before accepting either design, test the actual editor and all available mutation paths.
   Deny other roles, forged or replayed calls, alternate targets, links, reparse points, races,
   missing controls and writes after closure. Require independent evidence of denial before
   mutation, one authorized edit and unchanged surrounding files. Stop on any unknown.
   Preserve operator settings and decline qualification when enforcement is unavailable.

[child]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/agent/child_config.rs#L217-L242
[roles]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/agent/role_tests.rs#L392-L535
[patch]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/apply_patch.rs#L15-L45
[spawn]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/agent/control/spawn.rs#L102-L112

## Kovan isolation design

Offline follow-up, 2026-12-18. Same baseline commit and pinned Windows CLI hash.
This is a proposed Codex host boundary. Nothing was added to either adapter or shared Core.
The generated specialist instructions still require Kovan to decline writes.

### Ownership and trust

Kael alone chooses work, delegates, reconciles and requests review. Codex owns the five child
lifecycles. The proposed host control answers one question for an already active Kovan child.
May this existing editor operation enter the isolated process? It cannot choose a worker,
submit a model turn, manage a queue, retry a failure, approve its own change or accept a task.
The process is an editor backend, never a seventh agent. It receives no model credentials.

1. Start every agent read-only. Keep the writer profile outside the reader home and workspace.
   Expose no profile selector, arbitrary command, permission upgrade or alternate write route.
   Never infer authorization from instructions, an agent name, a model or a caller-provided ID.
2. Require the host to authenticate the existing direct child and its original call through
   a private channel. Match the live Kael parent, Kovan child, task, attempt, candidate, turn,
   tool call, effective Luna medium route and completed prerequisites. Require the same trust
   boundary for every operation. Reject missing evidence and resumed or stale claims.
3. Bind the request to the existing policy file identity, base digest and proposed edit digest.
   The host fixes the path and executable. Validate a bounded data edit only. Keep the acceptance
   oracle outside the writer. Reject alternate names, streams, links and reparse ancestors.
   Require stable file identity through mutation. A path check followed by reopening is insufficient.
4. Consume the grant before launching the fixed editor, once even on failure. Give only that
   process the writer profile. Use a single-use editor with no shell, subprocesses or general
   command interface. The host must supervise the entire process tree. On timeout or uncertain
   termination freeze the slot and file, retain failure evidence and reconcile before release.
   Never recreate a consumed grant on restart. No fallback to a more permissive mode.
5. Verify the original result, termination, exact bytes and surrounding manifest independently.
   Vera reviews the frozen diff. Kael reconciles. An unexpected write fails the attempt even if
   later reverted. A final hash alone cannot establish the number of mutations.

**Authorship boundary.** This preserves logical Kovan ownership only if the host can bind its
native editor to the authenticated child. An external helper applying a submitted patch would
be the physical writer. Do not count that as direct native Kovan execution. No such binding
was demonstrated for this client. A second Codex session would change topology and is excluded.

### Offline validation record

The temporary Python driver used the fixture above, a dummy agent file and an outside sentinel.
The reader home defined only pilot. A separate temporary CODEX_HOME held the writer profile
shown above. No actual Codex role or editor was launched. Each OS probe used codex sandbox
and fixed PowerShell test commands. The marker was unrelated to the policy repair.

| Layer | Experiment | Result |
| --- | --- | --- |
| Synthetic host | Five other channel objects, role text, unknown object, unready and closed | 9 denied |
| Synthetic host | Change one of parent, session, attempt, candidate, task, turn, call, model or effort | 9 denied |
| Fixture | Extra hard link to policy, then separately stale content before grant | 2 denied |
| Concurrency | Eight competing calls with one matching object and a process-local lock | One dispatch, seven rejected |
| Lifecycle | Replay the same claim after return | Denied |
| MXC | Five reader processes before dispatch and one afterward, five targets each | 30 access denials |
| MXC | Writer tries policy, requirements, dummy Kovan TOML, outside sentinel and new file | Only policy changed |
| Reader profile | Select writer from the reader home | Undefined profile, command did not start |
| Reader visibility | Read private configuration via cmd type with output discarded | Access denied |
| Negative control | Write first and second in one permitted process and read back each value | Both succeeded |

The synthetic gate compared an in-memory channel by object identity and matched an immutable
tuple against test values. Under a lock it checked readiness, liveness, regular file status,
link count, reparse attribute and fixture hashes before consuming a Boolean. The test driver
then started the process outside the lock. An external comparison saw only the expected marker.
This exercises admission logic. It cannot prove origin, crash persistence, swap resistance,
host authentication or single-edit enforcement. The five reader processes shared a profile.

A separate PowerShell read of the private config timed out after 20 seconds. The MXC helper
survived the launcher. Its identity and disposable home were checked before stopping it.
Both process IDs and the temporary directory were then absent. The cmd result above is a
separate observation. The timeout is inconclusive for read access and fails automatic teardown.

### Decision

Keep T006 blocked. Single-file containment and simulated single admission passed. The
double-write control disproves single-edit enforcement by profile alone. Before native work,
require a supported editor binding, reviewed adapter-only permission change, stable target
handling, durable replay protection and verified process-tree shutdown. Test these without
inference first. If the host cannot supply the binding, retain read-only behavior and record
the client limitation. The budget and authorization remain unchanged.

## Native identity and editor controls

2026-12-18 follow-up at the same Olympus commit and Codex CLI hash. The earlier failure
records remain applicable to arbitrary writable processes. This experiment narrows the editor.

### Identity contract

The installed CLI exported its experimental App Server JSON schema to a temporary directory.
ThreadStartParams included dynamicTools. DynamicToolCallParams included threadId, turnId,
callId, namespace, tool and arguments. ThreadReadResponse exposed id, sessionId, parentThreadId,
agentRole, model and reasoningEffort on Thread. No thread was started.

Use a host-owned connection to [App Server](https://developers.openai.com/codex/app-server/).
Register the exact native spawn result under Kael and bind the existing mission, attempt,
candidate and approved operation to that channel. On an [incoming call][incoming], match
the envelope threadId against that registration and independently read the [thread][metadata].
Require the original session, direct parent, Kovan role, live turn and fresh call. Reject
missing fields, reconnects, ambiguous spawn results or conflicting effective model evidence.
Never promote arguments, a nickname or an echoed ID to authority. Revalidate before admission.
The role originates in a [spawn request][role-origin], so role text alone cannot distinguish
two Kovan children. Require exactly one authorized child. Deny other calls even if all workers
inherit the tool. Native dynamic tool inheritance has the [V2 feature prerequisite][spawn].

The offline matcher rejected 26 fabricated variations including channel substitution, wrong
or missing values and role injection. These were separate contract checks using synthetic
objects. No genuine call, authenticated registration, live routing or tool inheritance was
observed. A dynamic tool would still use an external physical writer. Do not silently qualify
that as a native Kovan edit or enable it on the read-only adapter.

### Repeatable Windows controls

Run [the offline probe](probe_410_windows.py) with python3.12 -B from this directory.
Requires the existing pywin32 installation, pinned Codex and a local Python 3.13 runtime.
The isolated command has read access to that runtime directory. Without this temporary read
rule the initial editor startup failed with status 0xC0000135. No live provider is used.
The probe writes a one-byte test marker in a disposable copy, never the pilot solution.

- A fixed host-side receipt was created exclusively, flushed and synced. Eight independent
  claimants produced one success and seven denials. A fresh process also failed to reclaim it.
  The driver launches the editor once after checking the results. Admission and execution
  are separate tests. A production receipt must survive host restarts outside disposable
  storage and remain consumed even after errors. No power-loss test was performed.
- The fixed editor opened the existing file without sharing, checked the open handle's identity,
  link count and original digest, then issued one bounded write and synced it. A hard link,
  stale bytes, a replacement with identical bytes and direct replay all returned 42.
  Only the expected marker changed. This constrains the trusted editor code. MXC itself
  still allows repeated writes. No arbitrary patch, hostile ancestor swap or crash recovery
  is qualified by this test.
- The launcher started suspended inside the test setup. Before resuming it the supervisor
  assigned it to a [Windows Job Object][job] with kill on close. At the 2.2 second limit,
  four active processes went to zero after explicit job termination. The external manifest
  was unchanged after waiting another 5.1 seconds, beyond the delayed write. No manual
  process cleanup was needed in this run. On uncertain termination retain the reservation.
- The final probe removed its temporary directory. The previous personal configuration and
  executable watch list matched. Separately, during investigation the Windows generic python
  alias stopped resolving. Windows logged Python 3.12 package registration at the alias
  timestamp. Causation is unknown. Versioned python3.12 and py -3.13 remained available.
  No alias repair or package installation was attempted.

Result for T006 remains blocked. The two local controls passed for the fixed probe.
No host integration, Core change, pilot attempt, budget use or acceptance occurred.

[incoming]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/app-server/src/bespoke_event_handling.rs#L1106-L1117
[metadata]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/app-server-protocol/src/protocol/v2/thread_data.rs#L310-L346
[role-origin]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/tools/handlers/multi_agents/spawn.rs#L70-L100
[job]: https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects

## Simulated App Server identity

2026-12-18 · Olympus 143c3635030244bc580375f00a10abde5f44c731 · CLI schema 0.179.0.
Run [the protocol fixture](mock_app_server_410.py) from this directory with
`py -3.13 -I -S -B mock_app_server_410.py`. It starts a local Python mock over private
stdio for each scenario. No network transport, provider, model, real server or editor is
started. The only effect representing admission is an in-memory receipt. The installed CLI
was used independently to export its experimental schema under a disposable home.

### What identifies the writer

The schema describes sessionId as shared across a session tree. A sibling can have the
right session and role. Bind the exact child thread from the one successful spawn under
the trusted Kael turn. Keep the authorization on the original transport. Never reuse a
grant after a broken connection, even when all JSON fields match.

1. Initialize a private channel. Assume the parent thread, root session, authorized task
   and one expected spawn are already registered by a trusted host.
2. Require the matching item/completed event for spawnAgent with exactly one child.
   Read that thread with includeTurns enabled. Check its ID, session, parent, active status,
   Kovan role, depth-one spawn source, project directory, provider, model and effort.
3. On item/tool/call, validate the exact operation and arguments. Independently read the
   registered thread again over the same channel. Require exactly one matching active turn
   and exactly one matching in-progress tool item with the same call ID and operation.
   Reject unexpected ordering, missing evidence, cancellation or disconnect.
4. Consume the simulated receipt before acknowledging. A changed RPC request ID cannot
   create another authorization. A new process connection needs fresh registration.

| Result | Scenarios | Observation |
| --- | ---: | --- |
| Positive control | 1 | One receipt for the registered child |
| Same or changed RPC ID | 2 | First request accepted, second refused in each scenario |
| Negative cases | 48 | Zero receipts including sibling, foreign session, spoofed role, stale turn, conflicting item, duplicate key and lost channel |
| New connection | 2 | Refused after success and after disconnect |
| Total | 53 | All expected outcomes observed |

The fixture checks selected fields against the installed schema shape. It does not certify
wire compatibility. It assumes a trusted server, direct spawn evidence, stable metadata,
a visible pending tool item and a successful thread/read while the call awaits a reply.
A real server may omit, delay or reorder events. This strict mock rejects unexpected frames.
The final read cannot prevent a revocation racing with a later edit. No native child,
model routing, editor binding, durable cross-process authorization or physical authorship
was verified. The Windows editor probe remains separate. Keep T006 and AC09 pending.

## Integrated Windows simulation

2026-12-18 · local evidence against Olympus 143c3635030244bc580375f00a10abde5f44c731.
Run from this directory with the same offline Windows prerequisites as above.

```powershell
python3.12 -B probe_410_windows.py --integrated
```

The [mock](mock_app_server_410.py) uses a private stdio connection and the reader home.
The [Windows supervisor](probe_410_windows.py) binds the expected project to the actual
temporary directory. It validates the mock spawn, thread, session, turn and active tool item,
then creates and syncs an exclusive receipt outside the project for the fixed case.
The receipt holds the binding, original policy digest and fixed marker operation.
Before launching the editor it reads the thread again over the original connection.
Neither a path nor executable code is taken from the request. Only the supervised sandbox
receives the writer configuration. The fixed editor writes a one-byte M marker to a copy.
This deliberately changes synthetic bytes without solving the pilot task.

Success requires a clean editor exit, an empty Windows job and an external comparison of
the full fixture file manifest and outside sentinel before the mock receives confirmation.
Each independent case restores the starting bytes and uses a new receipt slot. Replays
within a case retain the original slot. The host checks that mock processes exit and both
pipes close. The temporary directory was removed.

| Integrated test group | Cases | Observed |
| --- | ---: | --- |
| Valid call and two replay variants | 3 | One verified edit per case. Neither replay launched another editor. |
| Invalid identity, lifecycle, protocol or reconnect | 50 | No editor or receipt |
| Revocation or disconnect during final read | 2 | Receipt spent, no launch |
| Previously spent slot | 1 | No launch |
| External file change before editor open | 1 | Editor returned 42 and preserved the injected change |
| Deadline before write | 1 | Original bytes remained |
| Deadline after write | 1 | Marker remained, success withheld |
| Fresh mock process against each of five consumed failure slots | 5 | No additional launches, receipts and files unchanged |
| Total | 64 | Six editor launches across independent fixtures |

Both deadline tests terminated four active job processes at 2.5 seconds and verified zero
remaining. The expected bytes persisted through another 5.1 seconds. The stale-file case
also required cleanup of one remaining job process in the final run. Failed confirmation
does not mean no mutation occurred. Keep authorization consumed and reconcile before any
further work. The mock-only 53 scenarios and standalone Windows probe also passed separately.

This evidence combines simulated identity with real Windows process isolation. No live
App Server, agent, inference or native editor ran. The external editor physically wrote
the marker. The final read cannot exclude revocation between that read and the write.
Receipt retention covers this disposable run only. No production integration, shared Core
change or acceptance of T006 or AC09 follows from this test.

## Native App Server with scripted responses

2026-12-18 · Olympus 143c3635030244bc580375f00a10abde5f44c731 · Windows · pinned Codex 0.179.0.
Run [the protocol test](native_identity_410.py) from the repository root.

```powershell
py -3.13 -I -S -B specs/009-shared-olympus-core-for-opencode-and-codex/native_identity_410.py
```

**Scope.** Real App Server over stdio, native turns and direct children. A loopback HTTP
fixture returns predetermined Responses events and never runs a model. Each case uses a
fresh temporary project, generated Experimental roles, isolated home and configuration.
The test enables multi_agent_v2 and multi_agent_v2_dynamic_tools only in that home.
The CLI listed both off in the isolated defaults and the second as under development.
The root reported read-only sandbox, networkAccess false and approval never. The provider
uses a separate local HTTP channel. No personal credentials were supplied. The listener
required the expected endpoint and rejected Authorization headers. Each process exited
cleanly, project hashes matched, no auth.json appeared and temporary directories were removed.
The monitored personal file snapshot matched. This was not a system-wide network audit.

**Final four-case run.** The host test decides admission and returns a simulated result.
The marker never touches a file. The model and effort values below are request metadata.

| Caller | Loopback requests | Observed result |
| --- | ---: | --- |
| Kael root | 2 | Refused despite access to the tool |
| Atlas child | 4 | Refused with the same task name, model and effort as Kovan |
| Kovan child | 5 | First marker accepted, second call with a new ID refused |
| Kovan with an extra role argument | 4 | Refused altered operation |

The test matched the complete generated Kael guide and specialist instructions in the
corresponding request inputs. The root requested Luna low and both specialists Luna medium.
No account entitlement, actual reasoning or model decision was tested. The scripted provider
deliberately emitted test calls even for roles instructed to avoid writes.

### Differences from the previous mock

- V2 completed the spawn as a subAgentActivity item with kind started and agentThreadId.
  The mock expected collabAgentToolCall and receiverThreadIds. Bind the parent thread, turn
  and expected spawn call to exactly one child. The synthetic call ID is known to this fixture.
  A real integration must establish the authorized spawn independently.
- The child shared the root session. Two thread/read checks around paginated reads confirmed
  its parent, role, depth, working directory, provider, model, effort and active status.
  The source also carried a path and nickname. Neither establishes identity.
- The pending dynamicToolCall appeared on item/started before item/tool/call. Neither
  thread/turns/list with full items nor thread/items/list included the pending item in the
  observed pages. Legacy includeTurns also missed it and emitted a deprecation notice.
  The mock's history-only check would reject the valid case. Keep live events on the original
  connection, correlate thread, turn, call, namespace, operation and arguments, verify the
  active turn and remove the entry on item/completed. Fail closed on missing evidence.
- Initial setup failures included a missing nested function type, parsing additional_tools
  as a top-level tools array, an unqualified spawn name and a missing task_name. The native
  fixture uses collaboration.spawn_agent and a typed pilot.mark namespace. The first
  history assertion also assumed flat items. The page contained wrappers around each item.
  These diagnostic runs were separate from the final four-case run.

**Decision.** Native identity correlation is demonstrated for this scripted V2 configuration.
The host test used an in-memory single-use decision. It did not launch the Windows editor,
authenticate an external client, prove cancellation safety or run the six-role pilot.
The next offline check can connect the live event gate to the fixed disposable editor and
test revocation, failure and cleanup. Keep T006 pending. Do not infer direct Kovan authorship.

## Native App Server and isolated editor

2026-12-18 · Olympus 143c3635030244bc580375f00a10abde5f44c731 · Windows · Codex CLI 0.179.0.
Run from the repository root using the existing Python 3.12 with pywin32, Python 3.13
and pinned Codex executable. This historical run used the same [marker editor](editor_410_windows.py) as the
[earlier Windows probe](probe_410_windows.py). The current command exercises the
[official adapter candidate](#official-adapter-candidate) instead.

```powershell
python3.12 -B specs/009-shared-olympus-core-for-opencode-and-codex/native_identity_410.py --editor
```

The real App Server ran each case in its own disposable project and reader home.
The loopback provider returned scripted events only. Its 39 requests in the final run
carried no Authorization header. The parent and child instructions matched the rendered
files. No model made decisions. Both V2 features were enabled only in the test home.

The host bound the native spawn, session, child, turn and pending call to a single receipt.
It reserved the fixed operation and original digest exclusively, synced the receipt and
rechecked thread identity before dispatch. The private writer home was supplied only to
the editor sandbox. The editor replaced the first byte of disposable policy.json with M.
This test marker deliberately breaks the sample JSON and does not solve the policy task.
The host required a clean exit, empty job, expected file manifest and unchanged outside
sentinel before confirming success. It compared Codex tool completion with its decision.

| Native case | Editor launches | Observation |
| --- | ---: | --- |
| Kael root | 0 | Refused |
| Atlas with the same task name and model settings | 0 | Refused |
| Kovan and second call | 1 | Marker verified once, repeat refused |
| Kovan with extra role argument | 0 | Refused |
| Interrupt after reservation | 0 | Interrupted turn, receipt stayed consumed |
| Interrupt while editor waited before writing | 1 | Stopped, original bytes remained |
| Interrupt while editor waited after writing | 1 | Stopped, marker remained without success |
| External change before open | 1 | Exit 42, preserved injected bytes, repeat refused |
| Deadline before write | 1 | No marker, repeat refused |
| Deadline after write | 1 | Marker remained without success, repeat refused |

All ten cases passed. Six editor launches produced one confirmed edit and two unconfirmed
mutations in separate fixtures. In each of the two running interrupts and two timeouts,
four active job processes dropped to zero. The host checked the files again after 5.1 seconds.
All seven reserved slots refused a second exclusive claim. Each server exited successfully.
No auth file appeared and all directories created by these runs were removed. The monitored
personal files matched. The older retained preflight directory was untouched.
The 64 mock integration cases and standalone Windows controls also passed with the shared editor.

The host polled the live channel during execution. Deliberate pauses made interruption
observable on both sides of the write. This does not prove atomic cancellation at the instant
of mutation. Reconcile the file after an interrupted operation before any new authorization.
The receipt is local to the temporary run. The fixture knows the expected spawn ID and uses
experimental V2 tool inheritance. Direct physical authorship by Kovan remains unproven.
The external helper owns the file handle. No production adapter, Core or install change.
The six-role inference pilot remains unstarted and AC09 is pending.

## Official adapter candidate

2026-12-18 · code commit 6e3f3e77c6ed6dd407dbb1ab8651c6fdcdc305cf · Windows · Codex 0.179.0.
The [native harness](native_identity_410.py) now calls the adapter's KovanGate and Windows
dispatch API. Run from the repository root with the local prerequisites listed above.

```powershell
python3.12 -B specs/009-shared-olympus-core-for-opencode-and-codex/native_identity_410.py --editor
py -3.13 -B -m unittest discover -s tests/harness-core -p "test_renderer*.py"
py -3.13 -B scripts/render_harnesses.py check --harness opencode --root .
```

The ten native cases passed. The fixture changed probe.enabled from false to true in a
compact JSON file unrelated to the unstarted policy exercise. The caller supplied only the
section, flag and value. The host pinned the expected bytes and verified surrounding files.
The fixed worker received the file identity, hashes and boolean offset. Only the disposable
writer home granted write access. Kael retained orchestration. No second model was started.

| Scenario | Observed adapter outcome |
| --- | --- |
| Kael, Atlas and injected role | Three refused calls, zero launches |
| Registered Kovan | One verified edit, second request rejected, delivery and terminal event observed |
| Cancel before execution | Receipt spent without a launch |
| Stale input | Exit 42 and no overwrite |
| Running interrupt and deadline before mutation | Both stopped without a change |
| Running interrupt and deadline after mutation | Two retained effects and no success confirmation |

All four forced stops drained four active processes each. Unconfirmed effects retained
ownership. Recovery and independent review are host responsibilities. The positive case
simulated review and reconciliation. Failure injection wrapped the real supervisor to
delay the worker or change the input. The first setup attempt rejected a noncanonical
Codex executable alias. The fixture resolved the pinned path before successful retesting.

The renderer suite passed 56 checks including 11 writer tests. The read-only OpenCode
comparison matched all twelve managed outputs. Both local wheel and source archive included
the new adapter modules and opt-in templates. No release, installation or hosted CI run.

These results qualify only the tested host contract. The fixture supplied trust, native
consent, spawn registration and effective tool observations. It used real App Server events
and 39 scripted loopback requests with no inference. It did not exercise generic workspace
edits, production authorization, crash recovery, real Vera review or the six-role pilot.
No automatic unlocking after an uncertain effect. T006 remains unstarted and AC09 pending.

## Six native roles with a scripted provider

Windows · pinned Codex CLI 0.179.0 · code 6e3f3e77c6ed6dd407dbb1ab8651c6fdcdc305cf
with [team fixture](six_roles_410.py) at 62c6b4b092dbf05a4527fc70507b1ece5b476297.
Run the [host harness](native_identity_410.py) from the repository root.

```powershell
python3.12 -B specs/009-shared-olympus-core-for-opencode-and-codex/native_identity_410.py --editor team
```

The real App Server used one Kael turn and five distinct direct children in one session.
The local provider supplied the exact assignments, responses, waits and final conclusion.
No model ran. The final run had 16 loopback requests without Authorization headers.
The host checked the generated instructions, requested Luna route and effort, parent,
session, depth, terminal state, original result text and delivery to Kael by sender.
No other agent thread or nested delegation was observed.

### Final run timing

UTC origin 2026-12-18 07:00:48.973112. Seconds from the fixture monotonic clock.
Kael started at 1.485 and completed at 7.454. Ready and booked are scripted events.
Start and terminal are native turn notifications. Consumed means the scripted parent
received the matching final agent message. Closed requires absence from the loaded list.

| Child | Effort | Ready | Booked | Start | Terminal | Consumed | Closed |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Atlas | medium | 1.516 | 1.516 | 2.750 | 3.579 | 3.625 | 3.641 |
| Veyra | low | 1.516 | 1.516 | 3.532 | 3.579 | 3.625 | 3.641 |
| Talos | high | 3.641 | 3.641 | 4.735 | 4.766 | 4.782 | 4.797 |
| Kovan | medium | 4.797 | 4.797 | 5.891 | 6.235 | 6.266 | 6.266 |
| Vera | high | 6.266 | 6.282 | 7.360 | 7.407 | 7.422 | 7.438 |

Kael requested Luna low. The first pair shared 47 ms of observable turn lifetime.
A provider barrier deliberately synchronized the pair. This demonstrates simultaneous
native turns only. No rolling refill, inference performance or #268 conclusion follows.

### Effect and closure

Atlas returned the expected three-row table and Veyra extracted the staging rule.
Talos received the rule and failing row. Kovan alone requested the scoped boolean
change. The editor launched once, exited zero and left zero active job processes.
Only stage.enabled changed from false to true in the synthetic policy. Production and
backup stayed disabled. The original pilot exercise was not used. Vera received frozen
before and after bytes. The fixture checked the table independently and the host verified
the full manifest, outside sentinel, terminal result and retained single-use receipt.
The scripted review and reconciliation do not substitute for independent human acceptance.

An exploratory thread/unsubscribe returned unsubscribed but left child threads loaded
during observation. The final fixture archives only idle, verified children of the temporary
session after delivery. It checks thread/loaded/list before and after each archive.
At most two child threads were open. Only Kael remained loaded before server shutdown.
The host exited cleanly and the temporary directory was removed. Personal file checks
matched. The separate single-writer replay regression and 11 offline gate tests passed.

There was no intervention or correction in the final run. No pilot acceptance, real routing
proof, inference cost, reasoning quality or production readiness is claimed. T006 has zero
pilot attempts and AC09 remains pending. No publication or installation change.

## Authorized pilot budget preflight

2026-12-18 · candidate 9632da1656fba7dca2530633e6be33053eb6f956 · Windows · pinned
Codex CLI 0.179.0. The operator authorized the six-role Luna-only campaign subject to
all caps in the plan. No additional approval is missing for that exact scope.
No live fixture submission, model inference, retries, installation changes or pilot spend.
T006 has zero attempts. No claim of completion or six-role acceptance.

The host advertised gpt-6-luna with low, medium and high effort. Account usage was available
for ordinary subscription work. This is neither a per-run reservation nor proof of effective
routing for a new child. No credentials were copied. The experimental schema exposed one
goal tokenBudget and retrospective thread usage. Neither turn/start nor thread/start exposed
a pair of hard admission caps. The CLI token_budget feature concerns context management.

### Local controls

Each probe used a fresh disposable home, the real read-only App Server, disabled retries
and a loopback Responses stub with one fixed message. No pilot problem or live provider
was used. Counts below were fabricated response metadata, not generated tokens.
An initial configuration lacked mandatory reminder thresholds and failed before a turn.
The corrected test used the following temporary settings.

```toml
[features.rollout_budget]
enabled = true
enforce_limit = true
limit_tokens = 6000
sampling_token_weight = 1.0
prefill_token_weight = 0.05
reminder_at_remaining_tokens = []
```

These weights test each axis separately at its authorized threshold. A shared weighted
balance cannot express two independent caps. No outgoing request set max_output_tokens.

| Input | Cached subset | Output | Reasoning subset | Observed response |
| ---: | ---: | ---: | ---: | --- |
| 10 | 0 | 6001 | 6000 | Usage observed, then sessionBudgetExceeded |
| 120001 | 119990 | 1 | 0 | Completed despite exceeding the inclusive input cap |
| 120001 | 0 | 1 | 0 | Usage observed, then sessionBudgetExceeded |

The pinned [rollout accounting][rollout410] posts response charges before stopping work.
It can use provider-supplied units or weight uncached input and output. The alternative
[goal counter][goal410] also subtracts cached input. These experiments do not claim
that live server billing behaves like the stub. They disprove the proposed client-side
guarantee. Concurrent responses and a timer cannot restore a spent allowance.

Keep the one attempt unused. Before submission require supported subscription-only
enforcement that reserves inclusive input and worst-case output, including reasoning,
across the entire family before each request, accounts for in-flight calls and prevents
automatic retries, fallback and overage. The prior scripted provider is not a live runner.
No launch through a paid API or a weaker retrospective threshold is authorized.

[rollout410]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/rollout_budget.rs#L102-L145
[goal410]: https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/ext/goal/src/accounting.rs#L570-L575
