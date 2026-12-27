<div align="center">

# 🏛️ Olympus Agents

<img src="docs/assets/olympus-cover.png" alt="El equipo de Olympus Agents en el monte Olimpo" width="100%">

**Tu equipo de programación con IA. Una instrucción, seis roles. Tú tienes el control.**

🌐 **[English](README.md) · Español**

[![Última versión](https://img.shields.io/github/v/release/Edulynch/OpenCode-OlympusAgents?style=flat-square)](https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest) [![Windows validado](https://img.shields.io/badge/Windows-validado-2563eb?style=flat-square)](docs/HARNESSES.md) [![Linux (WSL 2)](https://img.shields.io/badge/Linux-WSL%202-2563eb?style=flat-square)](docs/INSTALLATION.md#linux-sh-entrypoint) [![OpenCode v2.6.7](https://img.shields.io/badge/OpenCode-v2.6.7-2563eb?style=flat-square)](https://github.com/anomalyco/opencode/releases/tag/v2.6.7) [![Licencia MIT](https://img.shields.io/badge/Licencia-MIT-f59e0b?style=flat-square)](LICENSE)

**[⚡ Instala](#fast-install) · [🎯 Primera tarea](#your-first-task) · [🧩 Equipo](#the-team) ·
[🌐 Studio Web](#studio-web) ·
[🧪 Codex CLI](#codex) · [🧭 Flujos](#task-parallelism) · [🛠️ CLI](#portable-cli) · [📚 Guías](#guides)**

</div>

<a id="fast-install"></a>

## ⚡ Instala o actualiza

📦 **Necesitas** Python 3.11+, Git y [uv](https://docs.astral.sh/uv/getting-started/installation/).
En Windows también necesitas PowerShell 7 (`pwsh`).

🧭 **Elige tu entorno.** Para OpenCode V2, ejecuta ambos comandos. Para [Codex CLI](#codex),
ejecuta solo el primero y continúa en la sección de Codex.

🔄 **¿Ya usas Olympus con OpenCode?** Instala la [última versión estable][latest] con los mismos dos comandos.
Conservas tu perfil personalizado y las extensiones activadas.

📌 Cambia `v0.22.0` por la versión publicada que prefieras (`vX.Y.Z`).

```sh
uv tool install git+https://github.com/Edulynch/OpenCode-OlympusAgents@v0.22.0
olympus install
```

✅ Verifica la CLI con `olympus version`. Para OpenCode, ejecuta `olympus doctor --scope global`.

💡 Consulta las versiones con `olympus update`. Si `olympus update --help` incluye `--execute`, usa [`olympus update --execute`](docs/INSTALLATION.md#update-the-cli-and-opencode-together) para actualizar la CLI y los recursos globales de OpenCode.
`olympus install` configura OpenCode de forma global para tu usuario. Kael es el agente inicial.

**Código actual, Windows y OpenCode 2.6.7.** Ejecuta `opencode` para el cliente habitual
u `olympus` para Kael sobre Build y Atlas sobre Plan. Ambos perfiles conservan Build y Plan.
`olympus --check` verifica el [lanzador nativo](docs/WORKFLOWS.md#start-kael-on-build-and-atlas-on-plan)
sin enviar una consulta. Antes del cambio, revisa [cómo migrar la instalación](docs/INSTALLATION.md#isolated-opencode-profile).
La versión publicada v0.22.0 del ejemplo anterior conserva su [lanzador anterior](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.22.0/docs/WORKFLOWS.md#start-kael-on-build-and-atlas-on-plan).

[📖 Antes de v0.17.0](docs/INSTALLATION.md#install-a-specific-version)

<a id="your-first-task"></a>

## 🎯 Tu primera tarea

Después de [instalar Olympus](#fast-install), abre el perfil de Olympus en tu proyecto y dile a Kael qué quieres hacer:

> 📱 **Crea:** Haz una app en Flutter para registrar hábitos, con almacenamiento local y una primera pantalla sencilla.

> 🐛 **Corrige:** Averigua por qué falla esta API, corrige la causa y ejecuta las pruebas relevantes.

**🧭 Empieza con Kael.** Se encarga de sumar especialistas cuando aportan algo. No tienes que elegir
un agente para cada paso.

Kael conserva la evidencia de validación aplicable durante la implementación, los pull requests, CI
y las etapas de publicación, así que no hace falta repetir pruebas solo porque cambió la etapa.
Si queda un criterio de aceptación sin validar, solicita la comprobación mínima necesaria; las revisiones
y los controles de publicación obligatorios siguen vigentes.

Para una tarea normal, describe el resultado a Kael; no necesitas un comando slash de Olympus ni forzar
trabajo paralelo.

### 💬 ¿Qué te dirá Kael?

Si le pides que corrija la API, podrías recibir mensajes como estos según el resultado.

| Estado | Ejemplo de respuesta |
| --- | --- |
| 🔎 En curso | Kovan reproduce el error de la API. |
| ✅ Resuelto | La API funciona. Pasaron las 14 pruebas. |
| 🚧 Bloqueado | ¿Puedes iniciar la base de datos local? |
| 🧪 Sin verificar | Falta probar la API con el servicio real. |

<a id="the-team"></a>

## 🧩 Conoce al equipo

🧭 En **OpenCode**, **Kael** coordina a cuatro especialistas. 🗺️ **Atlas** planifica en modo de solo lectura.

| Agente | Rol | Tarea | Modelo y esfuerzo predeterminados |
| --- | --- | --- | --- |
| **🧭 Kael** | Orquestador | Coordina y valida la entrega. | gpt-6-luna · medium |
| **🗺️ Atlas** | Planificador | Prepara un plan sin delegar. | gpt-6.3-astra · low |
| **🔎 Veyra** | Explorador | Busca código y documentación. | gpt-6.3-astra · low |
| **💻 Kovan** | Desarrollador | Implementa y ejecuta pruebas. | gpt-6-luna · high |
| **⚖️ Vera** | Revisora | Detecta errores y regresiones. | gpt-6-luna · high |
| **🛡️ Talos** | Centinela | Evalúa riesgos de seguridad. | gpt-6.3-astra · low |

**En el código actual**, elige [Lite, Plus, Pro o Premium](docs/guide/perfiles-de-modelos.md)
para los seis agentes en Studio o desde la terminal. `olympus profiles list` muestra el equipo global.
`olympus profiles plus` permite revisar Plus y `olympus profiles plus --execute` lo aplica.
Plus es el [equipo predeterminado](olympus/core/models.toml). Los ajustes explícitos tienen prioridad.

<a id="studio-web"></a>

## 🌐 Olympus Studio Web

🧰 Gestiona los perfiles en tu navegador con Node.js 24+ y npm.

- 🧪 `olympus ui --sandbox` abre una sesión temporal sin cambiar tu equipo.
- 🌍 `olympus ui` (también `olympus profiles`) permite guardar perfiles y revisar los cambios antes de aplicarlos.
- 🌐 Cambia entre **inglés** y **español** con **EN / ES** sin perder tus cambios.
- 🌙 Elige **Sistema**, **Claro** u **Oscuro** arriba a la derecha.

<a id="codex"></a>

## 🧪 Codex CLI · experimental

🧭 **Inicia con Kael** · [Elige un proyecto, todos o la skill `$kael`](docs/guide/codex-es.md#kael).
Con la activación automática, abre `codex` y haz tu pregunta. Desktop es opcional.

🧬 **EvoSpec Direct** · Retoma el trabajo sin MCP. Conecta cada proyecto por separado, incluso con Kael global.
Las tres opciones de Kael funcionan sin crear un archivo `host.toml` a mano.

🔎 **Prueba sin consumir cuota.** Cambia `README.md` por un archivo de texto de tu proyecto.

```powershell
olympus codex work --target . --file README.md --task "Aclara la instalación" --budget 8 90000 4000
```

🛠️ **Para pedir el parche**, ejecuta `olympus codex login --execute` y añade `--run` al comando anterior.
Kael coordina y Kovan propone los cambios. Tú revisas, aplicas y pruebas el parche.

🛡️ [Probamos una tarea con Luna](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/428)
en Windows x64 con Codex CLI 0.179.0. Se exige esa compilación para ejecutar la tarea.
Falta validar los seis roles juntos. Las insignias de plataforma corresponden a OpenCode.

[📖 Presupuesto, archivos permitidos y revisión del parche →](docs/guide/codex-es.md#work)

<a id="extensions"></a>

<a id="project-compatibility"></a>

## 🔌 Compatibilidad con otros proyectos

¿Usas Engram o EvoSpec con **OpenCode**? Instala cada proyecto por separado y activa su extensión
en Olympus. Ambas vienen desactivadas. La [guía de Codex](docs/guide/codex-es.md) explica los
datos revisados y cómo comprobar una instalación independiente de EvoSpec Direct.

| Proyecto | Uso | Compatibilidad |
| --- | --- | --- |
| 🧠 [Engram][engram] | Memoria | Kael puede buscar y leer recuerdos. |
| 📋 [EvoSpec][evo] | Requisitos | Veyra puede omitir consultas de estado. |

🧠 **Engram** restringe 12 acciones de memoria del agente global Kael. Un cliente compatible decide
cuándo Veyra puede omitir una consulta de EvoSpec.

💡 **Para EvoSpec** necesitas el adaptador del proyecto y un cliente que envíe metadatos.
Las delegaciones nativas de OpenCode 2.5.1 solo envían texto.

🎛️ Ejecuta la línea del proyecto que uses y comprueba el resultado con el último comando en
`Global OpenCode extensions`.

```sh
olympus config enable-extension engram
olympus config enable-extension evospec
olympus config list --scope global
```

[📖 Configura cada integración](docs/reference/extensions.md)

<a id="task-parallelism"></a>

## 🧭 Flujos de trabajo normales

Describe el resultado a Kael en lenguaje natural. Elige el flujo mínimo útil y adapta el trabajo
paralelo a las tareas independientes que ya están listas; Atlas es de solo lectura y no inicia agentes
hijos. Olympus no ofrece comandos slash para tareas.

El límite de instrucciones predeterminado de Kael es de 10 agentes hijos directos por sesión principal
y puede configurarse entre 1 y 20. Es un límite, no una meta ni una garantía del scheduler nativo.
Una solicitud explícita de optimización aún requiere aprobar cualquier dirección no resuelta y aportar
evidencia medida de antes/después, delta, objetivo y corrección.
[Detalles del flujo (en inglés) →](docs/WORKFLOWS.md#ordinary-workflows)

<a id="portable-cli"></a>

## 🛠️ Comandos CLI

| Comando | Para qué sirve |
| --- | --- |
| `olympus --help` | Muestra la ayuda. |
| `olympus update` | Consulta la última versión estable. Añade `--execute` para aplicarla y verificarla. |
| `olympus install` | Actualiza los recursos globales. |
| `olympus agents list` | Muestra modelos y esfuerzo. |
| `olympus config set-max-parallel 10` | Fija el límite de agentes (1–20). |
| `olympus doctor --scope global` | Verifica la instalación global. |

🔍 **¿Necesitas más detalles?** Prueba `olympus update --help` para ver la ayuda del comando o agrega
`--verbose` para ver qué se ejecutó. Para automatizar, usa `--json` en los comandos que lo admiten.
[📖 Más opciones →](docs/INSTALLATION.md#olympus-cli)

<a id="troubleshooting"></a>

## 🩺 Solución de problemas

### ¿La terminal no reconoce `olympus`?

1. Ejecuta `uv tool dir --bin` para localizar la carpeta de ejecutables.
2. Añade esa carpeta al `PATH` de tu usuario y abre otra terminal.
3. Ejecuta `olympus version`. Si faltó el segundo paso de instalación, ejecuta `olympus install`.

<a id="fast-uninstall"></a>

## 🗑️ Desinstala

```sh
olympus uninstall
uv tool uninstall olympusagents
```

El primer comando elimina únicamente los recursos globales de OpenCode administrados por Olympus que
no se hayan modificado. Ejecuta el segundo tras eliminar los recursos correctamente para quitar el
paquete CLI administrado por uv. La eliminación del paquete por sí sola no toca los recursos de OpenCode.
[Detalles de desinstalación (en inglés) →](docs/INSTALLATION.md)

<a id="guides"></a>

## 📚 Guías

La documentación técnica está en inglés.

- ⚡ [Instalación y desinstalación](docs/INSTALLATION.md)
- 🎯 [Flujos de trabajo](docs/WORKFLOWS.md)
- 🛠️ [Comandos y opciones](docs/INSTALLATION.md#olympus-cli)
- 🧩 [Compatibilidad con OpenCode](docs/HARNESS-CAPABILITIES.md)
- 🛡️ [Reporta un problema de seguridad](SECURITY.md)
- 🧑‍💻 [Desarrollo](docs/DEVELOPMENT.md) · [Hoja de ruta](docs/ROADMAP.md)
- 🌳 [Árboles de trabajo](docs/WORKTREES.md)
- 📦 [Versiones][releases] · [Cambios](CHANGELOG.md) · [Última][latest]
- 📖 [Índice de guías](docs/README.md) · [Licencia](LICENSE)

## 🔗 Menciones

- [XERJ Corpus Hub][xerj] — un catálogo de proyectos de código abierto que da más contexto a las herramientas de IA.

## ⚖️ Uso y responsabilidad

Los agentes pueden modificar archivos y ejecutar comandos según los permisos que les concedas.
Empieza en una rama de prueba, comprueba que los permisos correspondan a la tarea y revisa los cambios
propuestos antes de aplicarlos o integrarlos. Ejecuta las comprobaciones pertinentes y confirma los
resultados antes de confiar en ellos.

Olympus se proporciona «tal cual», sin garantías. Consulta la [licencia MIT](LICENSE) para conocer
los términos completos, incluida la limitación de responsabilidad.

[engram]: https://github.com/Gentleman-Programming/engram
[evo]: https://github.com/Edulynch/OpenCode-EvoSpec
[latest]: https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest
[releases]: https://github.com/Edulynch/OpenCode-OlympusAgents/releases
[xerj]: https://hub.xerj.org/corpus/edulynch--opencode-olympusagents
