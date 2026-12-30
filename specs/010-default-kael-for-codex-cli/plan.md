# Plan: Default Kael for Codex CLI

<!-- evospec-flow -->

<!-- evospec-feature: F-6357c8cd2329499e943cebce35949ff9 -->

<!-- evospec-generated:start -->
[Feature specification](spec.md) · [Tasks and progress](tasks.md)
<!-- evospec-generated:end -->

## Plan

### Approach
Reuse the native renderer and ownership transaction. Store a scoped digest of
   the Kael block, retain user bytes outside it, and check both agent locations
   when diagnosing Direct. Restrict global writes to an explicitly selected
   Codex home.

### Verification
Run disposable lifecycle, collision and recovery cases, compare rendered agents
   and check Direct in two projects. Review packaging and bilingual guidance. No
   inference or personal configuration changes.

<!-- evospec-notes:start -->
<!-- evospec-notes:end -->
