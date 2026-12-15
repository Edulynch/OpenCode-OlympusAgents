<div align="center">

# 🏛️ Olympus Agents

<img src="docs/assets/olympus-cover.png" alt="El equipo de Olympus Agents en el monte Olimpo" width="100%">

**Tu equipo de programación con IA. Una instrucción, seis roles. Tú tienes el control.**

🌐 **[English](README.md) · Español**

[![Última versión](https://img.shields.io/github/v/release/Edulynch/OpenCode-OlympusAgents?style=flat-square)](https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest) [![Windows validado](https://img.shields.io/badge/Windows-validado-2563eb?style=flat-square)](docs/HARNESSES.md) [![Linux (WSL 2)](https://img.shields.io/badge/Linux-WSL%202-2563eb?style=flat-square)](docs/INSTALLATION.md#linux-sh-entrypoint) [![OpenCode v2.5.1](https://img.shields.io/badge/OpenCode-v2.5.1-2563eb?style=flat-square)](https://github.com/anomalyco/opencode/releases/tag/v2.5.1) [![Licencia MIT](https://img.shields.io/badge/Licencia-MIT-f59e0b?style=flat-square)](LICENSE)

**[🎯 Pruébalo](#your-first-task) · [⚡ Instala](#fast-install) · [👥 Equipo](#the-team) · [🧭 Flujos](#task-parallelism) · [🛠️ CLI](#portable-cli) · [📚 Guías](#guides)**

</div>

<a id="your-first-task"></a>

## 🎯 Tu primera tarea

Después de [instalar Olympus](#fast-install), abre OpenCode en tu proyecto y dile a Kael qué quieres hacer:

> 📱 **Crea:** Haz una app en Flutter para registrar hábitos, con almacenamiento local y una primera pantalla sencilla.

> 🐛 **Corrige:** Averigua por qué falla esta API, corrige la causa y ejecuta las pruebas relevantes.

**🧭 Empieza con Kael.** Se encarga de sumar especialistas cuando aportan algo. No tienes que elegir un agente para cada paso.

Kael conserva la evidencia de validación aplicable durante la implementación, los pull requests, CI y las etapas de publicación, así que no hace falta repetir pruebas solo porque cambió la etapa. Si queda un criterio de aceptación sin validar, solicita la comprobación mínima necesaria; las revisiones y los controles de publicación obligatorios siguen vigentes.

Para una tarea normal, describe el resultado a Kael; no necesitas un comando slash de Olympus ni forzar trabajo paralelo.

<a id="fast-install"></a>

## ⚡ Instala o actualiza

**Requisitos:** OpenCode V2, Python 3.11+, Git y [uv](https://docs.astral.sh/uv/getting-started/installation/). En Windows, las operaciones sobre recursos también requieren PowerShell 7 (`pwsh`). Los mismos comandos funcionan en Windows y Linux.

Elige un tag de las [versiones estables publicadas](https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest). Desde v0.17.0, instala el paquete CLI seleccionado y después los recursos globales. El ejemplo usa v0.17.0; comprueba que el tag esté publicado antes de ejecutarlo:

```sh
uv tool install git+https://github.com/Edulynch/OpenCode-OlympusAgents@v0.17.0
olympus install
```

Comprueba que el directorio indicado por `uv tool dir --bin` esté en PATH y que se seleccione el ejecutable de uv antes de gestionar los recursos. Verifica con `olympus version` y `olympus doctor --scope global`.

🛡️ **Alcance:** la instalación es **global para tu usuario y solo para OpenCode**. Las operaciones sobre recursos usan los archivos incluidos en el paquete CLI, y configuran a Kael como agente global predeterminado. El paquete CLI y los recursos se administran por separado.

**¿Actualizas desde v0.15.5 o anterior?** Conserva el CLI operativo hasta verificar el ejecutable de uv. La transición real desde la distribución anterior solo se ha cualificado en Linux. Consulta la [guía de transición](docs/INSTALLATION.md#one-time-linux-cli-transition-from-v0155) y las [indicaciones para el ejecutable en Windows](docs/INSTALLATION.md#advanced-install-from-a-local-source-checkout).

## 📌 Instala una versión específica

Elige un tag inmutable más reciente y verificado y sustituye `vX.Y.Z`. Para actualizar el CLI y los recursos globales:

```sh
uv tool install git+https://github.com/Edulynch/OpenCode-OlympusAgents@vX.Y.Z
olympus install
```

Con el nuevo ciclo de vida, el tag fija el CLI y sus recursos incluidos. Ejecuta `olympus update` para consultar una versión estable posterior y obtener el comando de uv. Las versiones anteriores conservan sus comandos originales; consulta la [guía avanzada](docs/INSTALLATION.md#install-a-specific-version). `@latest` no es un selector de releases de GitHub. Un tag fijo no selecciona automáticamente versiones posteriores.

<a id="the-team"></a>

## 👥 Conoce al equipo

| Primario | Responsabilidad |
| --- | --- |
| 🧭 **Kael — The Orchestrator** | Decide y coordina la ejecución, reconcilia la evidencia, evalúa la aceptación y cierra la tarea. Consulta directamente los archivos del proyecto dentro del alcance autorizado. Delega en Kovan las ediciones, los comandos de shell y Git y las pruebas. |
| 🗺️ **Atlas — The Planner** | Primario independiente de análisis y planificación de solo lectura. Entrega un plan acotado a Kael; no ejecuta ni acepta el trabajo. |

**Los cuatro especialistas de Kael**

| Agente | Cuándo te ayuda |
| --- | --- |
| 🔎 **Veyra — The Explorer** | Encuentra código, documentación y evidencia relevante. |
| 💻 **Kovan — The Developer** | Investiga, implementa cambios acotados y ejecuta comprobaciones enfocadas. |
| ⚖️ **Vera — The Reviewer** | Revisa cambios de forma independiente para detectar errores y regresiones. |
| 🛡️ **Talos — The Sentinel** | Diagnostica fallas de seguridad y evalúa su impacto. |

Atlas es un primario independiente de solo lectura y nunca inicia agentes hijos. Los seis IDs estables son `kael`, `atlas`, `kovan`, `veyra`, `vera` y `talos`.

## 💬 Actualizaciones claras

Empieza por lo que ocurrió. Nombra quién actuó, el resultado y la evidencia
relevante; si hay un bloqueo, indica la condición y un siguiente paso útil. Las
respuestas simples deben sonar naturales: estos ejemplos no son una plantilla
obligatoria.

| Caso | Antes | Mejor |
| --- | --- | --- |
| Directa | «Voy a revisarlo». | «La API rechaza solicitudes sin `X-Request-ID`; las válidas devuelven `200`.» |
| En curso | «Sigo con ello». | «EN CURSO — Kovan ejecuta la prueba enfocada de la API; resumiré el resultado cuando termine». |
| Completada | «Listo». | «COMPLETADA — Kovan superó la suite enfocada de la API (14/14 pruebas); no queda trabajo solicitado». |
| Bloqueada | «No se pudo completar». | «BLOQUEADA — no hay una base de datos local, así que Kovan no puede ejecutar la comprobación de migración. Iníciala y vuelve a ejecutar `pytest tests/test_migration.py`.» |
| No ejecutada | «Todas las comprobaciones pasaron». | «NO EJECUTADA — omití la comprobación opcional en vivo porque no había un servicio disponible; las pruebas unitarias sí pasaron». |

🧠 **Modelos predeterminados:** los roles Sol usan GPT‑6.2 Sol. Los roles Luna y los modelos que elegiste explícitamente no cambian. [Configuración de modelos (en inglés) →](docs/INSTALLATION.md#olympus-cli)

<a id="task-parallelism"></a>

## 🧭 Flujos de trabajo normales

Describe el resultado a Kael en lenguaje natural. Elige el flujo mínimo útil y adapta el trabajo paralelo a las tareas independientes que ya están listas; Atlas es de solo lectura y no inicia agentes hijos. Olympus no ofrece comandos slash para tareas.

El límite de instrucciones predeterminado de Kael es de 10 agentes hijos directos por sesión principal y puede configurarse entre 1 y 20. Es un límite, no una meta ni una garantía del scheduler nativo. Una solicitud explícita de optimización aún requiere aprobar cualquier dirección no resuelta y aportar evidencia medida de antes/después, delta, objetivo y corrección. [Detalles del flujo (en inglés) →](docs/WORKFLOWS.md#ordinary-workflows)

<a id="portable-cli"></a>

## 🛠️ Olympus CLI

| Comando | Para qué sirve |
| --- | --- |
| `olympus --help` | Consulta los comandos más usados y sus ejemplos. |
| `olympus update` | Consulta una versión posterior e imprime el comando de uv con tag fijo, sin cambios. |
| `olympus install` | Instala o actualiza los recursos globales desde el paquete CLI actual. |
| `olympus agents list` | Consulta los modelos y el nivel de razonamiento de los agentes. |
| `olympus config set-max-parallel 10` | Configura el límite predeterminado de Kael; el rango es de 1–20 agentes hijos directos por sesión principal. |
| `olympus doctor --scope global` | Revisa la instalación global sin modificarla. |

🔍 **¿Necesitas más detalles?** Prueba `olympus update --help` para ver la ayuda del comando o agrega `--verbose` para ver qué se ejecutó. Para automatizar, usa `--json` en los comandos que lo admiten. [Todos los comandos y opciones avanzadas (en inglés) →](docs/INSTALLATION.md#olympus-cli)

<a id="fast-uninstall"></a>

## 🗑️ Desinstala

```sh
olympus uninstall
uv tool uninstall olympusagents
```

El primer comando elimina únicamente los recursos globales de OpenCode administrados por Olympus que no se hayan modificado. Ejecuta el segundo tras eliminar los recursos correctamente para quitar el paquete CLI administrado por uv. La eliminación del paquete por sí sola no toca los recursos de OpenCode. [Detalles de desinstalación (en inglés) →](docs/INSTALLATION.md)

<a id="guides"></a>

## 📚 Guías

La documentación técnica está en inglés.

| Tema | Dónde encontrarlo |
| --- | --- |
| ⚡ **Instalación y desinstalación** | [Alcance, opciones y solución de problemas](docs/INSTALLATION.md) |
| 🎯 **Cómo usar Olympus** | [Comandos y ejemplos](docs/WORKFLOWS.md) |
| 🛠️ **CLI** | [Configuración y diagnósticos](docs/INSTALLATION.md#olympus-cli) |
| 🧩 **Soporte de OpenCode** | [Funciones compatibles y sus límites](docs/HARNESS-CAPABILITIES.md) |
| 🛡️ **Seguridad** | [Reporta un problema de seguridad](SECURITY.md) |
| 🧑‍💻 **Contribuye** | [Desarrollo](docs/DEVELOPMENT.md) · [Hoja de ruta](docs/ROADMAP.md) · [Árboles de trabajo](docs/WORKTREES.md) |
| 📦 **Versiones** | [Última versión estable](https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest) · [Todas las versiones](https://github.com/Edulynch/OpenCode-OlympusAgents/releases) · [Registro de cambios](CHANGELOG.md) |
| 📖 **Toda la documentación** | [Índice de guías](docs/README.md) · [Licencia](LICENSE) |

## 🔗 Menciones

- [XERJ Corpus Hub](https://hub.xerj.org/corpus/edulynch--opencode-olympusagents) — un catálogo de proyectos de código abierto que da más contexto a las herramientas de IA.

## ⚖️ Uso y responsabilidad

Los agentes pueden modificar archivos y ejecutar comandos según los permisos que les concedas. Empieza en una rama de prueba, comprueba que los permisos correspondan a la tarea y revisa los cambios propuestos antes de aplicarlos o integrarlos. Ejecuta las comprobaciones pertinentes y confirma los resultados antes de confiar en ellos.

Olympus se proporciona «tal cual», sin garantías. Consulta la [licencia MIT](LICENSE) para conocer los términos completos, incluida la limitación de responsabilidad.
