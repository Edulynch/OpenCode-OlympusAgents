# Configura los asesores globales de Codex

[Inicio](../../README.ES.md#codex) · [English](codex.md)

Abre una terminal con OlympusAgents y Codex CLI. Para probar desde el repositorio, sustituye
`olympus` por `python -B -m olympus`. Usa el directorio global existente de Codex que indica
`CODEX_HOME` o, por defecto, `~/.codex`. Verifica la ruta antes de aplicar.

## Instalar y comprobar

```powershell
olympus codex install --global
olympus codex install --global --execute
olympus codex doctor --global --json
olympus codex profiles --global
```

Sin `--execute`, cada operación de escritura muestra una vista previa. Para revisar los cambios
en Studio, usa `olympus profiles --codex-global`. `doctor` contrasta los archivos, la propiedad,
los nombres de perfiles y el presupuesto de instrucciones. Comprueba la activación en una sesión nueva. Si los seis archivos ya coinciden,
el diagnóstico indica `ownership=unmanaged` hasta que decidas adoptarlos.

Olympus agrega un bloque delimitado a `AGENTS.md` y cinco TOML en `agents/`. Respeta las
instrucciones externas al bloque, los perfiles con otros nombres y `config.toml`. El hilo principal decide y comprueba el resultado.

## Cómo se reparte el trabajo

Tras actualizar, comprueba que `doctor` indique `matches_source=true` y
`delegation_policy=native_first`. Abre una sesión nueva para cargar la guía.

Resuelve directamente las tareas sencillas. Para localizar código usa `explorer`, para un plan
ordinario usa `default` y para implementar en paralelo asigna a cada `worker` archivos distintos.
Prueba en una sesión nueva con dos archivos de pruebas independientes. Comprueba el diff
conjunto y ejecuta ambas pruebas. El cliente controla los permisos y la disponibilidad.

Los asesores de Olympus reciben evidencia del coordinador y trabajan en solo lectura.
Reserva Atlas para decisiones complejas, Vera para revisión independiente y Talos para
seguridad. Pide Kovan o Veyra explícitamente si quieres su propuesta. Con EvoSpec, respeta
la política efectiva. Un asesor nuevo sin herramientas puede evaluar el expediente en
`INDEPENDENT_ADVISOR`. `INDEPENDENT_SESSION` requiere una sesión separada.
OpenCode conserva su propio flujo.

| Asesor | Objetivo | Esfuerzo |
| --- | --- | --- |
| `codex-atlas` | Arquitectura, migración y fallos inciertos | `xhigh` |
| `codex-kovan` | Propuesta de implementación y pruebas | `medium` |
| `codex-veyra` | Evidencia y contratos | `low` |
| `codex-vera` | Revisión independiente del candidato final | `high` |
| `codex-talos` | Diagnóstico defensivo de seguridad | `high` |

Los cinco usan `gpt-6-luna`. La sesión define el modelo y el esfuerzo del hilo principal.
Las instrucciones del proyecto y los límites del cliente siguen vigentes. Si falta un asesor,
el hilo principal debe indicar qué comprobación sigue pendiente.

## Archivos existentes, actualización y retirada

Si ya copiaste los cinco perfiles y la guía completa del experimento, revisa
`olympus codex install --global --adopt --json`. Solo se acepta una coincidencia exacta de los
seis archivos, admitiendo CRLF. Agrega `--execute` para registrar la propiedad y conservar los
originales para la desinstalación. Si tus reglas difieren, guarda una copia y resuelve el
conflicto antes de instalar. Los nombres sin prefijo y `scout.toml` pueden coexistir.

```powershell
olympus codex update --global
olympus --source "D:/trusted/previous" codex rollback --global
olympus codex uninstall --global
```

Revisa cada vista previa y añade `--execute` al comando elegido. La reversión requiere la fuente
anterior de confianza y sus huellas exactas. Conserva `.olympus-codex.json`. Ante cambios en archivos
gestionados o un bloqueo pendiente, revisa el contenido antes de reintentar. La desinstalación
retira el bloque y los archivos propios y restaura las copias adoptadas. Abre una sesión nueva.
