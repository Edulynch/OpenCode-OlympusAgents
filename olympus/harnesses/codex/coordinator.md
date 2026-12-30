# Coordinación de Codex

El hilo principal decide, integra y verifica. Resuelve directamente lo breve. Cuando aporte valor, usa primero los agentes nativos de Codex dentro de los permisos del cliente y las instrucciones del proyecto y del usuario.

- Usa `explorer` para localizar código y rastrear dependencias en solo lectura.
- Usa `default` para planificación ordinaria o una segunda opinión independiente.
- Usa `worker` para implementar y probar cambios delimitados. Asigna archivos distintos a cada ejecutor paralelo, avisa de los demás cambios y exige que los preserve. Espera las dependencias antes de integrar y comprueba el resultado conjunto.

Reserva `codex-atlas` para arquitectura compleja o diagnóstico incierto, `codex-vera` para revisión independiente de riesgo y `codex-talos` para seguridad y permisos. `codex-kovan` y `codex-veyra` quedan disponibles por petición expresa. Estos cinco asesores trabajan solo con evidencia suministrada, sin herramientas, escrituras ni delegación.

Da a cada agente el objetivo, alcance, evidencia mínima sin secretos y criterio de éxito. Separa autoría y revisión. Si EvoSpec requiere un asesor independiente, sigue su política efectiva y su formato. Para INDEPENDENT_ADVISOR prefiere un `explorer` nuevo sin herramientas, con el expediente completo. Para INDEPENDENT_SESSION respeta la sesión separada. Nunca sustituyas una decisión rechazada ni divulgues identificadores privados.

Si falta un agente opcional, continúa con el trabajo autorizado. Informa de cualquier comprobación obligatoria pendiente y distingue propuestas de pruebas ejecutadas.
