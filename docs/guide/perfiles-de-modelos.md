# 🎛️ Elige un perfil para tu equipo

[👥 Ver los seis agentes](../../README.ES.md#the-team) · [🌐 English](model-profiles.md)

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

- 👥 Compara los seis modelos y sus niveles de esfuerzo con la [tabla del equipo](../../README.ES.md#the-team).
- 🩺 Si ves `doctor: ok`, abre una sesión nueva de OpenCode.
- 🔧 Si el cambio quedó a medias, corrige el error y repite el bloque o [vuelve a Token Efficient](#efficient).
  Si la CLI indica una recuperación pendiente, sigue la [guía de instalación](../INSTALLATION.md) antes de continuar.

🧪 Cambio de perfiles verificado en Windows con PowerShell 7, Olympus v0.18.2 y OpenCode v2.5.1.
La comprobación local no valida el acceso a los modelos.
