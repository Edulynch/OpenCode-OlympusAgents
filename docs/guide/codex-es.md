# 🧪 Prueba el adaptador de Codex

[🏛️ Inicio](../../README.ES.md#codex) · [🌐 English](codex.md) · [📋 Decisión de soporte][decision]

**Empieza en la terminal.** Desktop es opcional. Elige la ruta que necesites.

| Objetivo | Primer paso |
| --- | --- |
| 💬 Usar Codex como siempre | Ejecuta `codex` en la raíz. La sesión controla el acceso y las aprobaciones. |
| 🧭 Iniciar con Kael | [Elige la activación automática o la skill](#kael). |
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
Antes de abrir el hilo, Olympus comprueba que el entorno aislado de Windows (MXC) esté listo
y que Codex confirme acceso de solo lectura sin red. Verifica que Luna esté disponible, exige
permiso explícito para usar la cuota incluida y se detiene si hay créditos de pago disponibles.
El límite de cinco minutos no fija el consumo de tokens ni garantiza el coste.
Se validó [una tarea real](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/428) con Luna.

```powershell
py -3 -I -B $cli @job --run
```

Kael coordina. Todos los especialistas pueden consultar los mismos datos. Solo Kovan puede enviar
una propuesta. Las revisiones son orientativas. Olympus comprueba los archivos antes de
compartirlos, aceptar cambios y exportar el parche. Si reemplazas un archivo, aunque tenga
el mismo contenido, la tarea se detiene. En un repositorio Git, la revisión actual debe
estar disponible y mantenerse sin cambios. Si el repositorio es nuevo, haz el primer commit.

Antes de cada solicitud, Olympus verifica el agente, el turno, el entorno aislado y la
suscripción. Comprueba el espacio de trabajo de ChatGPT con los datos de la cuenta y de la cuota.
Si cambia, no puede identificarse o los datos se contradicen, la tarea se detiene.
Todos los agentes comparten una cola. Si falta un recibo, la cola se detiene.

### 🎛️ Compartir un presupuesto entre Kael y Kovan

Añade `--budget SOLICITUDES ENTRADA SALIDA` para limitar el equipo a Kael y Kovan.
Revisa los límites antes de añadir `--run`. Este ejemplo permite hasta ocho solicitudes
con umbrales de 90.000 tokens de entrada y 4.000 de salida.

```powershell
py -3 -I -B $cli @job --budget 8 90000 4000
```

El número de solicitudes es un máximo. La última respuesta puede superar cualquiera de los
umbrales de tokens. Cada ejecución lleva su propia cuenta. Si necesitas un límite absoluto
de tokens o de gasto, usa solo la vista previa.

Con `--json` puedes consultar el consumo en `usage` y comprobar `receipts_complete`.
Los límites opcionales aparecen en `budget`. Si falta el consumo o algún recibo, el total
es desconocido. Una sesión bloqueada termina sin exportar el parche. Si Kovan ya envió
una propuesta, `proposal_receipt` conserva su huella SHA-256. La huella solo identifica
la propuesta. Para aplicar los cambios necesitas el parche revisado.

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
| Codex CLI global | Instrucciones personales y cinco agentes. Codex en la nube queda fuera de la prueba. |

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

## 🧭 Elige cómo iniciar Kael

💬 **Adaptativo · Kael global.** Si pegas una función y pides una corrección sencilla de bajo
riesgo, Kael puede sugerir un diff en el chat. Debe indicar que no lo ha verificado. Para cambios
en varios archivos, trabajo sensible o tareas que requieran pruebas, la guía le pide delegar en
Kovan. Si no puede hacerlo, debe explicar el bloqueo. El perfil global no aplica cambios.

🔒 **Estricto · propuesta de Kovan.** [Pide un parche](#work) con `--file` o `--new`.
Olympus solo exporta el parche si verifica que Kovan lo entregó para esa tarea. El resumen de
Kael no sustituye al parche. Tú decides si lo aplicas. Usar solo `--context` permite consultas.

🔎 Ejecuta `olympus codex doctor --global --json` y busca `"delegation_policy": "adaptive"`.
Si tienes una versión anterior, [revisa la actualización](#update) antes de continuar.
El perfil de proyecto y la skill explícita mantienen la delegación de código a Kovan.

🧪 **La activación global requiere OlympusAgents v0.21.0 o posterior.** Usa `olympus version`.
La v0.21.0 es anterior al modo adaptativo. Comprueba la política con `doctor` como se indica arriba.
Cierra Codex y abre PowerShell en la raíz de un repositorio Git de confianza.
Guarda una copia de tus instrucciones. Estas tres opciones funcionan sin crear `host.toml` a mano.

🔎 Elige **una** opción. Revisa las rutas antes de usar el comando con `--execute`.
Las tres incluyen cinco especialistas. La activación automática añade un bloque que puedes
retirar de `AGENTS.md`. Mantén tus instrucciones fuera del bloque. Se conservan tu modelo,
los permisos y el aislamiento de Codex.

### 📁 Automáticamente en este proyecto

```powershell
olympus codex install --default
olympus codex install --default --execute
olympus codex doctor --json
```

### 🌍 Automáticamente en todos tus proyectos

Comprueba que `CODEX_HOME` apunta a tu directorio personal de Codex. Si no está definido,
Olympus usa el directorio existente `~/.codex`. Las instrucciones de cada proyecto siguen vigentes.

```powershell
olympus codex install --global --default
olympus codex install --global --default --execute
olympus codex doctor --global --json
```

💬 Con cualquiera de las dos opciones automáticas, abre una sesión nueva con `codex` en la raíz
del proyecto. Pregunta «¿Qué trabajo queda pendiente?» sin escribir prefijos ni elegir un perfil.
Kael coordina el trabajo. Para solicitar un parche aislado, usa [Codex work](#work).

### 🧩 Solo cuando lo pidas

```powershell
olympus codex install --kael-skill
olympus codex install --kael-skill --execute
olympus codex doctor --json
```

Esta opción conserva intacto tu `AGENTS.md`. Abre `codex` y escribe `$kael` antes de tu solicitud.

### 🧬 Conecta EvoSpec Direct en cada proyecto

🧬 **Para retomar tareas con EvoSpec Direct**, usa [EvoSpec][evo] v0.19.0 o posterior.
Puedes conectar Direct antes o después de instalar Kael. Si ya usas MCP, revisa primero
la guía de EvoSpec. La instalación de Kael nunca cambia el modo de integración.

```powershell
evospec integrate codex --direct --dry-run
evospec integrate codex --direct
evospec doctor
```

Repite el **diagnóstico de Olympus** de la opción elegida en ese mismo proyecto.
Incluso con Kael global, cada proyecto necesita su propia integración de Direct.

✅ Busca `Codex readiness: READY (Direct, experimental)`, `matches_source: true` y
`evospec_direct.handoff: native_thread`. Sin Direct puedes seguir usando Kael.
El diagnóstico comprueba archivos locales. La sesión comprueba permisos, modelos y skills
cuando los necesita. El piloto de seis roles permanece bloqueado.

💬 Prueba esta petición en una sesión nueva. Añade `$kael` al inicio solo si elegiste la skill.
Enviar la solicitud consume cuota.

```text
Retoma la funcionalidad activa con EvoSpec Direct. Resume qué falta y propón un plan sin escribir.
```

Codex consulta Direct en el hilo principal y entrega el contexto a Kael. Para guardar avances
ordinarios, pide el cambio expresamente. El hilo debe tener permisos y la revisión vigente.
Las decisiones protegidas quedan pendientes. Los especialistas siguen sin terminal.

🧰 Fuera de una raíz reconocida usa `--target` con una ruta absoluta. El perfil clásico que crea
`AGENTS.md` y la evaluación avanzada mantienen [sus comprobaciones de entorno][host].
Los ejemplos siguientes suponen que estás en la raíz del proyecto.

## 🔌 Consulta las integraciones

[Engram][engram] y [EvoSpec][evo] son opcionales. Consulta su estado inicial sin conectarte a ellos.

```powershell
olympus codex integrations --json
```

`integrations` indica si aportaste [datos revisados][snapshots]. `absent` significa que faltan.
Consulta aparte `evospec_direct.installation`. El valor `files_match` indica que la skill local
coincide con su manifiesto. `doctor` permite comparar [rutas y observaciones][snapshots].
Sin evidencia verás `unknown`. Ambos comandos funcionan sin ejecutar EvoSpec, iniciar un modelo
ni comprobar permisos en vivo.

<a id="update"></a>

## 🔄 Actualiza o vuelve atrás

Con la CLI actual, revisa `olympus codex update` y aplica con `olympus codex update --execute`.
Para Kael global, usa `olympus codex update --global` y luego `olympus codex update --global --execute`.
En los ejemplos avanzados, reemplaza `@target` por `--global` para la instalación global.
Verifícala con `doctor --global --json`.

Conserva intacta la copia original. Prepara otra copia de confianza con plantillas de Codex
actualizadas. Sustituye `../olympus-next` por su ruta. Revisa los archivos antes de cada `--execute`.

```powershell
$old = (Resolve-Path "../olympus-previous").Path
$new = (Resolve-Path "../olympus-next").Path
$target = @("--target", (Get-Location).Path)
olympus --source "$new" codex update @target
olympus --source "$new" codex update @target --execute
```

Si hubo cambios, Olympus conserva las huellas de una versión anterior. Para recuperarla, usa la
copia original exacta y los mismos datos de entorno. La reversión consume ese historial.
Omite este paso si la actualización no cambió archivos.

```powershell
olympus --source "$old" codex rollback @target
olympus --source "$old" codex rollback @target --execute
olympus --source "$old" codex doctor --json
```

## 🧹 Quita el perfil

Antes de cambiar de modo, quita la instalación anterior. Para un proyecto o una skill, usa

```powershell
olympus codex uninstall
olympus codex uninstall --execute
```

🌍 Para retirar Kael global, usa

```powershell
olympus codex uninstall --global
olympus codex uninstall --global --execute
```

Olympus retira su bloque intacto, sus archivos y las carpetas vacías que creó.
Tus demás instrucciones y EvoSpec se conservan. Reinicia Codex al terminar.

## 🩺 Solución de problemas

| Síntoma | Cómo seguir |
| --- | --- |
| No reconoce `codex` | Ejecuta los comandos desde esta copia del repositorio. |
| Hay dos perfiles de Olympus | Quita el perfil anterior en su ámbito antes de cambiar de modo. |
| Otra guía tiene prioridad | Revisa `AGENTS.override.md`. Usa la skill del proyecto para conservarla. |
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
