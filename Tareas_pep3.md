# GUÍA DEFINITIVA DE TAREAS Y PLAN DE IMPLEMENTACIÓN — PEP 3 DEVSECOPS
**Proyecto:** VulnApp Wazuh  
**Fase:** Tercera y Última Entrega (Hito 3) — Monitoreo, Observabilidad, Cobertura de Fuentes Multi-Indexer y Resiliencia Post-Deploy  

---

## 0. DIAGNÓSTICO Y REPARTO DE TAREAS POR INTEGRANTE

| Integrante / Rol | Tareas Asignadas | Enfoque Técnico | Entregables Principales |
| :--- | :--- | :--- | :--- |
| **Integrante 1:**<br>Observabilidad & Trazabilidad | Tarea 1 (Trazabilidad de release)<br>Tarea 2 (Logs estructurados & sanitizados)<br>Tarea 3 (Panel de estado & Escenario SIM-03) | REQ-OBS-01, REQ-OBS-02, REQ-OBS-03, SIM-03 | Modelado de eventos de release en TimescaleDB, formato de logs, simulación de falso delta. |
| **Integrante 2:**<br>Operación Post-Deploy & Rollback | Tarea 4 (Health check integral)<br>Tarea 5 (Control de cobertura multi-indexer)<br>Tarea 6 (Rollback automático & Escenario SIM-02) | REQ-OP-01, REQ-OP-02, REQ-OP-03, SIM-02 | Script de verificación post-deploy, lógica anti-falso-desaparecido, bloque `post { failure }` de rollback. |
| **Integrante 3:**<br>Pipeline, Monitoreo & Alertas | Tarea 7 (Multi-Indexers mock/config)<br>Tarea 8 (Sistema de notificaciones con metadatos)<br>Tarea 9 (Escenario SIM-01: Caída parcial de Indexer) | REQ-MON-01, REQ-MON-02, REQ-MON-03, SIM-01 | Configuración de 2 fuentes Wazuh, integración de alertas a canal (Discord/Slack/Logs), simulación SIM-01. |

---

## BLOQUE 1: OBSERVABILIDAD, TRAZABILIDAD Y CORRELACIÓN (Integrante 1)

#### Tarea 1: Trazabilidad de Release sobre la Evolución Temporal (REQ-OBS-01)
* **El Problema:** El pipeline despliega versiones, pero no deja constancia consultable en la base de datos de qué commit, build number o timestamp generó el estado actual de las vulnerabilidades.
* **Lo que hay que solucionar:** Registrar cada ejecución de despliegue como un evento persistente en TimescaleDB (`vulnerability_events` o tabla de auditoría de releases) correlacionado con la serie temporal.
* **Cómo solucionarlo:**
  1. En el script de post-deploy o al iniciar la API tras un build, inyectar variables de entorno (`BUILD_NUMBER`, `GIT_COMMIT`, `RELEASE_TIMESTAMP`).
  2. Registrar un evento de tipo `RELEASE_DEPLOY` en la hypertable `vulnerability_events` indicando la cobertura de fuentes disponible en ese momento.

#### Tarea 2: Logs Estructurados y Sanitizados (REQ-OBS-02)
* **El Problema:** Los scripts de verificación y post-deploy emiten salidas en texto plano que complican la ingesta en sistemas SIEM.
* **Lo que hay que solucionar:** Estandarizar la emisión de logs en formato JSON puro incluyendo `build_number`, `trace_id`/`request_id` y resultado por Indexer, excluyendo credenciales o tokens.

#### Tarea 3: Panel Consolidado de Estado y Escenario SIM-03 (REQ-OBS-03, SIM-03)
* **El Problema:** No existe una vista o exportación reproducible que cruce el estado del último build, la disponibilidad de los Indexers y el comportamiento del delta de vulnerabilidades.
* **Lo que hay que solucionar:** Crear un reporte/script de estado y documentar el escenario **SIM-03 (Falso delta por captura incompleta)** demostrando que una respuesta vacía temporal de un Indexer no borra erróneamente las vulnerabilidades gracias al control de cobertura.

---

