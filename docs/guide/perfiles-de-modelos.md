# 🎛️ Elige un perfil para tu equipo

[🧩 Ver los seis agentes](../../README.ES.md#the-team) · [🌐 English](model-profiles.md)

Antes de cambiar el equipo, puedes [comparar modelos y razonamiento por rol](seleccion-de-modelos-por-rol.md).

## 🌐 Olympus Studio Web

🧰 Necesitas Python 3.11+, Node.js 24+ y npm. Comprueba que `olympus profiles --help` incluya `--web`.
Desde este repositorio puedes sustituir `olympus` por `python -m olympus`.
Studio prepara React en tu equipo. Si faltan dependencias, npm las descarga en una carpeta temporal.

🧪 **Prueba primero.** Usa el catálogo incluido para guardar, aplicar y restaurar perfiles temporales.
Al cerrar el servidor se descartan. Tu equipo instalado queda intacto.

```sh
olympus profiles --sandbox
```

🌍 **Usa tu equipo global.** Necesitas Olympus y OpenCode en el PATH. Guardar un perfil modifica tu
biblioteca. Revisa los cambios y confirma **Aplicar al equipo** para cambiar las asignaciones activas.
La vista web consulta las actualizaciones disponibles, pero no las instala.

```sh
olympus profiles
```

🔒 El navegador se abre en un puerto aleatorio de tu equipo. Añade `--no-browser` para ver el enlace
privado en la terminal. No lo compartas. Pulsa **Cerrar sesión web** o Ctrl+C para detener el servidor.
Si solo cierras la pestaña, el servidor se detiene a los 30 minutos de la última solicitud.

<a id="codex-studio"></a>

## 🔀 Cambia de plataforma en Studio

🧪 Desde el repositorio, ejecuta `python -B -m olympus profiles --web --sandbox`. Elige **Codex**
en la barra lateral. Consulta los comandos y los límites en la [guía de Codex](codex-es.md).
El proyecto temporal usa datos simulados. Vuelve a **OpenCode** para retomar tu borrador.
La biblioteca global y sus extensiones se mantienen separadas.

🌙 **Codex Experimental** tiene un perfil fijo. Kael hereda el modelo y el esfuerzo de la sesión.
Los cinco especialistas usan GPT-6 Luna. No se admiten modelos personalizados, copias ni ejecución real.
Sin un proyecto vinculado, la vista normal de Codex es de solo lectura.

📂 Para gestionar archivos, usa un proyecto desechable existente y revisa el
[archivo de entorno](../HARNESSES.md#preview-the-experimental-codex-team-offline).
Sustituye las rutas del ejemplo. Usa el repositorio si tu versión instalada aún no incluye estas opciones.

```sh
python -B -m olympus profiles --web --codex-target "D:/staging/demo" --codex-host "./host.toml"
```

🔍 Revisa la ruta y los archivos antes de confirmar. **Quitar perfil** deshace la primera instalación.
Para revertir una actualización, inicia Studio con `--codex-previous` y la ruta absoluta de una copia
de confianza de la versión anterior. Si hay conflictos, recarga y revisa de nuevo.
Consulta los [límites de recuperación](../HARNESSES.md#reversible-codex-project-cli).

🔌 Agrega `--codex-evidence ./evidence.toml --codex-candidate demo-01` para mostrar las fuentes de
[evidencia sin conexión](../HARNESSES.md#optional-codex-evidence-from-engram-and-evospec).
Studio no muestra su contenido. Las conexiones en vivo permanecen deshabilitadas.

## 🌙 Apariencia y perfiles

🌓 Desde v0.19.1, Studio se abre en el navegador de forma predeterminada. `--web` sigue disponible.

🌐 Studio usa el primer idioma compatible de tu navegador. Si ninguno coincide, usa inglés.
Elige **EN** o **ES** en el encabezado. Los nombres de perfiles, modelos y notas de versión se conservan.

🎨 Elige **Sistema**, **Claro** u **Oscuro**. Puedes cambiar de idioma y de tema sin perder tus cambios.
Al recargar se conservan ambas preferencias. Un puerto nuevo usa el idioma del navegador y el tema del sistema.

1. 💾 Usa **Crear perfil** para guardar tu equipo global o **Duplicar** para copiar una plantilla.
   **Guardar cambios** modifica tu copia. El menú **…** permite renombrarla o eliminarla.
2. 🔍 **Revisar y aplicar** muestra las diferencias. Confirma para cambiar los seis agentes.
   **Restaurar** recupera el equipo anterior durante esta sesión. Abre una sesión nueva de OpenCode.

Studio guarda los perfiles en `profiles.json` junto a tus preferencias globales.
Al aplicar un perfil se fijan los modelos y variantes. Los ajustes de cada proyecto tienen prioridad.
Studio consulta las versiones en GitHub y los modelos en OpenCode sin enviar mensajes a los modelos.

## Premium en Studio

Abre `olympus profiles --web` y selecciona **Premium**. Esta plantilla usa
GPT-6.3 Astra en los seis roles. Solo cambia el razonamiento por agente.
Kael y Vera usan High, Atlas y Talos XHigh, Kovan Medium y Veyra Low.
Puedes ajustar esos esfuerzos y usar **Revisar y aplicar**. Una copia
guardada es un perfil personal editable.

La versión se fija en cada entrega para evitar cambios inesperados al
actualizar el catálogo. Verifica el acceso antes de aplicar. Si ya guardaste
un perfil llamado Premium, la plantilla aparece con un sufijo de Olympus.
La plantilla es experimental y no modifica el equipo predeterminado.

<a id="terminal"></a>

## ⌨️ Terminal

¿Ya tienes [Olympus instalado](../../README.ES.md#fast-install)? Elige **un solo perfil** y copia su
bloque en la terminal.

| Si quieres… | Elige |
| --- | --- |
| ⚡ Ahorrar tokens con Luna en tres roles | [Token Efficient](#efficient) · predeterminado |
| ⚖️ Combinar Astra, Sol, Terra y Luna | [Equilibrado](#balanced) · en pruebas |

> ⚠️ **Antes de cambiar**
>
> Ambos perfiles conservan las extensiones y los ajustes de orquestación.
>
> 💾 ¿Quieres recuperar tus ajustes después? Ejecuta `olympus config list --scope global` y guarda
> una copia del archivo de preferencias indicado, si existe.

<a id="efficient"></a>

## ⚡ Token Efficient

Vuelve a los modelos de la versión instalada con un solo comando. En Olympus v0.18.2, Kovan, Vera y Veyra usan Luna.

⚠️ Este comando elimina todos los ajustes globales personalizados de modelo y esfuerzo, incluso los inactivos.

```sh
olympus config reset --models --scope global
```

[✅ Comprueba el cambio](#verify)

<a id="balanced"></a>

## ⚖️ Equilibrado

Necesitas acceso a los cuatro modelos. Este perfil puede consumir más tokens.

📋 Ejecuta los 12 comandos en orden. Cada par configura el esfuerzo y el modelo de un agente sin
restablecer las demás preferencias. Si un comando falla, detente.

```sh
olympus kael set-effort medium --scope global
olympus kael set-model openai/gpt-6.3-astra --scope global
olympus atlas set-effort medium --scope global
olympus atlas set-model openai/gpt-6.2-sol --scope global
olympus veyra set-effort low --scope global
olympus veyra set-model openai/gpt-6-luna --scope global
olympus kovan set-effort medium --scope global
olympus kovan set-model openai/gpt-6.1-terra --scope global
olympus vera set-effort high --scope global
olympus vera set-model openai/gpt-6.2-sol --scope global
olympus talos set-effort medium --scope global
olympus talos set-model openai/gpt-6.1-terra --scope global
```

<a id="verify"></a>

## ✅ Comprueba el cambio

```sh
olympus config list --scope global
olympus doctor --scope global
```

- 🧩 Compara los seis modelos y sus niveles de esfuerzo con la [tabla del equipo](../../README.ES.md#the-team).
- 🩺 Si ves `doctor: ok`, abre una sesión nueva de OpenCode.
- 🔧 Si el cambio quedó a medias, corrige el error y repite el bloque o [vuelve a Token Efficient](#efficient).
  Si la CLI indica una recuperación pendiente, sigue la [guía de instalación](../INSTALLATION.md) antes de continuar.

🧪 Cambio de perfiles verificado en Windows con PowerShell 7, Olympus v0.18.2 y OpenCode v2.5.1.
La comprobación local no valida el acceso a los modelos.
