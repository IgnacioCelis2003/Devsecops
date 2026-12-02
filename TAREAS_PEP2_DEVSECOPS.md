# GUÍA DEFINITIVA DE TAREAS Y PLAN DE IMPLEMENTACIÓN - PEP 2 DEVSECOPS (NOTA MÁXIMA 7.0)
**Proyecto:** VulnApp Wazuh  
**Fase:** Segunda Entrega (Hito 2) — Integración de Seguridad en el Ciclo de Vida (CI/CD) y Despliegue Productivo  
**Rama Base Auditada:** `main` (commit `1bfb977`)  
**Objetivo:** Cumplir el 100% de los requerimientos técnicos, controles DevSecOps automatizados, hardening de contenedores/producción y evidencias exigidas en la Rúbrica Oficial de la PEP 2.

---

# 0. DIAGNÓSTICO DEL REPOSITORIO ACTUAL VS. RÚBRICA PEP 2

Antes de repartir tareas, este es el estado real de la rama `main` frente a los **6 criterios de la rúbrica (100%)**:

| Criterio de Evaluación | Peso | Estado Actual | Lo que YA tenemos implementado | Lo que NOS FALTA por implementar |
| :--- | :---: | :---: | :--- | :--- |
| **1. Modelado de Amenazas (STRIDE & Threat Hunting)** | **15%** | ❌ 0% | Nada formalizado aún en `docs/`. | DFD completo (con Trust Boundaries), Matriz STRIDE de 6 categorías con mitigaciones trazables a código real, mínimo 2 Hipótesis de Threat Hunting (formato ATT&CK/IoCs/Reglas) y exportación a **PDF**. |
| **2. Pipeline CI/CD y Quality Gates** | **20%** | ⚠️ 35% | `.github/workflows/sonar.yml` (tests + cobertura + SonarCloud Quality Gate) y `.github/workflows/zap.yml` (DAST separado). | Unificar en un pipeline declarativo **Fail-Fast** de 8 etapas (`.github/workflows/ci-cd.yml`), agregar **Secret Scanning** (Gitleaks/TruffleHog), **Security Quality Gate** real (`exit 1` ante Críticas/Altas en SAST/SCA/Image/DAST), **Deploy a Staging**, **Deploy automático a Producción** y evidencias (fallo provocado + éxito). |
| **3. Análisis Estático (SAST) y Dependencias (SCA)** | **15%** | ⚠️ 40% | SonarCloud configurado para Backend + Frontend con cobertura >= 80%. | Integrar **Bandit** (Python) y/o **Semgrep** / **ESLint Security** (JS) como SAST enfocado en OWASP Top 10; integrar **SCA** (`Trivy fs`, `pip-audit`, `npm audit`); remediar o justificar todas las vulns Altas/Críticas; exportar reportes HTML/JSON. |
| **4. Seguridad en Contenedores (Dockerfile & Scan)** | **15%** | ⚠️ 25% | `frontend/Dockerfile` ya usa multi-stage (`node` -> `nginx`); `db-api` usa tag fijo `2.28.3-pg15`. | Hacer multi-stage en `vuln-api/Dockerfile`; fijar versiones exactas/digests en **todos** los `FROM` (nada de tags flotantes); configurar **usuario `non-root`** en `api` y `frontend` (`nginx-unprivileged` o user dedicado); `read_only` root filesystem donde aplique; integrar **Trivy** (Image Scan) en CI bloqueando Altas/Críticas. |
| **5. Análisis Dinámico (DAST) y HTTP Hardening** | **15%** | ⚠️ 30% | `zap.yml` corre ZAP API + Baseline; `vulns_router.py` valida query params y exige JWT (`401`/`403`). | Agregar cabeceras HTTP de seguridad en `frontend/nginx.conf` (**CSP, HSTS, X-Frame-Options, X-Content-Type-Options**); ejecutar ZAP contra **Staging real con Nginx** (no `python -m http.server`); quitar `|| true` para que ZAP bloquee ante críticos; reforzar validación estricta Pydantic en filtros dinámicos. |
| **6. Despliegue Productivo & Operacional** | **20%** | ⚠️ 45% | App operando en `https://158.170.12.103/grupo3/` con TLSv1.2/1.3, TimescaleDB con SSL y sin puertos expuestos, `wazuh_client.py` con `VERIFY_SSL=True` y `WAZUH_CA_BUNDLE`. | Separar redes en `docker-compose.yml` (`frontend-net`, `backend-net`, `db-net` interna); agregar **límites de recursos cgroups** (CPU y RAM); configurar **logs JSON estructurados** a `stdout`/`stderr` (Nginx + FastAPI/Uvicorn); separar manifiestos **Staging y Production**; recopilar evidencias de hardening operacional (`podman inspect`, `id`, TLS, redes). |

---

# ÍNDICE GENERAL DE TAREAS (14 TAREAS EN 6 BLOQUES)

