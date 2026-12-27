# 🎛️ Elige un perfil para tu equipo

[🧩 Ver los seis agentes](../../README.ES.md#the-team) · [🌐 English](model-profiles.md)

Elige un equipo de seis agentes para OpenCode. Cada perfil fija el modelo y el
razonamiento de cada rol hasta que decidas cambiarlos. Todos conservan las mismas
responsabilidades y permisos. Atlas sigue en modo de solo lectura y sin delegación.

## Lite, Plus, Pro y Premium

La matriz usa **Luna** (`openai/gpt-6-luna`) y **Astra** (`openai/gpt-6.3-astra`).
Cada celda indica el modelo y el nivel de razonamiento.

| Rol | Lite | Plus | Pro | Premium |
| --- | --- | --- | --- | --- |
| Kael | Luna medium | Luna medium | Astra low | Astra low |
| Atlas | Astra low | Astra low | Astra low | Astra low |
| Kovan | Luna high | Luna high | Luna high | Astra medium |
| Veyra | Luna max | Astra low | Astra low | Astra low |
| Vera | Luna high | Luna high | Luna high | Astra low |
| Talos | Luna low | Astra low | Astra low | Astra low |

En el código actual, comprueba que `olympus profiles --help` incluya `lite`. Desde el
repositorio con Python 3.11+ puedes usar `python -B -m olympus` en lugar de `olympus`.
La terminal funciona sin Node.js. Los dos comandos siguientes son de solo lectura.

```sh
olympus profiles list
olympus profiles plus
```

Sustituye `plus` por `lite`, `pro` o `premium`. La vista previa muestra los seis
roles y cuáles cambiarían. También admite `--dry-run`. Puedes añadir `--json`
para obtener los datos en un script. Si el catálogo local no reconoce un modelo,
comprueba tu acceso antes de aplicar. Olympus conserva el identificador exacto.

Para poder volver a una configuración personalizada, guárdala primero en Studio
con **Crear perfil**. Aplica el perfil elegido con una sola operación global.

```sh
olympus profiles plus --execute
olympus profiles list
```

Abre una sesión nueva de Olympus. Las extensiones, el paralelismo y los ajustes
del proyecto se conservan. Los ajustes locales del proyecto tienen prioridad.
La lista identifica al equipo por sus seis asignaciones. Un cambio individual
puede hacer que aparezca como `Custom`. La CLI selecciona los cuatro perfiles
integrados. Gestiona las copias personales desde Studio.

La selección es manual. Olympus no cambia de equipo según la dificultad.
Consulta la [metodología de selección por rol](seleccion-de-modelos-por-rol.md)
para evaluar otras versiones.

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

<a id="premium-en-studio"></a>

## Perfiles de modelos en Studio

Elige **Lite**, **Plus**, **Pro** o **Premium** en la sección **Perfiles de modelos**.
Los cuatro excluyen Fast y Persistent. En Premium puedes ajustar solo el
razonamiento de cada agente. Usa **Duplicar**
para personalizar una copia. Si ya tenías una copia llamada, por ejemplo, Plus,
conserva su nombre y el perfil integrado aparece como **Plus (Olympus 1)**.
Actualizar el catálogo no cambia la matriz ni aplica un perfil.

<a id="terminal"></a>

## Otras plantillas en la terminal

Studio también mantiene dos plantillas. Si prefieres la terminal, elige una de
las opciones siguientes.

| Si quieres… | Elige |
| --- | --- |
| ⚡ Ahorrar tokens con Luna en tres roles | [Token Efficient](#efficient) · Studio |
| ⚖️ Combinar Astra, Sol, Terra y Luna | [Equilibrado](#balanced) · en pruebas |

> ⚠️ **Antes de cambiar**
>
> Ambos perfiles conservan las extensiones y los ajustes de orquestación.
>
> 💾 ¿Quieres recuperar tus ajustes después? Ejecuta `olympus config list --scope global` y guarda
> una copia del archivo de preferencias indicado, si existe.

<a id="efficient"></a>

## ⚡ Token Efficient

Elige Token Efficient en Studio para usar Sol High en Kael, Atlas y Talos y Luna Max en los demás roles.

### Restaurar valores predeterminados

El siguiente comando restaura los valores de la versión instalada. En el código actual se recupera **Plus**.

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

- 🧩 Revisa las asignaciones con `olympus agents list --scope global`.
- 🩺 Si ves `doctor: ok`, abre una sesión nueva de OpenCode.
- 🔧 Si el cambio quedó a medias, corrige el error y repite el bloque o [restaura los valores predeterminados](#restaurar-valores-predeterminados).
  Si la CLI indica una recuperación pendiente, sigue la [guía de instalación](../INSTALLATION.md) antes de continuar.

🧪 Los cuatro perfiles se comprobaron en Windows con una instalación desechable y
Studio en modo temporal. Las pruebas locales verifican las asignaciones y los
archivos de los agentes. El acceso al proveedor requiere una comprobación aparte.
