# 🧪 Prueba el adaptador de Codex

[🏛️ Inicio](../../README.ES.md#codex) · [🌐 English](codex.md) · [📋 Decisión de soporte][decision]

**Empieza con una tarea pequeña que puedas revisar.** Usa `codex work` en un proyecto existente.
Elige qué archivos compartir y recibe una propuesta en formato de parche de Git. Tu código y tu
configuración se conservan. OpenCode mantiene su soporte. Falta validar los seis roles con IA real.

<a id="work"></a>

## 🛠️ Trabaja con tu código

Desde esta copia del repositorio, usa PowerShell 7, Python 3.11 o superior y Git. La vista previa
funciona sin cuenta. Para la demo y las tareas necesitas la compilación probada de Codex CLI 0.179.0
para Windows x64 en el `PATH`. Si el ejecutable es distinto, el flujo se detiene antes de iniciar sesión.

### 🧪 Prueba la demo sin consumir cuota

```powershell
$spec = "specs/009-shared-olympus-core-for-opencode-and-codex"
py -3 -I -B "$spec/work_demo_410.py"
```

El cliente real conversa con un proveedor local de respuestas simuladas. La demo aplica un parche
conocido a una copia temporal. Una prueba de facturación falla al inicio y dos pasan al final.
No requiere cuenta ni usa tu perfil personal.

### 🔎 Elige los archivos y revisa el alcance

```powershell
$cli = (Resolve-Path ./scripts/olympus_cli.py).Path
$project = (Get-Location).Path
$job = @("codex", "work", "--target", $project, "--context", "olympus/project_version.py",
         "--new", "tests/harness-core/test_version_cases.py",
         "--task", "Agrega pruebas con unittest para versiones inválidas con ceros iniciales.")
py -3 -I -B $cli @job
```

Cambia `$project`, las rutas y la tarea para usar tu repositorio. Puedes repetir cada opción.

| Opción | Qué puede hacer el equipo |
| --- | --- |
| 📖 `--context` | Leer un archivo. Usa solo esta opción para consultas o revisiones. |
| ✏️ `--file` | Proponer cambios en un archivo existente. |
| ➕ `--new` | Proponer un archivo en una ruta que aún no existe. |

Elige hasta 24 archivos de texto UTF-8 con saltos de línea uniformes y 128 KiB en total.
Usa rutas locales relativas. Se excluyen archivos ocultos, enlaces y nombres comunes de credenciales.
Comprueba que el contenido esté libre de secretos. Puedes incluir las reglas del proyecto como contexto.

### 🔐 Inicia una tarea cuando estés listo

**Estos pasos usan una cuenta real.** El inicio de sesión de Codex abre el navegador y guarda
una sesión separada en `%LOCALAPPDATA%\OlympusAgents\codex-work`. Inicia sesión una sola vez.
Mantén esa carpeta privada. Se conservan tu perfil habitual de Codex, OpenCode, Engram y EvoSpec.

```powershell
py -3 -I -B $cli codex login --execute
```

`--run` comparte el pedido y los archivos elegidos con Codex. Consume cuota de ChatGPT.
El cliente comprueba que tengas Luna y cuota disponible en la suscripción, sin créditos extra.
El límite de cinco minutos no fija el consumo de tokens ni garantiza el coste.
Aún falta validar esta ruta con inferencia real.

```powershell
py -3 -I -B $cli @job --run
```

Kael coordina. Todos los especialistas pueden consultar los mismos datos. Solo Kovan puede enviar
una propuesta. Las revisiones son orientativas. Si cambias algún archivo seleccionado durante
la tarea, Olympus descarta el parche.

### ✅ Revisa y aplica

Desde la raíz de tu proyecto, usa los comandos exactos de PowerShell que muestra Olympus.
Lee el parche, comprueba que Git pueda aplicarlo y decide si lo aceptas. Ejecuta las pruebas
del proyecto y elimina el parche temporal al terminar. Puede contener código privado.

Para cerrar la sesión separada, ejecuta

```powershell
py -3 -I -B $cli codex logout --execute
```

Las secciones siguientes explican la vista previa de Studio y la instalación en un proyecto
temporal. Ambas son opcionales para usar `codex work`.

## 🧭 Elige tu entorno

| Entorno | Qué puedes comprobar |
| --- | --- |
| OpenCode V2 | El [equipo con soporte](../HARNESS-CAPABILITIES.md), los perfiles y las extensiones |
| Studio Web | Cambiar de plataforma y revisar archivos en un proyecto temporal |
| Codex CLI 0.179.0 en Windows | Propuestas, perfiles y [resultados parciales del piloto][pilot] |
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
| Hay archivos al instalar | Usa `work` o elige una carpeta vacía para la instalación. |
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
