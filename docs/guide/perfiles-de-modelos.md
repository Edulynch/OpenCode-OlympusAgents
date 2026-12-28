# 🎛️ Elige un perfil para tu equipo

[🧩 Ver los seis agentes](../../README.ES.md#the-team) · [🌐 English](model-profiles.md)

Elige un equipo de seis agentes para OpenCode. Cada perfil fija el modelo y el
razonamiento de cada rol hasta que decidas cambiarlos. Todos conservan las mismas
responsabilidades y permisos. Atlas sigue en modo de solo lectura y sin delegación.

## Lite, Plus, Pro, Premium y Ultra

**Plus** es el perfil predeterminado. La matriz usa **Luna** (`openai/gpt-6-luna`),
**Sol** (`openai/gpt-6.2-sol`) y **Astra** (`openai/gpt-6.3-astra`).
Cada celda indica el modelo y el esfuerzo de razonamiento.

| Rol | Lite | Plus | Pro | Premium | Ultra |
| --- | --- | --- | --- | --- | --- |
| Kael | Luna medium | Sol medium | Sol medium | Astra medium | Astra medium |
| Atlas | Luna xhigh | Sol high | Astra high | Astra xhigh | Astra xhigh |
| Kovan | Luna medium | Luna medium | Luna medium | Sol medium | Astra medium |
| Veyra | Luna low | Luna low | Luna low | Sol low | Astra low |
| Vera | Luna high | Luna high | Sol high | Sol xhigh | Astra high |
| Talos | Luna high | Luna high | Luna high | Sol high | Astra high |

En el código actual, comprueba que `olympus profiles --help` incluya `ultra`. Desde el
repositorio con Python 3.11+ puedes usar `python -B -m olympus` en lugar de `olympus`.
La terminal funciona sin Node.js. Los dos comandos siguientes son de solo lectura.

```sh
olympus profiles list
olympus profiles plus
```

Sustituye `plus` por `lite`, `pro`, `premium` o `ultra`. La vista previa muestra los seis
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
puede hacer que aparezca como `Custom`. La CLI permite seleccionar perfiles oficiales y personales.

La selección es manual. Olympus no cambia de equipo según la dificultad.
Consulta la [metodología de selección por rol](seleccion-de-modelos-por-rol.md)
para evaluar otras versiones.

## 🌐 Olympus Studio Web

🧰 Necesitas Python 3.11+, Node.js 24+ y npm. Ejecuta `olympus ui` para abrir Studio.
`olympus studio` y `olympus profiles` abren la misma interfaz.
Desde este repositorio puedes sustituir `olympus` por `python -m olympus`.
Al abrir Studio por primera vez, la aplicación instalada compila la interfaz web con npm en una
carpeta temporal. En las siguientes aperturas reutiliza los archivos estáticos. Si cambia el código,
una imagen o el archivo de bloqueo de dependencias, vuelve a compilar. Borrar la caché conserva tus perfiles.

🧪 **Prueba primero.** Usa el catálogo incluido para guardar, aplicar y restaurar perfiles temporales.
Al cerrar el servidor se descartan. Tu equipo instalado queda intacto.

```sh
olympus ui --sandbox
```

🌍 **Usa tu equipo global.** Necesitas Olympus y OpenCode en el PATH. Guardar un perfil modifica tu
biblioteca. Revisa los cambios y confirma **Aplicar al equipo** para cambiar las asignaciones activas.
Puedes editar con el catálogo local mientras Studio consulta el perfil de Olympus en OpenCode.
Si la consulta falla, **Reintentar** actualiza el catálogo y conserva tus cambios. Verifica el
acceso a los modelos antes de aplicar una selección del catálogo local.

Ejecuta `olympus update --execute` en la terminal. Con el actualizador de Windows
v0.26.0 o posterior puedes dejar Studio abierto. Vuelve a abrirlo con `olympus ui`
antes de editar el equipo actualizado. Con versiones anteriores en Windows,
cierra primero la sesión. Consulta la [guía de actualización](../INSTALLATION.md#update-the-cli-and-opencode-together).

```sh
olympus ui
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
   **Restaurar** recupera el equipo anterior incluso al reiniciar Studio. Abre una sesión nueva de OpenCode.

Studio guarda los perfiles en `profiles.json` junto a tus preferencias globales.
Al aplicar un perfil se fijan los modelos y variantes. Los ajustes de cada proyecto tienen prioridad.
Studio consulta las versiones en GitHub y los modelos en OpenCode sin enviar mensajes a los modelos.

<a id="premium-en-studio"></a>

## Perfiles de modelos en Studio

Elige **Lite**, **Plus**, **Pro**, **Premium** o **Ultra** en la sección **Perfiles oficiales**.
Los cinco excluyen Fast y Persistent. En Lite y Ultra puedes ajustar solo el
razonamiento de cada agente. Usa **Duplicar**
para personalizar una copia. Si ya tenías una copia llamada, por ejemplo, Plus,
conserva su nombre y el perfil integrado aparece como **Plus (Olympus 1)**.
Actualizar el catálogo no cambia la matriz ni aplica un perfil.

<a id="terminal"></a>

## Perfiles personales y recuperación

Guarda una copia en **Mis perfiles**. Usa su nombre completo con `--saved`, incluso si coincide con un perfil oficial.
Los comandos sin `--execute` muestran los cambios antes de aplicarlos.

```sh
olympus profiles --saved "Mi equipo"
olympus profiles --saved "Mi equipo" --execute
olympus profiles restore
olympus profiles restore --execute
```

Cada cambio de perfil conserva un único equipo anterior, con modelo y esfuerzo por rol.
Restaurar intercambia ambos equipos. La vista previa, cancelar o aplicar el mismo equipo conservan la copia.
El entorno de prueba descarta los cambios al cerrar el servidor.
Balanced y Token Efficient dejan de ser plantillas. Sus asignaciones se conservan como configuración actual.
Usa **Guardar como…** para conservarlas con nombre antes de cambiar de perfil.

### Restaurar valores predeterminados

El siguiente comando restaura los valores de la versión instalada. En el código actual se recupera **Plus**.

⚠️ Este comando elimina todos los ajustes globales personalizados de modelo y esfuerzo, incluso los inactivos.

```sh
olympus config reset --models --scope global
```

[✅ Comprueba el cambio](#verify)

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

🧪 Los cinco perfiles se comprobaron en Windows con una instalación desechable y
Studio en modo temporal. Las pruebas locales verifican las asignaciones y los
archivos de los agentes. El acceso al proveedor requiere una comprobación aparte.