* [BLOQUE 1: MODELADO DE AMENAZAS Y THREAT HUNTING (15%)](#bloque-1-modelado-de-amenazas-y-threat-hunting-15)
  * [Tarea 1: Diagrama de Flujo de Datos (DFD), Matriz STRIDE y Mitigaciones Trazables](#tarea-1-diagrama-de-flujo-de-datos-dfd-matriz-stride-y-mitigaciones-trazables)
  * [Tarea 2: Hipótesis de Threat Hunting Proactivo e Informe PDF Final](#tarea-2-hipótesis-de-threat-hunting-proactivo-e-informe-pdf-final)
* [BLOQUE 2: SEGURIDAD EN CONTENEDORES Y HARDENING DE DOCKERFILES (15%)](#bloque-2-seguridad-en-contenedores-y-hardening-de-dockerfiles-15)
  * [Tarea 3: Hardening de `vuln-api/Dockerfile` (Multi-stage, Pinning, Non-Root)](#tarea-3-hardening-de-vuln-apidockerfile-multi-stage-pinning-non-root)
  * [Tarea 4: Hardening de `frontend/Dockerfile` (Pinning, Nginx Non-Root, Permisos Mínimos)](#tarea-4-hardening-de-frontenddockerfile-pinning-nginx-non-root-permisos-mínimos)
* [BLOQUE 3: HTTP HARDENING, VALIDACIÓN DE FILTROS Y LOGS JSON (15% + parte de 20%)](#bloque-3-http-hardening-validación-de-filtros-y-logs-json)
  * [Tarea 5: Cabeceras de Seguridad HTTP y Logs JSON en `frontend/nginx.conf`](#tarea-5-cabeceras-de-seguridad-http-y-logs-json-en-frontendnginxconf)
  * [Tarea 6: Validación Estricta de Filtros (Pydantic) y Logs JSON en Backend (`vuln-api`)](#tarea-6-validación-estricta-de-filtros-pydantic-y-logs-json-en-backend-vuln-api)
* [BLOQUE 4: HARDENING OPERACIONAL EN COMPOSE (STAGING Y PRODUCCIÓN) (20%)](#bloque-4-hardening-operacional-en-compose-staging-y-producción-20)
  * [Tarea 7: Aislamiento de Redes (`frontend-net`, `backend-net`, `db-net`), Límites cgroups y `read_only`](#tarea-7-aislamiento-de-redes-frontend-net-backend-net-db-net-límites-cgroups-y-read_only)
  * [Tarea 8: Manifiestos Versionados de Staging y Producción + Verificación SSL Estricta a Wazuh](#tarea-8-manifiestos-versionados-de-staging-y-producción--verificación-ssl-estricta-a-wazuh)
* [BLOQUE 5: PIPELINE CI/CD FAIL-FAST, SAST, SCA, IMAGE SCAN Y DAST (35% + 15%)](#bloque-5-pipeline-cicd-fail-fast-sast-sca-image-scan-y-dast)
  * [Tarea 9: Stage 1–3 — Secret Scanning (Gitleaks), Unit Tests, SAST (Bandit/Semgrep/Sonar) y SCA (Trivy fs / pip-audit / npm audit)](#tarea-9-stage-13--secret-scanning-gitleaks-unit-tests-sast-banditsemgrepsonar-y-sca-trivy-fs--pip-audit--npm-audit)
  * [Tarea 10: Remediación de Hallazgos SAST, SCA e Imágenes Base (0 Críticas/Altas)](#tarea-10-remediación-de-hallazgos-sast-sca-e-imágenes-base-0-críticasaltas)
  * [Tarea 11: Stage 4–7 — Container Build + Trivy Image Scan + Deploy Staging + OWASP ZAP DAST + Security Quality Gate](#tarea-11-stage-47--container-build--trivy-image-scan--deploy-staging--owasp-zap-dast--security-quality-gate)
  * [Tarea 12: Stage 8 — Deploy Automatizado a Producción (`grupo3@158.170.12.103`)](#tarea-12-stage-8--deploy-automatizado-a-producción-grupo315817012103)
* [BLOQUE 6: EVIDENCIAS, REPORTES Y VERIFICACIÓN EN PRODUCCIÓN](#bloque-6-evidencias-reportes-y-verificación-en-producción)
  * [Tarea 13: Pruebas de Bloqueo del Quality Gate (Ejecución Fallida vs. Exitosa) y Exportación de Reportes](#tarea-13-pruebas-de-bloqueo-del-quality-gate-ejecución-fallida-vs-exitosa-y-exportación-de-reportes)
  * [Tarea 14: Despliegue Final y Recolección de Evidencias de Hardening Operacional en el Servidor](#tarea-14-despliegue-final-y-recolección-de-evidencias-de-hardening-operacional-en-el-servidor)
* [PROPUESTA DE REPARTICIÓN DE TAREAS POR INTEGRANTE](#propuesta-de-repartición-de-tareas-por-integrante)
* [ORDEN CRONOLÓGICO Y GRAFO DE DEPENDENCIAS TÉCNICAS (14 PASOS)](#orden-cronológico-y-grafo-de-dependencias-técnicas-14-pasos)
* [CHECKLIST FINAL DE LOS 5 ENTREGABLES EXIGIDOS](#checklist-final-de-los-5-entregables-exigidos)

---

# BLOQUE 1: MODELADO DE AMENAZAS Y THREAT HUNTING (15%)

---

### Tarea 1: Diagrama de Flujo de Datos (DFD), Matriz STRIDE y Mitigaciones Trazables
* **Peso en Rúbrica:** Parte central del 15% (*Modelado de Amenazas*).
* **El Problema:**
  Actualmente el repositorio no cuenta con documentación formal de arquitectura defensiva (DFD, fronteras de confianza ni matriz STRIDE) aplicada a VulnApp + Wazuh.
* **Lo que hay que solucionar:**
  Elaborar el DFD completo y la Matriz STRIDE cubriendo las 6 categorías, enlazando cada mitigación directamente a archivos y controles reales de nuestro repositorio.
* **Cómo solucionarlo:**
  1. Crear carpeta `docs/threat-modeling/` y archivo `docs/threat-modeling/THREAT_MODELING_PEP2.md`.
  2. Diseñar el **DFD** (en Mermaid o Draw.io exportado a PNG de alta resolución) incluyendo obligatoriamente:
     * **Procesos:** Frontend (Vue + Nginx Reverse Proxy), Backend REST API (FastAPI), Motor de Evolución Temporal (`wazuh_sync_service.py`).
     * **Almacenes de Datos:** Base de datos histórica (`TimescaleDB / PostgreSQL 15`), archivos de configuración y secretos (`.env`, certificados TLS).
     * **Entidades Externas:** Usuarios (Administradores y Analistas/Viewers), Wazuh Manager API, Wazuh Indexer REST API.
     * **Flujos de Datos:** Peticiones HTTPS/JSON, JWT Bearer Tokens, payloads de filtrado (`agent`, `cve`, `severity`, `package`, fechas), consultas Scroll a Wazuh Indexer, conexiones PostgreSQL TLS (`sslmode=require`).
     * **Fronteras de Confianza (Trust Boundaries):**
       1. Internet / Red Externa ↔ Proxy Inverso Nginx (`frontend-net`).
       2. Proxy Inverso ↔ Backend API (`backend-net`).
       3. Backend API ↔ Base de Datos Histórica (`db-net` interna).
       4. Backend API ↔ Enclave de Gestión Wazuh (TLS estricto + Allowlist).
  3. Construir la **Matriz STRIDE** con las 6 categorías exigidas, agregando columna de **Mitigación Trazable a Código**:
     * **Spoofing:** `Backend <-> Wazuh API` y `Auth` → Mitigado por JWT firmado con `JWT_SECRET` fail-fast (`vuln-api/app/auth.py`), cifrado Fernet de credenciales Wazuh en BD (`vuln-api/app/crypto.py`) y `VERIFY_SSL=True` + `WAZUH_CA_BUNDLE` (`vuln-api/app/clients/wazuh_client.py`).
     * **Tampering:** `Almacén Histórico (TimescaleDB)` → Mitigado por TLS en tránsito (`sslmode=require`), red aislada `db-net` sin puertos expuestos, historial inmutable en `vulnerability_events` / `vulnerability_history` y protección anti-borrado accidental (`HTTP 409` en `wazuh_sync_service.py`).
     * **Repudiation:** `API Gateway / Auth` → Mitigado por logs estructurados en JSON (Nginx + Uvicorn) con usuario, IP, timestamp y acción, más tabla `vulnerability_history`.
     * **Information Disclosure:** `Endpoints de Filtrado y Errores` → Mitigado por cabeceras HTTP (CSP, HSTS, nosniff), manejo controlado de excepciones sin exponer stacktraces ni credenciales, y `.env` excluido de Git/Docker.
     * **Denial of Service:** `Engine de Filtrado / Login` → Mitigado por paginación obligatoria en servidor (`le=500`), límites de recursos cgroups (CPU/RAM) en Docker Compose, y rate-limiting anti-brute force en `/auth/login`.
     * **Elevation of Privilege:** `Frontend / Session` → Mitigado por RBAC (`require_admin`, `role` en `User`), filtrado por `tags` del usuario en `vulns_router.py`, y cambio obligatorio de contraseña por defecto (`is_default_password`).
* **Dónde aplicar la solución:**
  * `docs/threat-modeling/THREAT_MODELING_PEP2.md`
  * `docs/threat-modeling/dfd_vulnapp.png` (o diagrama Mermaid embebido)

---

### Tarea 2: Hipótesis de Threat Hunting Proactivo e Informe PDF Final
* **Peso en Rúbrica:** Parte del 15% + Entregable #2 (*Informe Técnico de Threat Modeling en PDF*).
* **El Problema:**
  Faltan las hipótesis formalizadas de Threat Hunting y el entregable en formato PDF listo para entregar.
* **Lo que hay que solucionar:**
  Redactar al menos **2 hipótesis completas** bajo la estructura estricta `Detonante -> Técnica ATT&CK -> Indicadores de Compromiso (IoCs) -> Consulta/Regla de Detección` y compilar todo el informe a PDF.
* **Cómo solucionarlo:**
  1. **Hipótesis 1 (Compromiso de Cadena de Suministro):**
     * *Detonante:* Un atacante introduce una dependencia maliciosa en `vuln-api/requirements.txt` o `frontend/package.json` para interceptar tokens/credenciales hacia Wazuh.
     * *Técnica MITRE ATT&CK:* `T1195.001` (Supply Chain Compromise: Compromise Software Dependencies) / `T1552` (Unsecured Credentials).
     * *IoCs:* Conexiones salientes desde el contenedor `api` hacia IPs/dominios fuera de `DOMAINS_ALLOWLIST`, cambios inesperados de hashes en `requirements.txt` o `package-lock.json`, procesos hijos inesperados en el contenedor Python.
     * *Consulta/Regla de Detección:* Regla de auditoría en logs JSON / Wazuh / Trivy buscando conexiones salientes no autorizadas desde el contenedor `api` y verificación de `--require-hashes` en `pip install`.
  2. **Hipótesis 2 (Abuso de Filtrado para SSRF / Exfiltración):**
     * *Detonante:* Un usuario malintencionado manipula campos de filtrado (`agent_name`, `cve_id`, `search`) o la URL de conexión Wazuh para forzar peticiones HTTP hacia la red interna (SSRF) o exfiltrar datos.
     * *Técnica MITRE ATT&CK:* `T1190` (Exploit Public-Facing Application) / `T1041` (Exfiltration Over C2 Channel).
     * *IoCs:* Picos de respuestas `422 Unprocessable Entity` o `400 Bad Request` en `/api/vulns`, payloads con esquemas `http://`, `file://`, IPs internas (`169.254.169.254`, `127.0.0.1`) o patrones SQLi/NoSQLi en query strings de Nginx.
     * *Consulta/Regla de Detección:* Filtro sobre logs JSON de Nginx/FastAPI (`jq` o consulta Wazuh Indexer) detectando >5 errores `422`/`400` desde la misma IP en 1 minuto o patrones `http://|169.254|UNION SELECT` en `request_uri`.
  3. Exportar `docs/threat-modeling/THREAT_MODELING_PEP2.md` a `docs/threat-modeling/Informe_Threat_Modeling_Grupo3.pdf` con portada, índice, DFD legible, matriz STRIDE y las 2 hipótesis.
* **Dónde aplicar la solución:**
  * `docs/threat-modeling/THREAT_MODELING_PEP2.md`
  * `docs/threat-modeling/Informe_Threat_Modeling_Grupo3.pdf`

---

# BLOQUE 2: SEGURIDAD EN CONTENEDORES Y HARDENING DE DOCKERFILES (15%)

---

### Tarea 3: Hardening de `vuln-api/Dockerfile` (Multi-stage, Pinning, Non-Root)
* **Peso en Rúbrica:** Parte del 15% (*Seguridad en Contenedores*).
* **El Problema:**
  Actualmente `vuln-api/Dockerfile`:
  1. **No es multi-stage** (instala paquetes y deja todo en una sola capa).
  2. Usa `FROM python:3.12-slim` (tag flotante, sin versión patch fija ni digest SHA256).
  3. **Se ejecuta como `root`** (no existe directiva `USER`).
  4. Instala `curl` con `apt-get`, aumentando la superficie de ataque.
* **Lo que hay que solucionar:**
  Convertir `vuln-api/Dockerfile` a un build multi-stage mínimo, con versión fijada y ejecución estricta como usuario sin privilegios (`non-root`).
* **Cómo solucionarlo:**
  1. **Stage 1 (`builder`):** Usar `FROM python:3.12.8-slim AS builder` (o con `@sha256:...`), crear un virtualenv `/opt/venv` e instalar `requirements.txt` con `--no-cache-dir --only-binary :all: --require-hashes`.
  2. **Stage 2 (`runtime`):** Usar `FROM python:3.12.8-slim` (misma versión fijada).
  3. Crear usuario y grupo sin privilegios:
     ```dockerfile
     RUN groupadd -r appgroup && useradd -r -g appgroup -u 10001 -s /sbin/nologin appuser
     ```
  4. Copiar `/opt/venv` desde `builder` y el código `app/` con `--chown=appuser:appgroup` y permisos mínimos (`chmod -R 550 /app`).
  5. Eliminar `apt-get install curl` (no es necesario en runtime).
  6. Declarar `USER appuser` antes del `CMD`.
  7. Verificar con `docker exec api id` que devuelva `uid=10001(appuser) gid=...(appgroup)`.
* **Dónde aplicar la solución:**
  * `vuln-api/Dockerfile`

---

### Tarea 4: Hardening de `frontend/Dockerfile` (Pinning, Nginx Non-Root, Permisos Mínimos)
* **Peso en Rúbrica:** Parte del 15% (*Seguridad en Contenedores*).
* **El Problema:**
  `frontend/Dockerfile` ya es multi-stage, pero:
  1. Usa tags flotantes (`node:24-alpine` y `nginx:alpine`).
  2. La imagen oficial `nginx:alpine` corre el proceso maestro como `root` para escuchar en puertos privilegiados `80` y `443`.
* **Lo que hay que solucionar:**
  Fijar versiones exactas de las imágenes base y migrar a ejecución **non-root** en Nginx.
* **Cómo solucionarlo:**
  1. Fijar Stage 1 a una versión exacta, ej. `FROM node:22.14.0-alpine3.21 AS build` (o `node:24.x.x-alpine` con versión exacta).
  2. Cambiar Stage 2 a la imagen oficial sin privilegios: `FROM nginxinc/nginx-unprivileged:1.27.4-alpine` (corre nativamente con `USER 101`, usuario `nginx` sin privilegios).
  3. Como `non-root` no puede abrir puertos `< 1024`, cambiar en `frontend/nginx.conf` los `listen` de `80` → `8080` y `443 ssl` → `8443 ssl`, y actualizar en `docker-compose.yml` el mapeo de puertos a:
     * `"8113:8080"`
     * `"8103:8443"`
     *(Esto mantiene exactamente los mismos puertos externos `8103` y `8113` en el servidor, así que el proxy `/grupo3/` sigue funcionando sin tocar nada del servidor).*
  4. Copiar los archivos compilados con `--chown=101:101` y declarar explícitamente `USER 101`.
  5. Verificar en el servidor que los certificados en `./nginx/ssl/` tengan permisos legibles para UID `101` (o grupo de lectura).
* **Dónde aplicar la solución:**
  * `frontend/Dockerfile`
  * `frontend/nginx.conf` (puertos `8080` y `8443`)
  * `docker-compose.yml` (mapeo `8113:8080` y `8103:8443`)

---

# BLOQUE 3: HTTP HARDENING, VALIDACIÓN DE FILTROS Y LOGS JSON

---

### Tarea 5: Cabeceras de Seguridad HTTP y Logs JSON en `frontend/nginx.conf`
* **Peso en Rúbrica:** Parte crítica del 15% (*DAST y HTTP Hardening*) + 20% (*Hardening Operacional — Logs JSON*).
* **El Problema:**
  `frontend/nginx.conf` no envía ninguna de las 4 cabeceras de seguridad HTTP exigidas por la rúbrica, expone la versión de Nginx (`server_tokens on` por defecto) y emite logs en texto plano en vez de formato JSON.
* **Lo que hay que solucionar:**
  Inyectar todas las cabeceras de seguridad HTTP obligatorias, ocultar la versión de Nginx y estructurar los logs de acceso en JSON hacia `stdout`/`stderr`.
* **Cómo solucionarlo:**
  1. Agregar en el bloque `server` (443/8443) de `frontend/nginx.conf`:
     ```nginx
     server_tokens off;

     add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
     add_header X-Frame-Options "DENY" always;
     add_header X-Content-Type-Options "nosniff" always;
     add_header Referrer-Policy "strict-origin-when-cross-origin" always;
     add_header Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'none';" always;
     ```
     *(Nota: verificar en el navegador que el frontend Vue + estilos carguen sin errores de CSP en consola; ajustar `style-src` o `script-src` solo si Vite/Tailwind requiere algo puntual, nunca usando `*`).*
  2. Definir `log_format json_combined escape=json '{ "time": "$time_iso8601", "remote_addr": "$remote_addr", "method": "$request_method", "uri": "$request_uri", "status": $status, "bytes_sent": $body_bytes_sent, "request_time": $request_time, "user_agent": "$http_user_agent" }';` y apuntar `access_log /dev/stdout json_combined;` y `error_log /dev/stderr warn;`.
  3. Validar con `curl -kI https://localhost:8103/` que aparezcan las 4 cabeceras obligatorias.
* **Dónde aplicar la solución:**
  * `frontend/nginx.conf`

---

### Tarea 6: Validación Estricta de Filtros (Pydantic) y Logs JSON en Backend (`vuln-api`)
* **Peso en Rúbrica:** Parte del 15% (*DAST y HTTP Hardening*) + Requerimiento Funcional #3 + 20% (*Logs JSON*).
* **El Problema:**
  1. En `vuln-api/app/routers/vulns_router.py`, los filtros `agent_name`, `package_name`, `cve_id`, `search`, `severity`, `status` aceptan strings arbitrarios sin longitud máxima ni patrón regex.
  2. Los logs de FastAPI/Uvicorn salen en texto plano (`print(...)` y formato estándar de Uvicorn), no en formato JSON estructurado.
* **Lo que hay que solucionar:**
  Aplicar esquemas Pydantic estrictos a los filtros dinámicos y configurar logging estructurado en JSON hacia `stdout`/`stderr`.
* **Cómo solucionarlo:**
  1. En `vuln-api/app/schemas/` (ej. `vuln_schemas.py`), crear un modelo/dependencia Pydantic `VulnFilterParams` con validaciones estrictas:
     * `cve_id`: regex `^CVE-\d{4}-\d{4,7}$` (o longitud máxima acotada) para prevenir inyecciones.
     * `agent_name`, `package_name`, `search`: `max_length=128`, rechazando caracteres de control o listas excesivas (`max_length=50` elementos por lista).
     * `severity`: `Literal["critical", "high", "medium", "low", "info"]`.
     * `status`: `Literal["active", "fixed", "new", "persistent", "remediated"]`.
     * Validación de rango de fechas (`date_from <= date_to`, si no, `HTTP 422`).
  2. Reemplazar los `print(...)` críticos en `main.py` y `wazuh_client.py` por un logger JSON (`logging` con `Formatter` JSON escribiendo a `sys.stdout`) y agregar un middleware HTTP en `main.py` que registre cada request en JSON (`timestamp`, `method`, `path`, `status_code`, `client_ip`, `duration_ms`).
  3. Agregar tests unitarios en `vuln-api/tests/test_api.py` verificando que payloads maliciosos/inválidos en filtros devuelvan `422` y peticiones sin token devuelvan `401`/`403`.
* **Dónde aplicar la solución:**
  * `vuln-api/app/schemas/`
  * `vuln-api/app/routers/vulns_router.py`
  * `vuln-api/app/logging_config.py` (nuevo) y `vuln-api/app/main.py`
  * `vuln-api/tests/test_api.py`

---

# BLOQUE 4: HARDENING OPERACIONAL EN COMPOSE (STAGING Y PRODUCCIÓN) (20%)

---

### Tarea 7: Aislamiento de Redes (`frontend-net`, `backend-net`, `db-net`), Límites cgroups y `read_only`
* **Peso en Rúbrica:** Parte central del 20% (*Despliegue Productivo & Operacional*).
* **El Problema:**
  En `docker-compose.yml`:
  1. Todos los servicios están en una única red `app-network` (el frontend podría alcanzar directamente a `db-api`).
  2. No existen límites de CPU ni memoria RAM (`cgroups`).
  3. Los contenedores tienen su sistema de archivos raíz escribible (`read_only` no está activado) y capacidades Linux por defecto (`cap_drop: [ALL]` ausente).
* **Lo que hay que solucionar:**
  Aplicar segmentación de redes en 3 capas, límites de hardware y endurecimiento de runtime por contenedor.
* **Cómo solucionarlo:**
  1. Definir 3 redes en `docker-compose.yml`:
     ```yaml
     networks:
       frontend-net:
         driver: bridge
       backend-net:
         driver: bridge
       db-net:
         driver: bridge
         internal: true
     ```
  2. Asignar redes por principio de mínimo privilegio:
     * `frontend`: `frontend-net`, `backend-net`
     * `api`: `backend-net`, `db-net`
     * `db-api`: **solo** `db-net` (sin `ports:`)
  3. Agregar límites de recursos cgroups (compatibles con Docker Compose y Podman Compose):
     * `db-api`: `mem_limit: 1g`, `cpus: 1.0`
     * `api`: `mem_limit: 512m`, `cpus: 0.75`
     * `frontend`: `mem_limit: 256m`, `cpus: 0.50`
  4. Endurecer contenedores con `security_opt: ["no-new-privileges:true"]`, `cap_drop: ["ALL"]`, y `read_only: true` con `tmpfs: ["/tmp"]` (en `frontend` añadir `tmpfs: ["/tmp", "/var/cache/nginx", "/var/run"]`).
  5. Probar que todo levante sin errores en local (`docker compose up -d --build`) y en Podman (`podman-compose up -d --build`).
* **Dónde aplicar la solución:**
  * `docker-compose.yml`

---

### Tarea 8: Manifiestos Versionados de Staging y Producción + Verificación SSL Estricta a Wazuh
* **Peso en Rúbrica:** Parte del 20% + Entregable #1 (*`docker-compose.yml` Staging y Production*).
* **El Problema:**
  Solo existe un `docker-compose.yml` genérico; no hay separación formal entre Staging (usado por el pipeline para DAST) y Producción. Además hay que garantizar que en producción nunca haya `VERIFY_SSL=false`.
* **Lo que hay que solucionar:**
  Crear manifiestos separados (o base + overrides) para Staging y Producción, y asegurar que `VERIFY_SSL=True` sea obligatorio en producción.
* **Cómo solucionarlo:**
  1. Mantener `docker-compose.yml` como base o producción, y crear `docker-compose.staging.yml` (pensado para levantar rápido en GitHub Actions con certificados efímeros de prueba y `SEED_EXAMPLE_DATA=true` para que ZAP pueda escanear el sistema real con Nginx).
  2. Verificar que en `vuln-api/app/clients/wazuh_client.py` `VERIFY_SSL` sea `True` por defecto y que en el `.env` de producción del servidor (`grupo3@158.170.12.103:~/vulnapp/.env`) esté `VERIFY_SSL=True` (y `WAZUH_CA_BUNDLE` si el Wazuh del curso usa CA interna).
* **Dónde aplicar la solución:**
  * `docker-compose.yml` (Producción)
  * `docker-compose.staging.yml` (Staging)
  * `.env.example`

---

# BLOQUE 5: PIPELINE CI/CD FAIL-FAST, SAST, SCA, IMAGE SCAN Y DAST

---

### Tarea 9: Stage 1–3 — Secret Scanning (Gitleaks), Unit Tests, SAST (Bandit/Semgrep/Sonar) y SCA (Trivy fs / pip-audit / npm audit)
* **Peso en Rúbrica:** Parte del 20% (*Pipeline CI/CD*) + 15% (*SAST y SCA*).
* **El Problema:**
  No existe escaneo de secretos en la etapa 1, no existe SCA (`pip-audit`, `npm audit`, `Trivy fs`) y el SAST solo depende de SonarCloud sin Bandit/Semgrep ni exportación de reportes JSON/HTML.
* **Lo que hay que solucionar:**
  Crear el pipeline declarativo unificado `.github/workflows/ci-cd.yml` comenzando por las etapas 1, 2 y 3 bajo enfoque **Fail-Fast**.
* **Cómo solucionarlo:**
  1. **Stage 1 (`secret-scan`):** Ejecutar **Gitleaks** (`gitleaks/gitleaks-action@v2`) sobre el historial/commit actual. Si detecta cualquier secreto → `exit 1` inmediato (no corre ninguna etapa posterior).
  2. **Stage 2 (`build-and-unit-tests`):** `needs: [secret-scan]`. Ejecutar `pytest --cov=app --cov-fail-under=80` (Backend) y `npm run test:run` (Frontend) + `npm run build`. Subir artefactos de cobertura.
  3. **Stage 3 (`sast-and-sca`):** `needs: [build-and-unit-tests]`. Ejecutar en paralelo:
     * **SAST:**
       * `bandit -r vuln-api/app -f json -o reports/bandit-report.json --severity-level high` (falla con `exit 1` si hay Altas/Críticas).
       * `SonarSource/sonarqube-scan-action@v5.0.0` con `-Dsonar.qualitygate.wait=true`.
     * **SCA:**
       * `trivy fs --severity HIGH,CRITICAL --exit-code 1 --format json --output reports/trivy-fs-report.json .` (audita `requirements.txt` y `package-lock.json` incluyendo dependencias transitivas).
       * `pip-audit -r vuln-api/requirements.txt` y `npm audit --audit-level=high` (generando reportes JSON).
     * Subir todos los reportes (`reports/`) como artifacts de GitHub Actions (`if: always()`).
* **Dónde aplicar la solución:**
  * `.github/workflows/ci-cd.yml` (nuevo, reemplaza o integra `sonar.yml`)

---

### Tarea 10: Remediación de Hallazgos SAST, SCA e Imágenes Base (0 Críticas/Altas)
* **Peso en Rúbrica:** Requisito bloqueante del 15% (*SAST/SCA*) y 15% (*Contenedores*).
* **El Problema:**
  Al activar Bandit, Trivy fs, `pip-audit`, `npm audit` y Trivy Image Scan con `--exit-code 1` en severidades `HIGH,CRITICAL`, es muy probable que aparezcan vulnerabilidades en paquetes actuales de Python/Node o en la imagen base.
* **Lo que hay que solucionar:**
  Ejecutar los escáneres, corregir todos los hallazgos Críticos y Altos en código y dependencias, y documentar cualquier falso positivo o vulnerabilidad sin parche disponible.
* **Cómo solucionarlo:**
  1. Actualizar paquetes vulnerables en `vuln-api/requirements.txt` (regenerando hashes si corresponde) y en `frontend/package.json` / `package-lock.json` (`npm audit fix`).
  2. Corregir cualquier alerta High/Critical reportada por Bandit o SonarCloud en el código fuente.
  3. Si queda algún hallazgo transitivo sin parche oficial (o falso positivo), documentarlo formalmente en `docs/security-reports/JUSTIFICACION_HALLAZGOS.md` y usar `.trivyignore` con comentario y fecha de expiración solo cuando sea estrictamente justificable.
* **Dónde aplicar la solución:**
  * `vuln-api/requirements.txt`
  * `frontend/package.json` y `frontend/package-lock.json`
  * `docs/security-reports/JUSTIFICACION_HALLAZGOS.md`

---

### Tarea 11: Stage 4–7 — Container Build + Trivy Image Scan + Deploy Staging + OWASP ZAP DAST + Security Quality Gate
* **Peso en Rúbrica:** Parte del 20% (*Pipeline CI/CD*) + 15% (*Image Scan*) + 15% (*DAST*).
* **El Problema:**
  El workflow `zap.yml` actual corre desconectado, levanta `python -m http.server` en vez de Nginx y tiene `|| true` (nunca falla el build). Tampoco existe escaneo de imágenes Docker en CI.
* **Lo que hay que solucionar:**
  Agregar las etapas 4, 5, 6 y 7 al pipeline `.github/workflows/ci-cd.yml` con bloqueo real (`exit 1`).
* **Cómo solucionarlo:**
  1. **Stage 4 (`container-build-and-scan`):** `needs: [sast-and-sca]`.
     * Construir `vulnapp-api:ci` y `vulnapp-frontend:ci` con `docker build`.
     * Escanear ambas imágenes con **Trivy** (`aquasecurity/trivy-action`):
       * `severity: 'CRITICAL,HIGH'`
       * `ignore-unfixed: true` (opcional si hay CVEs de SO sin fix, documentándolo)
       * `exit-code: '1'`
       * Exportar `trivy-api-image.json` y `trivy-frontend-image.json` como artifacts.
  2. **Stage 5 & 6 (`staging-and-dast`):** `needs: [container-build-and-scan]`.
     * Generar certificados autofirmados temporales y levantar el stack completo con `docker compose -f docker-compose.staging.yml up -d --build` (incluyendo **Nginx con cabeceras HTTP** + FastAPI + TimescaleDB).
     * Esperar a que `https://localhost:8103/` y `https://localhost:8103/api/docs` respondan.
     * Ejecutar **OWASP ZAP** (`zap-baseline.py` contra `https://localhost:8103` y `zap-api-scan.py` contra `https://localhost:8103/api/openapi.json`) exportando reportes HTML y JSON.
     * Validar automáticamente con `curl` que las cabeceras `Strict-Transport-Security`, `X-Frame-Options`, `X-Content-Type-Options` y `Content-Security-Policy` estén presentes, y que `/api/vulns` sin token responda `401`.
  3. **Stage 7 (`security-quality-gate`):** `needs: [staging-and-dast]`.
     * Parsear los JSON de ZAP (`zap_api_report.json` y `zap_frontend_report.json`): si existe cualquier alerta con `riskcode == "3"` (High/Critical), terminar con `exit 1`.
     * Consolidar resumen en `$GITHUB_STEP_SUMMARY`.
* **Dónde aplicar la solución:**
  * `.github/workflows/ci-cd.yml`
  * (Opcional: eliminar o deprecar `.github/workflows/sonar.yml` y `.github/workflows/zap.yml` para evitar duplicidad, dejando solo `ci-cd.yml`).

---

### Tarea 12: Stage 8 — Deploy Automatizado a Producción (`grupo3@158.170.12.103`)
* **Peso en Rúbrica:** Parte del 20% (*Pipeline CI/CD*) + 20% (*Despliegue Productivo*).
* **El Problema:**
  Actualmente el despliegue al servidor `158.170.12.103` se hace manualmente por SSH.
* **Lo que hay que solucionar:**
  Agregar el Stage 8 en `.github/workflows/ci-cd.yml` para que, **solo en `push` a `main`** y **solo si el Stage 7 (Security Quality Gate) pasa en verde**, despliegue automáticamente en el servidor de producción usando GitHub Secrets.
* **Cómo solucionarlo:**
  1. Configurar en **GitHub Repository Settings → Secrets and variables → Actions**:
     * `PROD_HOST`: `158.170.12.103`
     * `PROD_USER`: `grupo3`
     * `PROD_SSH_KEY` (o `PROD_SSH_PASSWORD` si el servidor solo permite password).
  2. Agregar Stage 8 (`deploy-production`) con `if: github.ref == 'refs/heads/main' && github.event_name == 'push'` y `needs: [security-quality-gate]`, usando `appleboy/ssh-action@v1` para ejecutar:
     ```bash
     cd ~/vulnapp && git pull origin main && podman-compose down && podman-compose up -d --build
     ```
  3. *(Nota técnica: verificar si GitHub Actions puede alcanzar `158.170.12.103:22` desde internet; si el firewall de la universidad bloquea SSH externo desde GitHub Runners, usar el Jenkins del curso o documentar el job de deploy con `workflow_dispatch`/self-hosted runner).*
* **Dónde aplicar la solución:**
  * `.github/workflows/ci-cd.yml`
  * GitHub Secrets del repositorio

---

# BLOQUE 6: EVIDENCIAS, REPORTES Y VERIFICACIÓN EN PRODUCCIÓN

---

### Tarea 13: Pruebas de Bloqueo del Quality Gate (Ejecución Fallida vs. Exitosa) y Exportación de Reportes
* **Peso en Rúbrica:** Entregables #3 y #4 obligatorios.
* **El Problema:**
  La rúbrica exige demostrar con capturas y logs tanto una **ejecución fallida** (bloqueada por el Quality Gate) como una **ejecución exitosa**, además de entregar los reportes exportados de todas las herramientas.
* **Lo que hay que solucionar:**
  Ejecutar la prueba de fallo controlado en una rama/PR de prueba, capturar las evidencias, luego ejecutar el pipeline limpio en `main` y descargar todos los reportes.
* **Cómo solucionarlo:**
  1. Crear rama `test/quality-gate-demo`, subir un archivo temporal con un secreto falso (ej. una clave AWS ficticia `AKIAIOSFODNN7EXAMPLE`) o un paquete vulnerable conocido, abrir PR y verificar que **Gitleaks / Trivy aborte el pipeline con `exit 1`**. Tomar screenshots y guardar logs.
  2. Cerrar/borrar la rama de prueba.
  3. Hacer merge limpio a `main`, verificar que los **8 Stages pasen en verde** y tomar screenshots.
  4. Descargar de GitHub Actions Artifacts los reportes finales (SAST Bandit/Sonar, SCA Trivy fs/pip-audit/npm-audit, Image Scan Trivy, DAST OWASP ZAP HTML/JSON) y guardarlos en `docs/security-reports/`.
* **Dónde aplicar la solución:**
  * `docs/security-reports/` (reportes + capturas de fallo y éxito)

---

### Tarea 14: Despliegue Final y Recolección de Evidencias de Hardening Operacional en el Servidor
* **Peso en Rúbrica:** Parte del 20% + Entregable #5 (*Entorno Productivo Operativo*).
* **El Problema:**
  Hay que demostrar con evidencia técnica real que el entorno en `https://158.170.12.103/grupo3/` está endurecido.
* **Lo que hay que solucionar:**
  Desplegar la versión final en el servidor y ejecutar los comandos de inspección para documentar las evidencias.
* **Cómo solucionarlo:**
  1. Verificar en `https://158.170.12.103/grupo3/` que el login, Dashboard, filtros, Timeline y conexión Wazuh funcionan correctamente.
  2. Ejecutar en el servidor `grupo3@158.170.12.103` y capturar salida/screenshots de:
     * **Ejecución Non-Root:** `podman exec api id` y `podman exec frontend id` (ninguno debe ser `uid=0(root)`).
     * **Aislamiento de Redes:** `podman inspect db-api --format '{{.NetworkSettings.Networks}}'` (solo `db-net`) y `podman ps` (confirmando que `db-api` no expone puertos al host).
     * **Límites cgroups:** `podman inspect api --format '{{.HostConfig.Memory}} {{.HostConfig.NanoCpus}}'`.
     * **Cabeceras HTTP y TLS:** `curl -kI https://158.170.12.103/grupo3/` mostrando `Strict-Transport-Security`, `Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options` y TLSv1.2/1.3.
     * **Logs JSON:** `podman logs --tail 5 frontend` y `podman logs --tail 5 api` mostrando salida en JSON estructurado.
* **Dónde aplicar la solución:**
  * Servidor `grupo3@158.170.12.103:~/vulnapp`
  * `docs/security-reports/EVIDENCIAS_HARDENING_PROD.md`

---

# PROPUESTA DE REPARTICIÓN DE TAREAS POR INTEGRANTE

Para avanzar en paralelo sin conflictos de Git (*Merge Conflicts*), se recomienda dividir el trabajo en **4 frentes independientes**:

| Integrante / Rol | Tareas Asignadas | Peso Directo en Rúbrica | Archivos que Toca (Sin Colisiones) |
| :--- | :--- | :---: | :--- |
| **Integrante 1: Arquitectura & Threat Modeling** | **Tarea 1** (DFD + Matriz STRIDE)<br>**Tarea 2** (Hipótesis Threat Hunting + PDF)<br>**Tarea 13** (Organizar reportes y evidencias finales) | **15%** + Entregables PDF/Evidencias | `docs/threat-modeling/*`, `docs/security-reports/*` |
| **Integrante 2: Contenedores & Hardening Operacional** | **Tarea 3** (`vuln-api/Dockerfile` multi-stage + non-root)<br>**Tarea 4** (`frontend/Dockerfile` non-root)<br>**Tarea 7** (Redes aisladas + cgroups + `read_only`)<br>**Tarea 8** (Compose Staging/Prod) | **35%** (15% Contenedores + 20% Operacional) | `vuln-api/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `docker-compose.staging.yml` |
| **Integrante 3: Backend, HTTP Hardening & Remediación** | **Tarea 5** (Cabeceras HTTP + Logs JSON Nginx)<br>**Tarea 6** (Pydantic filtros + Logs JSON Backend + Tests)<br>**Tarea 10** (Remediación SAST/SCA en código y dependencias) | **15%** (HTTP Hardening + Validación) + Remediación | `frontend/nginx.conf`, `vuln-api/app/schemas/*`, `vuln-api/app/routers/vulns_router.py`, `vuln-api/app/logging_config.py`, `requirements.txt`, `package.json` |
| **Integrante 4: DevSecOps CI/CD & Deploy** | **Tarea 9** (Pipeline Stages 1–3: Gitleaks, Tests, SAST, SCA)<br>**Tarea 11** (Pipeline Stages 4–7: Trivy Image, Staging, ZAP DAST, Quality Gate)<br>**Tarea 12** (Stage 8: Deploy Producción)<br>**Tarea 14** (Verificación y evidencias en servidor) | **35%** (20% CI/CD + 15% SAST/SCA/DAST) | `.github/workflows/ci-cd.yml`, GitHub Secrets, Servidor `158.170.12.103` |

---

# ORDEN CRONOLÓGICO Y GRAFO DE DEPENDENCIAS TÉCNICAS (14 PASOS)

```text
                       [ GRAFO DE DEPENDENCIAS TÉCNICAS - PEP 2 ]

 ┌──────────────────────────────────┬──────────────────────────────────┬──────────────────────────────────┐
 ▼                                  ▼                                  ▼                                  ▼
[FASE 1: Threat Modeling]   [FASE 2: Contenedores]          [FASE 3: App & HTTP Hardening]    [FASE 4: CI Base]
├── Paso 1: Tarea 1 (DFD +  ├── Paso 3: Tarea 3             ├── Paso 5: Tarea 5               └── Paso 9: Tarea 9
│   Matriz STRIDE)          │   (API Dockerfile Non-Root)   │   (Nginx Headers + Logs JSON)       (Stages 1-3: Gitleaks,
└── Paso 2: Tarea 2         └── Paso 4: Tarea 4             └── Paso 6: Tarea 6                   Tests, SAST, SCA)
    (Threat Hunting + PDF)      (Frontend Dockerfile            (Pydantic Filtros + Logs JSON)           │
                                Non-Root 8080/8443)                    │                                 │
                                       │                               │                                 ▼
                                       └───────────────┬───────────────┘                       [Paso 10: Tarea 10]
                                                       ▼                                       (Remediar hallazgos
                                       [FASE 5: Compose Hardening]                              SAST/SCA a 0 High/Crit)
                                       ├── Paso 7: Tarea 7 (3 Redes + cgroups + read_only)               │
                                       └── Paso 8: Tarea 8 (Staging & Prod Compose + SSL)                │
                                                       │                                                 │
                                                       └────────────────────────┬────────────────────────┘
                                                                                ▼
                                                       [FASE 6: Pipeline Completo & Quality Gate]
                                                       ├── Paso 11: Tarea 11 (Stages 4-7: Trivy Image, Staging, ZAP, Gate)
                                                       └── Paso 12: Tarea 12 (Stage 8: Deploy a Producción)
                                                                                │
                                                                                ▼
                                                       [FASE 7: Evidencias y Entrega Final]
                                                       ├── Paso 13: Tarea 13 (Prueba Fallo vs Éxito + Reportes)
                                                       └── Paso 14: Tarea 14 (Evidencias Hardening en Servidor)
```

---

# CHECKLIST FINAL DE LOS 5 ENTREGABLES EXIGIDOS

Antes de presentar, verificar que tenemos los 5 artefactos completos:

- [ ] **1. Repositorio de Código Fuente (Git):**
  - Código completo frontend + backend con filtros validados y logs JSON.
  - `Dockerfile` (API y Frontend) multi-stage, version-pinned y `non-root`.
  - `docker-compose.yml` (Producción) y `docker-compose.staging.yml` con 3 redes aisladas, cgroups y `read_only`.
  - Pipeline declarativo `.github/workflows/ci-cd.yml` con las 8 etapas Fail-Fast.
- [ ] **2. Informe Técnico de Threat Modeling (PDF):**
  - `docs/threat-modeling/Informe_Threat_Modeling_Grupo3.pdf` con DFD, Matriz STRIDE contextualizada, mitigaciones trazables a código y >= 2 Hipótesis de Threat Hunting.
- [ ] **3. Evidencias del Pipeline CI/CD (Screenshots/Logs):**
  - Ejecución **fallida** provocada por el Security Quality Gate (secret falso o librería vulnerable).
  - Ejecución **exitosa** donde pasan las 8 etapas y despliega a producción.
- [ ] **4. Reportes de Herramientas de Seguridad (`docs/security-reports/`):**
  - SAST (Bandit + SonarCloud), SCA (Trivy fs + pip-audit + npm audit), Image Scanning (Trivy), DAST (OWASP ZAP HTML/JSON) + justificación/remediación de hallazgos.
- [ ] **5. Entorno Productivo Operativo:**
  - URL activa: `https://158.170.12.103/grupo3/`
  - Evidencias de hardening operacional (`non-root`, TLS activo sin bypass a Wazuh, aislamiento de redes Docker/Podman, cgroups, cabeceras HTTP y logs JSON).