## BLOQUE 2: OPERACIÓN POST-DEPLOY, COBERTURA DE FUENTES Y ROLLBACK (Integrante 2)

#### Tarea 4: Verificación de Salud Integral / Health Check Post-Deploy (REQ-OP-01)
* **El Problema:** Tras el despliegue en Jenkins, el pipeline da por exitoso el build sin validar operativamente si la API responde, si TimescaleDB acepta consultas y si los indexers están accesibles.
* **Lo que hay que solucionar:** Añadir una etapa post-deploy en el pipeline que ejecute pruebas de conectividad y salud sobre todos los componentes críticos.

#### Tarea 5: Control de Cobertura de Fuentes / Anti-Falso-Desaparecido (REQ-OP-02)
* **El Problema:** Si un Wazuh Indexer cae temporalmente durante la sincronización, el sistema podría interpretar erróneamente que las vulnerabilidades desaparecieron (`RESOLVED`).
* **Lo que hay que solucionar:** Implementar la métrica `indexers_ok / indexers_total`. Si falta al menos un Indexer, marcar el estado como degradado y pausar la resolución masiva de vulnerabilidades hasta recuperar la fuente.

#### Tarea 6: Rollback Controlado en Post-Failure y Escenario SIM-02 (REQ-OP-03, SIM-02)
* **El Problema:** Si el health check post-deploy falla, la aplicación rota en un estado roto sin recuperación automática.
* **Lo que hay que solucionar:** Configurar un mecanismo de rollback automático en Jenkins (`post { failure }`) hacia la versión previa estable, y documentar el escenario **SIM-02 (Caída total de Indexers o DB)**.

---

## BLOQUE 3: PIPELINE CI/CD, MONITOREO Y ALERTAS (Integrante 3)

#### Tarea 7: Configuración de Múltiples Fuentes Wazuh (Alcance Técnico)
* **El Problema:** El entorno de pruebas actual se conecta a un único indexador. La PEP 3 exige soportar y validar al menos 2 Wazuh Indexers (`indexer-1`, `indexer-2`).
* **Lo que hay que solucionar:** Configurar en el entorno de pruebas/validación dos instancias o endpoints de Wazuh Indexer para permitir simulación de caídas parciales.

#### Tarea 8: Sistema de Notificaciones Accionables con Metadatos (REQ-MON-01, REQ-MON-02, REQ-MON-03)
* **El Problema:** Las alertas de fallos en el pipeline no notifican a canales externos ni entregan metadatos técnicos para diagnóstico rápido.
* **Lo que hay que solucionar:** Configurar alertas automáticas en Jenkins/GitHub Actions que envíen notificaciones vía Webhook (Discord/Slack/Teams) ante caídas de indexers o latencia anómala, incluyendo `JOB_NAME`, `BUILD_NUMBER`, `GIT_COMMIT`, componente afectado (`indexer-1`, `indexer-2`, `timescaledb`, `app`) y severidad.

#### Tarea 9: Escenario SIM-01 (Caída Parcial de 1 Indexer)
* **El Problema:** Es necesario verificar que el sistema tolera la pérdida de un nodo de indexación sin colapsar.
* **Lo que hay que solucionar:** Ejecutar y documentar el escenario **SIM-01**: cortar acceso a `indexer-2` manteniendo `indexer-1` activo, comprobando que Jenkins detecta cobertura degradada (`1/2`), emite alerta con `BUILD_NUMBER` y deja el deploy en estado de advertencia (*warning*).

---

## 3. CHECKLIST FINAL DE LOS ENTREGABLES EXIGIDOS (PEP 3)

1. **Pipeline Actualizado:** Definido con etapas post-deploy, control de cobertura multi-indexer y bloque `post { failure }` para rollback.
2. **Evidencias de Simulación (SIM-01, SIM-02, SIM-03):** Capturas y logs de las alertas enviadas incluyendo `BUILD_NUMBER` y `GIT_COMMIT`.
3. **Evidencia de Rollback:** Registro de la ejecución del rollback automático tras un fallo crítico simulado.
4. **Vista de Correlación:** Consola o reporte de observabilidad que cruce el estado del build, la disponibilidad de los indexers y la persistencia temporal.
