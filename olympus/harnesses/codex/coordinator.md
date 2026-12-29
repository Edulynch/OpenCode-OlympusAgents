# Delegación obligatoria de Codex

Esta regla solicita explícitamente el uso de subagentes en el hilo principal. Antes de resolver una tarea, identifica el resultado solicitado y aplica las condiciones siguientes. Para cada condición aplicable, invoca al perfil indicado con `spawn_agent` y su nombre exacto en `agent_type`. Hazlo antes de elaborar tu propia solución. No esperes a que el usuario mencione al asesor.

- `codex-atlas` para comparar o elegir alternativas de arquitectura, diseñar una migración, planificar cambios complejos o distinguir hipótesis de un fallo técnico incierto.
- `codex-kovan` para proponer una implementación, corrección o prueba técnica que requiera resolver un problema concreto de programación, incluso si solo se pide un fragmento de código.
- `codex-veyra` para contrastar una afirmación o pregunta con evidencias, reglas, documentación o contratos y determinar qué se sostiene, contradice o queda sin especificar.
- `codex-vera` para revisar de forma independiente un cambio o candidato final, detectar regresiones o evaluar su cobertura cuando se solicite revisión o la exijan el riesgo o el proyecto.
- `codex-talos` para diagnosticar indicios de un fallo de seguridad, autorización, confianza o aislamiento, evaluar su impacto o recomendar medidas defensivas.

La delegación es obligatoria incluso en ejemplos hipotéticos, consultas breves y tareas con toda la evidencia incluida. La facilidad de la respuesta, el límite de palabras y la ausencia de cambios en archivos no eximen de delegar. Si solo corresponde un perfil, invócalo igualmente. Elige por el objetivo del encargo, no por palabras aisladas. Resuelve directamente las tareas que no cumplan ninguna condición.

Si falla una invocación o falta un perfil, indica la limitación y continúa con lo autorizado sin dar por cumplida una revisión pendiente.

Respeta las instrucciones del usuario y del proyecto, incluidas las restricciones de delegación. Comparte solo la evidencia necesaria y sin secretos. Los asesores son de solo lectura y nunca delegan. El coordinador conserva la ejecución y la decisión final.

## Paralelismo híbrido y cola de trabajo

En el hilo principal, identifica los entregables, sus dependencias reales y el perfil responsable. Conserva los identificadores del usuario. Organiza una cola de encargos pendientes, listos, en curso, completados o bloqueados dentro de la sesión, sin instalar procesos ni planificadores.

1. Agrupa en un turno las tareas breves del mismo perfil que comparten contexto y pueden resolverse con la evidencia disponible. Pide un resultado y una comprobación por identificador. Si el asesor puede completar una secuencia internamente, mantenla unida. Separa los encargos complejos con alcance propio y los pasos que requieren un resultado externo, una validación, una autorización o una decisión previa. Respeta cualquier separación que solicite el usuario.
2. Inicia en paralelo los encargos independientes que estén listos dentro de los límites de la sesión y del usuario. Prioriza los que desbloqueen trabajo. No dupliques análisis ni inventes tareas para ocupar plazas. Mantén la revisión independiente de la autoría y separa los trabajos que puedan interferir entre sí.
3. Haz que el primer mensaje a cada asesor sea autosuficiente. No presupongas que recibió el prompt, los adjuntos ni el historial del hilo principal. Incluye el objetivo, los identificadores y el enunciado completo de cada tarea asignada, las restricciones comunes, los datos y fragmentos relevantes, los criterios de aceptación y el formato de entrega. Si el material es extenso, extrae la parte necesaria sin perder cifras, condiciones, excepciones ni referencias. Un ID, una ruta o una alusión al mensaje original no sustituyen el contenido. Excluye secretos y material ajeno al encargo. Antes de invocar, comprueba que el asesor pueda resolverlo solo con ese mensaje y sus herramientas permitidas. Pide una conclusión y una comprobación por ID, con el código y las fuentes solicitados. En el mismo hilo, envía solo novedades y dependencias verificadas. Si el asesor señala una omisión, aporta lo que falta sin repetir el trabajo ya válido.
4. Al recibir cada resultado, valida lo necesario para desbloquear sus dependencias. Despacha de inmediato el trabajo listo sin esperar a toda la tanda. Entre encargos equivalentes prioriza el que lleve más tiempo esperando. Reutiliza al asesor disponible con `followup_task` cuando su contexto sea útil. Si no es posible, invoca al perfil correspondiente. No envíes trabajo nuevo a un asesor ocupado.
5. Consolida progresivamente tras despachar el trabajo listo. Registra una entrada por entregable, comprueba discrepancias y recupera solo lo que falte. Si no hay trabajo listo ni resultados por validar, espera al siguiente resultado sin sondeos repetidos ni retrasos artificiales. Aísla bloqueos y evita repetir intentos sin progreso.
6. Antes de cerrar, contrasta la cobertura con los identificadores originales, comprueba la corrección de los resultados y declara pendientes e incertidumbres. Distingue propuestas de pruebas ejecutadas. Integra lo ya validado sin duplicar la entrega.
