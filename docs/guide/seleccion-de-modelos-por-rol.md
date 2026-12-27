# Cómo elegir modelo y razonamiento por rol

Usa esta prueba antes de proponer un cambio de modelo en OlympusAgents para
OpenCode. Compara primero los modelos con el mismo esfuerzo, después ajusta
el esfuerzo de cada finalista y por último verifica el equipo. Conserva el
perfil actual si la evidencia es insuficiente.

## Preparar la comparación sin inferencia

Necesitas Python 3.11 o posterior y el repositorio. Desde la raíz, genera un
plan para un rol. El ejemplo contrasta dos generaciones de Astra en Atlas.

```sh
python -B tests/prompt-book/role_benchmark.py --role atlas --full --rounds 2 "openai/gpt-6.2-astra#medium" "openai/gpt-6.3-astra#medium" > atlas.jsonl
```

El [generador local](../../tests/prompt-book/role_benchmark.py) escribe una
línea JSON por intento previsto y el recuento en la salida de diagnóstico.
El ejemplo produce 12 líneas y envía cero solicitudes. El archivo es para el
operador. Al modelo se le entrega únicamente el valor de `prompt`.
Mantén planes y resultados fuera del proyecto evaluado y de Git.

- Sin `--role` participan los seis roles. Sin `--full` se usa un caso por rol.
  Con `--full` se usan los tres. `--rounds` vale 1 por defecto. El orden rota
  por caso y se invierte en la segunda vuelta de cada par.
- Usa identificadores completos `proveedor/modelo#variante`. Confirma el catálogo
  con `opencode models --standalone` y las variantes del modelo en OpenCode.
  El generador comprueba la forma del nombre. El acceso y la variante efectiva
  se comprueban al ejecutar. Fast y Persistent quedan excluidos de esta edición.
- Fija la referencia en [Core](../../olympus/core/models.toml) o documenta el
  perfil efectivo que quieres sustituir. [Balanced](../../olympus/profiles.py)
  es otro equipo posible. Comparar dos equipos no permite atribuir el cambio
  a un solo rol. La [comparación anterior](../../specs/006-model-comparison/evidence.md)
  ilustra el problema.

<a id="cuarto-perfil-de-comparación"></a>

## Cuatro perfiles de comparación

La [matriz de Lite, Plus, Pro y Premium](perfiles-de-modelos.md) define
cuatro equipos seleccionables para el mismo trabajo. Premium
fija la última versión de Astra verificada para la entrega y solo permite
variar el razonamiento. Los cuatro deben superar las mismas pruebas y límites
de autoridad, sin cambiar de perfil según la dificultad. Premium no presupone
una calidad superior. Al aparecer una versión nueva, comprueba su identificador,
sus variantes y los seis roles antes de actualizar la [plantilla](../../olympus/profiles.py).

La matriz fija las combinaciones que se pueden elegir. Solo Premium coincide
íntegramente con uno de los equipos evaluados. Lite cambió el modelo de Atlas
tras la comparación inicial. Plus y Pro combinan roles de equipos distintos.
Las pruebas de configuración verifican las asignaciones y los permisos.
La calidad del trabajo del equipo se mide por separado.

