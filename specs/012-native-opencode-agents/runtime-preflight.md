---
name: runtime-preflight
description: Compare a local Node runtime with a declared engine and check a startup file.
---

Inspect the supplied engine requirement and startup path. Compare the local
Node major with the exact major required. Run the approved syntax check
without starting the service. Report version mismatch and syntax failure
separately. A passing check cannot establish service health. Stop before
installation, configuration changes, network access or deployment.
