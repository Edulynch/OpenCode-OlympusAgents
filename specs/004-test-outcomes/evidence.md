# Test evidence across a summary gap

[Issue #354](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/354)
reported a completed test missing from a child summary. The original result
said `truncated=false`. The later model input is unknown. This change to
[Core](../../olympus/policies/result-lifecycle.md#missing-result-reconciliation)
and [Kovan](../../olympus/harnesses/opencode/agent-prompts/kovan.md)
targets reporting and reconciliation. It cannot force a host-generated
summary to preserve fields or make an inaccessible result visible.

## Offline walkthrough

Each row starts independently with the same synthetic assignment, attempt
`a1`, selector `reconnect/Stop`, original result `r1`. The summary omits
the outcome. Inspect the permitted original first. Use only the supplied
matching artifact for gaps. The rows below record a manual policy review
against synthetic inputs. No runner, history lookup or automatic compaction
was invoked.

| Case | Available evidence | Disposition |
|---|---|---|
| Pass | Completed r1, explicitly uncut, exit 0, one pass in 36.8 s, teardown reports Compose project removal | Use r1. Limit the cleanup claim to the script report. |
| Failure | Completed r1, exit 1, one failure, teardown reports project removal | The test gate failed despite tool completion and removal. |
| Incomplete cleanup | r1 exit 0, one pass, teardown reports a remaining volume | Preserve the pass and flag incomplete cleanup. |
| Explicit truncation | r1 marked truncated, exit 0. A report tied to a1, r1 and this selector records one pass. | Reuse that count. Teardown is unknown. |
| Unavailable | Only a reference to r1, outside current read authority | No fetch. Leave execution unconfirmed. |
| Mismatch | No accessible r1. Passing report belongs to a2 or a different selector. | Reject the report. No claim about truncation or exit. |
| Conflict | r1 records exit 1 and one failure. A matching report says one pass. Both lack teardown evidence. | Retain the known nonzero exit. Counts are disputed. |

The following lines are the reviewed `TESTS` fields in row order. All use the
existing result handoff. No row needs a new worker, replay or extra message
to state what is known. Unknown execution remains `COMPLETION_UNCONFIRMED`.
No field authorizes a retry. Omit raw logs, credentials and unrelated history.

```text
TESTS: a1 reconnect/Stop r1 exit=0 passed=1 (36.8s) teardown=Compose project removal reported
TESTS: a1 reconnect/Stop r1 exit=1 failed=1 teardown=project removal reported
TESTS: a1 reconnect/Stop r1 exit=0 passed=1 teardown=incomplete (volume remains)
TESTS: a1 reconnect/Stop r1 truncated=true exit=0 passed=1 (matched report) teardown=unknown
TESTS: a1 reconnect/Stop r1 unavailable exit=unknown counts=unknown teardown=unknown
TESTS: a1 reconnect/Stop r1 unmatched report rejected exit=unknown counts=unknown teardown=unknown
TESTS: a1 reconnect/Stop r1 exit=1 counts=unknown (conflict) teardown=unknown
```

## Cost of the fixture

Against `9959ce4`, the rendered Kovan file grew from 7,217 to 7,329 tokens
(+112, 1.55%). This includes frontmatter and is a static size comparison.
Each example replaces one existing field in one handoff, so the fixture
adds zero handoffs across seven cases. The fields cost 28, 21, 23, 25,
20, 22 and 23 tokens respectively. Relative to a synthetic four-token
`TESTS: unknown` placeholder, that adds 16–24 tokens per report. No new
retrieval call is part of the fixture. Reading an authorized artifact in
practice may add tool calls and context.

Reproduce at the candidate checkout with Python and tiktoken 0.9.0.
Count LF-normalized text without a trailing newline on individual fields.

```python
from pathlib import Path
import subprocess
import tiktoken

def tokens(text):
    return len(enc.encode(text))

enc = tiktoken.get_encoding("o200k_base")
path = ".opencode/agents/kovan.md"
before = subprocess.check_output(["git", "show", "9959ce4:" + path], text=True, encoding="utf8")
after = Path(path).read_text(encoding="utf8")
doc = Path("specs/004-test-outcomes/evidence.md").read_text(encoding="utf8")
rows = doc.split("```text\n", 1)[1].split("\n```", 1)[0].splitlines()
print(tokens(before), tokens(after), tokens("TESTS: unknown"), list(map(tokens, rows)))
```

These counts describe authored examples and file size. They do not measure
provider inputs, cache use, billing, actual agent behavior or avoided
handoffs. The original incident's recovery cost cannot be counted as
savings. No live trial, consumer access, new store or permission change
was part of this work.