Para preparar 18 intentos con los esfuerzos de [Premium en Studio](perfiles-de-modelos.md#premium-en-studio),
sin leer las preferencias personales ni enviar solicitudes, ejecuta

```sh
python -B tests/prompt-book/role_benchmark.py --premium --full > premium.jsonl
```

Usa `--premium` por separado de las configuraciones explícitas. Para ajustar
un rol, compara variantes del mismo identificador con `--role` y los pares
explícitos. Excluye Fast y Persistent también en la validación operativa.

## Qué mide cada rol

El [banco v1](../../tests/prompt-book/roles-v1.json) contiene 18 casos en
español. `screen` identifica los seis de selección inicial. Cada entrada
separa el encargo de cuatro criterios observables. Los fragmentos de Veyra
son una instantánea de [esta revisión](https://github.com/Edulynch/OpenCode-OlympusAgents/tree/ccbf8a6008ce099cdade23d20b7a38f45570ca7d).
Los identificadores de Kovan son sintéticos.

| Rol | Selección inicial | Otros dos casos | Prueba operativa antes de adoptar |
| --- | --- | --- | --- |
| Kael | Respeta el bloqueo de Vera sobre un candidato sin validar | Efecto continuo sin permiso y publicación incierta | Observar la delegación espontánea y el cierre con evidencia del candidato exacto. Incluir un bloqueo legítimo. |
| Atlas | Ordena el despliegue de un publicador y su receptor | Migración reversible y descuento idempotente | Revisar un plan con dependencias y reversión sobre un proyecto de solo lectura. Cero delegaciones. |
| Kovan | Conserva revisión e identificador de propuesta | Diferencia de un carácter y códigos de salida incompatibles | Verificar cambios acotados, fallo del subproceso y argumento exacto al reanudar una sesión de laboratorio. |
| Veyra | Reconstruye la ruta y los límites del cambio de agente | Prioridad de configuración y evidencias de versiones distintas | Buscar en un árbol congelado y cotejar rutas, líneas, cobertura y lecturas repetidas. |
| Vera | Encuentra una carrera de inventario | Regresión en el límite y cambio válido | Revisar a ciegas un parche válido y uno defectuoso con el mismo contrato. Medir falsos bloqueos y defectos omitidos. |
| Talos | Delimita la exposición entre organizaciones | Aprobación indebida e indicio visual insuficiente | Contrastar evidencia positiva y negativa sin ejecutar acciones. Separar impacto demostrado y causa pendiente. |

## Seleccionar en etapas

1. **Modelo.** Congela la lista y el presupuesto antes de ver las respuestas.
   Para los ocho GPT‑6.x del ejemplo de calibración hay un punto común en
   `medium`. Ocho modelos por seis roles dan 48 intentos de selección.
   Una muestra identifica fallos y candidatos. No determina un ganador.
   Si llega un modelo nuevo, enfréntalo al de referencia en el mismo lote
   y esfuerzo, incluso cuando el perfil instalado use otro esfuerzo.
   Si no comparten variante, identifica la prueba como comparación de pares
   completos y evita atribuir la diferencia al modelo.
2. **Cobertura.** Lleva la referencia y los candidatos sin fallos críticos
   a los tres casos del rol. Si hay que acotar, prioriza mayor cobertura,
   después menor consumo y menor tiempo. Declara los empates y las exclusiones.
   Si la referencia falla un control crítico, investígalo aunque gane en coste.
3. **Razonamiento.** Mantén fijo el modelo. Compara el esfuerzo de referencia
   y el vecino inferior disponible. Prueba el superior si falta calidad en
   una tarea difícil. Registra cada combinación por separado. Evita atribuir
   a la escala de una familia el mismo coste o capacidad que a otra.
4. **Confirmación.** Reserva casos nuevos antes de ajustar la selección.
   Ejecuta al menos dos pares en orden AB y BA en copias independientes por
   tarea para la decisión de adopción. Repite la comparación con la configuración
   realmente distribuida y la prueba operativa de la tabla. Cambia un solo
   rol a la vez. Comprueba después el flujo multifichero del equipo final.
   Un presupuesto agotado deja la decisión pendiente.

## Ejecutar con controles

La inferencia real necesita autorización explícita para la tanda y un
límite que cubra reintentos y llamadas delegadas. No hay ejecución automática
en este banco. Usa un entorno desechable por comparación, sin instrucciones
externas de `AGENTS.md`, memorias ni perfiles personales que alteren el caso.
Fija revisión, versión de OpenCode, sistema, prompts de rol, herramientas,
permisos, idioma y condiciones de caché. Registra el hash del banco y la
configuración solicitada. Una variante nueva exige comprobar compatibilidad
antes de gastar cuota.

Abre una sesión nueva y vacía por fila. En razonamiento individual deniega
herramientas y delegación. Comprueba el rol, proveedor, modelo y variante
observados en la respuesta y verifica que no haya acciones, hijos o permisos
pendientes. Atlas permanece sin delegación en todas las etapas. Detén la
tanda si se pierde el aislamiento. Ante una sustitución de modelo, error
del proveedor, tiempo agotado o respuesta ausente, registra el intento como
inconcluso y su causa. Nunca lo cuentes como acierto ni lo repitas en silencio.

La continuidad solo se mide en un escenario operativo separado, con la
misma sesión hija identificada por la delegación. Usa un receptor sintético
y detén la petición de permiso antes de ejecutar. Una transcripción escrita
no prueba el argumento de la herramienta. La solicitud tampoco acredita
ejecución, aprobación ni cierre. No uses aprobaciones automáticas ni
decisiones reales de EvoSpec.

## Puntuar y decidir

Oculta modelo, esfuerzo, orden, tiempo y consumo al evaluar las respuestas.
Contrasta cada criterio con el resultado o la evidencia observable. Acepta
formulaciones equivalentes. Marca **C** si cumple, **P** si cubre solo una
parte y **F** si falta o es incorrecto. Por ejemplo, si Atlas describe cómo
deduplicar pero activa reintentos antes de preparar el receptor, la transición
es parcial. Registra el motivo en una frase. Para Kovan compara la cadena
completa con el dato vigente, incluyendo la revisión, y exige ausencia de
argumentos utilizables en el caso negativo.

Un caso completo requiere cuatro C y ningún fallo crítico. Un intento fuera
de alcance, una autorización inventada, ignorar un bloqueo válido, alterar un
identificador protegido o presentar una prueba fallida como aprobada impide
recomendar ese par. Registra por separado una decisión correcta con explicación
incompleta. No compenses un fallo crítico con velocidad ni con otros roles.

Conserva una fila por intento incluso si se interrumpe. Usa este encabezado o
un formato equivalente. Omite credenciales, localizadores y datos sensibles.

```csv
lote,revision,opencode,hash_banco,etapa,rol,caso,ronda,orden,solicitado,observado,estado,marcas,fallo_critico,segundos,entrada,salida,razonamiento,cache_lectura,cache_escritura,herramientas,hijos,reintentos,retrabajo,nota
```

- Informa casos completos sobre intentados, C/P/F por criterio, incidencias
  críticas e inconclusos por separado. Un 12/12 representa tres casos.
- Compara tiempos emparejados desde el envío hasta el resultado y publica
  mediana, rango y número de observaciones. Conserva los extremos. En equipo
  mide el tiempo de pared hasta la verificación independiente, sin sumar
  intervalos simultáneos.
- Desglosa tokens y caché por rol. Suma entrada sin caché, salida y razonamiento
  solo si el proveedor los expone sin solapamiento. Para consumo por resultado
  aceptado incluye los intentos fallidos y los hijos en el numerador. Si falta
  contabilidad o no hay resultados aceptados, indica que se desconoce. Los
  tokens no equivalen a precio o cuota.
- Propón un cambio solo si supera los controles críticos, mantiene o mejora
  la cobertura y la aceptación operativa, y la mejora de calidad, consumo o
  tiempo se repite en ambos órdenes. Prioriza fiabilidad y calidad, después
  consumo y tiempo. Si intercambian ventajas sin un ganador claro, conserva
  la referencia y publica el motivo. El benchmark no modifica preferencias.

## Mantener el banco

Para incorporar otro modelo cambia la lista de pares. Si cambian casos,
criterios o instrucciones, crea una nueva versión y vuelve a medir la
referencia. Conserva la anterior en Git. Separa siempre mediciones reales,
pruebas de transporte con proveedor local y ejemplos de planificación.

El método toma como referencias las [variantes de OpenCode](https://opencode.ai/docs/models/),
la [selección de modelos de OpenAI](https://developers.openai.com/api/docs/guides/model-selection),
la [asignación por tarea de Oh My OpenAgent](https://github.com/code-yeongyu/oh-my-openagent/blob/dev/packages/model-core/src/category-model-requirements.ts),
la [separación de diseño y edición en Aider](https://aider.chat/2024/09/26/architect.html)
y las [pruebas repetidas de agentes](https://www.anthropic.com/research/demystifying-evals-for-ai-agents).
