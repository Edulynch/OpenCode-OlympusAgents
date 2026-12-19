# 🧪 Prueba el adaptador de Codex

[🏛️ Inicio](../../README.ES.md#codex) · [🌐 English](codex.md) · [📋 Decisión de soporte][decision]

**Sigue usando OpenCode para el trabajo diario.** Esta vista previa permite revisar el equipo,
gestionar archivos del proyecto y deshacer cambios. La ejecución real de los seis roles sigue bloqueada.

## 🧭 Elige tu entorno

| Entorno | Qué puedes comprobar |
| --- | --- |
| OpenCode V2 | El [equipo con soporte](../HARNESS-CAPABILITIES.md), los perfiles y las extensiones |
| Studio Web | Cambiar de plataforma y revisar archivos en un proyecto temporal |
| Codex CLI 0.179.0 en Windows | Gestión experimental de archivos y [resultados parciales del piloto][pilot] |
| Codex Desktop en Windows | Sin validación independiente |
| CLI de Linux o WSL | Falta validar la ejecución del equipo en ambos entornos |
| Codex en la nube o global | Fuera del alcance de esta prueba |

🛡️ En Windows no pudimos confirmar que cada especialista recibiera un encargo neutral. El cliente
marca el mensaje inicial como cifrado. Verificar archivos no demuestra qué vieron o pudieron hacer
los agentes. Consulta los [límites del piloto][pilot] y la [matriz de permisos][permissions].

## 🌐 Empieza con Studio Web

Desde esta copia del repositorio, usa Python 3.11+, Node.js 24+ y npm. La primera vez, npm puede
descargar las dependencias web. Elige **Codex** en la barra lateral y pulsa **Revisar cambios**.

```powershell
python -B -m olympus profiles --web --sandbox
```

Vuelve a **OpenCode** para retomar tu borrador. **Cerrar sesión web** descarta el entorno temporal.
La [guía de Studio](perfiles-de-modelos.md#codex-studio) explica los temas, el idioma y los proyectos.

## 🧩 Conoce al equipo

El perfil de Codex es fijo. Conservas tus modelos, extensiones y límites de paralelismo de OpenCode.
Kael hereda el modelo de la sesión de Codex. En las pruebas aisladas también usó Luna.

| Agente | Rol | Modelo | Razonamiento |
| --- | --- | --- | --- |
| 🧭 Kael | Único orquestador | El de la sesión | Heredado |
| 🗺️ Atlas | Asesor de planificación | `gpt-6-luna` | `medium` |
| 🔎 Veyra | Exploradora | `gpt-6-luna` | `low` |
| 💻 Kovan | Desarrollador | `gpt-6-luna` | `medium` |
| ⚖️ Vera | Revisora independiente | `gpt-6-luna` | `high` |
| 🛡️ Talos | Centinela de seguridad | `gpt-6-luna` | `high` |

🔒 El editor aislado de Kovan solo aplica un cambio de prueba autorizado en el laboratorio de Windows.
El perfil del proyecto no incluye ese editor. Si falta el modelo o el nivel de razonamiento es
incompatible, la vista previa se detiene.

## 📁 Prepara un proyecto separado

Probamos estos pasos en Windows con PowerShell 7 y Python 3.13.
Empieza desde una copia de confianza del repositorio que incluya `olympus codex`.
Mantén abierta la terminal. Los ejemplos usan el código fuente y funcionan antes de publicar
una versión. No necesitas instalar la CLI.

1. Conserva OpenCode, los archivos anteriores de Codex y tus ajustes personales.
2. Cierra el cliente del proyecto. Crea una carpeta temporal con datos de entorno **simulados**.
3. Revisa la vista previa. Los datos del ejemplo no comprueban el acceso a tu cuenta.

```powershell
$lab = Join-Path ([IO.Path]::GetTempPath()) ("olympus-" + [guid]::NewGuid())
$project = Join-Path $lab "demo"
$hostFile = Join-Path $lab "host.toml"
New-Item -ItemType Directory -Path $project | Out-Null
@'
trusted_root = true
discovery = true
launch_dir = "."
project_doc_max_bytes = 32768

[models]
gpt-6-luna = ["low", "medium", "high"]
'@ | Set-Content -LiteralPath $hostFile -Encoding utf8NoBOM
python -B -m olympus codex install --target "$project" --host "$hostFile"
```

Busca `AGENTS.md`, cinco archivos TOML en `.codex/agents/` y el registro de propiedad
`.olympus-codex.json`. Continúa solo si la vista previa apunta a la carpeta nueva.

```powershell
python -B -m olympus codex install --target "$project" --host "$hostFile" --execute
python -B -m olympus codex profiles --target "$project"
python -B -m olympus codex doctor --target "$project" --host "$hostFile" --json
```

✅ Debes ver seis archivos gestionados, `matches_source: true` y `pilot: blocked`. La CLI compara
los archivos con los datos que proporcionaste. La activación, los permisos y la cuenta quedan
sin verificar.

Abre el mismo proyecto en Studio para revisarlo. Cierra la sesión antes de volver a usar la CLI.

```powershell
python -B -m olympus profiles --web --codex-target "$project" --codex-host "$hostFile"
```

## 🔌 Consulta las integraciones

[Engram][engram] y [EvoSpec][evo] son opcionales. Consulta su estado inicial sin conectarte a ellos.

```powershell
python -B -m olympus codex integrations --target "$project" --json
```

Ambas fuentes deberían aparecer como ausentes. Puedes aportar [datos revisados][snapshots] de una
o ambas. El acceso en vivo a la memoria, los cambios de flujo, los servidores MCP heredados y las
aprobaciones automáticas están deshabilitados.

## 🔄 Actualiza o vuelve atrás

Conserva intacta la copia original. Prepara otra copia de confianza con plantillas de Codex
actualizadas. Sustituye `../olympus-next` por su ruta. Revisa los archivos antes de cada `--execute`.

```powershell
$old = (Get-Location).Path
$new = (Resolve-Path "../olympus-next").Path
$target = @("--target", $project, "--host", $hostFile)
python -B -m olympus --source "$new" codex update @target
python -B -m olympus --source "$new" codex update @target --execute
```

Si hubo cambios, Olympus conserva las huellas de una versión anterior. Para recuperarla, usa la
copia original exacta y los mismos datos de entorno. La reversión consume ese historial.
Omite este paso si la actualización no cambió archivos.

```powershell
python -B -m olympus --source "$old" codex rollback @target
python -B -m olympus --source "$old" codex rollback @target --execute
python -B -m olympus codex doctor --target "$project" --host "$hostFile" --json
```

## 🧹 Quita el perfil

Para deshacer la primera instalación o volver a OpenCode, revisa la eliminación y confirma la ruta.

```powershell
python -B -m olympus codex uninstall --target "$project"
python -B -m olympus codex uninstall --target "$project" --execute
```

Olympus elimina únicamente los archivos gestionados intactos y las carpetas vacías que creó.
Conservas la carpeta temporal y el archivo de entorno externo. No necesitas desinstalar nada global.

## 🩺 Solución de problemas

| Síntoma | Cómo seguir |
| --- | --- |
| No reconoce `codex` | Ejecuta los comandos desde esta copia del repositorio. |
| Ya hay instrucciones, agentes o ajustes | Conserva tus archivos y elige un proyecto vacío. |
| Falta espacio para instrucciones o el modelo | Revisa [los datos de entorno][host]. |
| Hay cambios manuales o un bloqueo | Compara con tu respaldo y consulta la [recuperación][recovery]. |
| El diagnóstico pasa y el piloto sigue bloqueado | Es normal. Consulta los [límites][pilot]. |

Los enlaces técnicos de referencia están en inglés.

[engram]: https://github.com/Gentleman-Programming/engram
[evo]: https://github.com/Edulynch/OpenCode-EvoSpec
[host]: ../HARNESSES.md#preview-the-experimental-codex-team-offline
[recovery]: ../HARNESSES.md#reversible-codex-project-cli
[snapshots]: ../HARNESSES.md#optional-codex-evidence-from-engram-and-evospec
[permissions]: ../HARNESSES.md#experimental-isolation-and-pilot-gates
[pilot]: ../../specs/009-shared-olympus-core-for-opencode-and-codex/l3-runbook-410.md#native-input-evidence-gate
[decision]: ../../specs/009-shared-olympus-core-for-opencode-and-codex/support-412.md
