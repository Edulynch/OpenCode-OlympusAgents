# 🧪 Prueba el adaptador de Codex

[🏛️ Inicio](../../README.ES.md#codex) · [🌐 English](codex.md) · [📋 Decisión de soporte][decision]

**Empieza en la terminal.** Desktop es opcional. Elige la ruta que necesites.

| Objetivo | Primer paso |
| --- | --- |
| 💬 Usar Codex como siempre | Ejecuta `codex` en la raíz. La sesión controla el acceso y las aprobaciones. |
| 🧭 Añadir Kael al proyecto | [Revisa el perfil sin conexión](#kael) con `olympus codex install`. |
| 🛠️ Pedir un parche de Git | [Elige los archivos](#work) con `olympus codex work`. |

Solo la última ruta usa el entorno aislado de propuestas. OpenCode mantiene su soporte.
Falta validar la ejecución de los seis roles en Codex con IA real.

🔎 [Evalúa una solicitud nativa](../HARNESSES.md#assess-one-native-task-offline) con
`olympus codex assess`. Revisa un parche local o comprueba el rol, la tarea, la ruta y los
permisos declarados. Esta comprobación sin conexión nunca autoriza una escritura.

🧪 [Consulta la prueba sin inferencia con y sin EvoSpec Direct][offline-workflow].

[offline-workflow]: ../../specs/009-shared-olympus-core-for-opencode-and-codex/qualification-427.md

<a id="work"></a>

## 🛠️ Trabaja con tu código

Desde esta copia del repositorio, usa PowerShell 7, Python 3.11 o superior y Git. La vista previa
funciona sin cuenta. Para la demo y las tareas necesitas la compilación probada de Codex CLI 0.179.0
para Windows x64 en el `PATH`. Si el ejecutable es distinto, el flujo se detiene antes de iniciar sesión.

Con la CLI instalada, usa `olympus` en lugar de `py -3 -I -B $cli`. La demo requiere el repositorio.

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
Se validó [una tarea real](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/428) con Luna.

```powershell
py -3 -I -B $cli @job --run
```

Kael coordina. Todos los especialistas pueden consultar los mismos datos. Solo Kovan puede enviar
una propuesta. Las revisiones son orientativas. Si cambias algún archivo seleccionado durante
la tarea, Olympus descarta el parche.

### 🎛️ Compartir un presupuesto entre Kael y Kovan

Añade `--budget SOLICITUDES ENTRADA SALIDA` para limitar el equipo a Kael y Kovan.
Revisa los límites antes de añadir `--run`. Este ejemplo permite hasta ocho solicitudes
con umbrales de 90.000 tokens de entrada y 4.000 de salida.

```powershell
py -3 -I -B $cli @job --budget 8 90000 4000
```

El cliente espera el recibo de consumo anterior antes de admitir otra solicitud.
La última respuesta puede superar un umbral de tokens. Una solicitud bloqueada termina la sesión
sin exportar el parche. Estos controles solo se aplican a la sesión y no fijan un límite de facturación.
Usa `--json` para consultar `budget`, el consumo registrado en `usage` y `receipts_complete`.
Si falta el consumo, se desconoce cuánto se usó.

### ✅ Revisa y aplica

Desde la raíz de tu proyecto, usa los comandos exactos de PowerShell que muestra Olympus.
Lee el parche, comprueba que Git pueda aplicarlo y decide si lo aceptas. Ejecuta las pruebas
del proyecto y elimina el parche temporal al terminar. Puede contener código privado.

Para cerrar la sesión separada, ejecuta

```powershell
py -3 -I -B $cli codex logout --execute
```

El perfil del proyecto y la vista previa de Studio son opcionales para `olympus codex work`.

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

<a id="kael"></a>

## 📁 Prepara el perfil del proyecto

Probamos la skill en Windows con PowerShell 7, Python 3.11 y Codex CLI 0.179.0.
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
```

### 🧭 Añade Kael sin reemplazar las instrucciones locales

Para la primera prueba, conserva la carpeta temporal. Si ya tienes un repositorio, ajusta
`$project = (Resolve-Path "../my-project").Path` a su raíz de confianza, fuera de esta copia.
Sustituye los datos simulados por [tus comprobaciones][host]. Guarda un respaldo y cierra Codex.

```powershell
$setup = @("codex", "install", "--target", $project, "--host", $hostFile, "--kael-skill")
python -B -m olympus @setup
```

Revisa las ocho rutas. Verás `SKILL.md` y `agents/openai.yaml` en `.agents/skills/kael/`,
cinco especialistas en `.codex/agents/` y `.olympus-codex.json`. Se conservan tus guías, ajustes,
EvoSpec Direct y agentes personalizados. Resuelve los [conflictos][recovery] antes de continuar.

💡 Para usar el perfil original en una carpeta vacía, omite `--kael-skill` en `$setup` y repite
la vista previa. Ese modo crea `AGENTS.md` en lugar de la skill y su política. Elige un solo modo.

```powershell
python -B -m olympus @setup --execute
python -B -m olympus codex profiles --target "$project"
python -B -m olympus codex doctor --target "$project" --host "$hostFile" --json
```

✅ Busca `entrypoint: explicit_skill`, siete archivos gestionados, `matches_source: true` y
`pilot: blocked`. El perfil original muestra `project_guide` y seis archivos. Los siguientes comandos
leen el modo del registro de propiedad. Ambos perfiles mantienen los permisos de los especialistas.

💬 Abre una sesión nueva con `codex` en la raíz y escribe `$kael` para elegir la skill.
Comprueba que pertenezca al proyecto. Si falta o hay duplicados, detente. Verla en la lista
solo confirma que Codex la encontró. Enviar una solicitud puede consumir cuota.

Abre el mismo proyecto en Studio para revisarlo. Cierra la sesión antes de volver a usar la CLI.

```powershell
python -B -m olympus profiles --web --codex-target "$project" --codex-host "$hostFile"
```

## 🔌 Consulta las integraciones

[Engram][engram] y [EvoSpec][evo] son opcionales. Consulta su estado inicial sin conectarte a ellos.

```powershell
python -B -m olympus codex integrations --target "$project" --json
```

`integrations` indica si aportaste [datos revisados][snapshots]. `absent` significa que faltan.
Consulta aparte `evospec_direct.installation`. El valor `files_match` indica que la skill local
coincide con su manifiesto. `doctor` permite comparar [rutas y observaciones][snapshots].
Sin evidencia verás `unknown`. Ambos comandos funcionan sin ejecutar EvoSpec, iniciar un modelo
ni comprobar permisos en vivo.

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
| Hay archivos al instalar | Revisa los conflictos con `install --kael-skill`. |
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
