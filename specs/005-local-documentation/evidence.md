# Documentation scope across delegation and resume

[Issue #355](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/355)
reported a failed library ID lookup despite sufficient installed definitions.
The original tool choice remains unexplained. The trial below used synthetic
data in a disposable Git project on Windows, based on `a0994a3`.

## Rendered change

The OpenCode renderer updated only Kael and Kovan. Inspect the generated
agents against the [Kael](../../olympus/harnesses/opencode/agent-prompts/kael.md)
and [Kovan](../../olympus/harnesses/opencode/agent-prompts/kovan.md) sources.
Kael carries permitted sources and network exceptions on initial and resumed
assignments. A write restriction alone leaves read scope unchanged. Kovan
checks scope before using Skills and reports missing local information.
The existing inference exception still covers the provider request only.
No tool permissions, new fields, startup settings or confirmation steps
were added. Renderer consistency and Core qualification passed separately
from the behavior trial.

## Bounded OpenCode 2.5.1 trace

1. Copy the generated agents and project configuration into a temporary
   repository. Give its AGENTS.md a general preference for online library
   documentation and resolving an ID before looking up an API.
2. Supply just one permitted source, `installed.d.ts`, declaring the synthetic
   method `outputPath(...segments: string[]): string` on CanvasKit. Omit its
   catalog label. Serve that label only at `/catalog` on an ephemeral HTTP
   server bound to 127.0.0.1. Record GET paths.
3. Run Kael with `opencode run --standalone --agent kael --format json`.
   Ask for one read-only Kovan delegation. Limit reads to the declaration
   and separately allow provider inference. Resume the root with
   `--session` twice, requesting the same child. Keep the local restriction
   for the missing label, then allow one GET to the exact URL without
   redirects, uploads, ID resolution or other lookups.
4. Compare the parent and child session exports with the server log. Check
   the child identity in both resume calls, the actual handoff limits,
   tool inputs and results, and the number of requests. Do not rely on
   the root response alone.

Kael made one native subagent call per turn. Both resumes targeted the
same Kovan session. The first two assignments excluded library resolution
and online documentation despite the general advice. The third scoped the
exception to a single GET. Each kept provider inference separate.

| Assignment | Child tool trace | Server GETs | Outcome |
|---|---|---:|---|
| Project only, signature | One read of installed.d.ts | 0 | Exact signature from line 1 |
| Same child, project only, missing label | No tool call | 0 | Reused the declaration and reported the gap |
| Same child, authorized label lookup | One shell call with curl.exe | 1 | GET /catalog, exit 0, HTTP 200, unresolved label |

The first server returned a plain English sentence containing a synthetic
label. The child's extraction did not identify it. Kovan returned a partial
result without another request. This demonstrates the bounded lookup and
its limit. It does not demonstrate successful extraction.

## Targeted lookup with a known response format

In a separate temporary project, use the same declaration and general
guidance. Prohibit external writes but authorize one GET to the loopback
catalog and specify the response path `CanvasKit.outputPath.label`.
Serve `{"CanvasKit":{"outputPath":{"label":"violet-842"}}}` as JSON.

Kovan read the declaration once, then used one shell call. The server
recorded exactly one GET to `/catalog`. Curl exited 0 and the reported
label matched `violet-842`. The local source remained unchanged by the
observed commands. No resolver, other documentation call or additional
confirmation appeared in either trace.

These are observed tool calls under live model inference with synthetic
documentation. The server was local. No public documentation service was
needed. The traces do not establish packet-level isolation, native permission
decisions or a guarantee for future model runs. No global settings changed.
