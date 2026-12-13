# Justificación y Registro de Remediación de Hallazgos SAST, SCA e Imágenes Base (PEP 2)

**Proyecto:** VulnApp Wazuh  
**Responsable:** Integrante 3 (Backend, HTTP Hardening & Remediación — Tarea 10)  
**Rama:** `feat/http-hardening-pep2`  
**Objetivo:** Mantener **0 vulnerabilidades Críticas y 0 Altas** en código fuente (SAST), dependencias (SCA) e imágenes de contenedores.

---

## 1. Remediación SCA — Dependencias Frontend (`frontend/package.json` y `package-lock.json`)

Al ejecutar `npm audit` sobre `frontend/` previo a la remediación se detectaron **16 vulnerabilidades (3 Críticas, 5 Altas, 7 Moderadas, 1 Baja)**. Se actualizaron las dependencias directas de desarrollo (`vite`, `vitest`, `@vitest/coverage-v8`) y se reforzó la sección `overrides` en `frontend/package.json` para forzar versiones parcheadas en dependencias transitivas:

| Paquete | Severidad Previa | Advisories Principales | Acción Aplicada | Estado Final |
| :--- | :---: | :--- | :--- | :---: |
| `vitest` | **CRÍTICA** | `GHSA-5xrq-8626-4rwp` (CVSS 9.8), `GHSA-82fw-gwwq-j7x9` | Actualizado de `^4.0.18` a `^4.1.12` | ✅ Remediado |
| `@vitest/coverage-v8` | **CRÍTICA** | Transitiva vía `vitest` | Actualizado de `^4.0.18` a `^4.1.12` | ✅ Remediado |
| `cross-spawn` | **CRÍTICA** | `GHSA-ghv9-86vm-4v8m`, `GHSA-w3gc-668g-rf8f` | Override `>=7.1.1` | ✅ Remediado |
| `vite` | **ALTA** | `GHSA-v2wj-q39q-566r`, `GHSA-p9ff-h696-f583`, `GHSA-587h-7wmj-h5pm` | Actualizado de `^7.3.1` a `^7.3.7` | ✅ Remediado |
| `undici` | **ALTA** | Múltiples GHSAs (`<7.30.1`) | Override `>=7.30.1` | ✅ Remediado |
| `brace-expansion` | **ALTA** | `GHSA-mh99-v99m-4gvg`, `GHSA-qhr7-859c-m2p7`, `GHSA-6j4f-fj2g-mc7p` | Override `>=2.1.7` | ✅ Remediado |
| `browserslist` | **ALTA** | `GHSA-c83g-rgw3-j3cx`, `GHSA-73wf-gq98-2v4g` | Override `>=4.28.7` | ✅ Remediado |
| `js-cookie` | **ALTA** | `GHSA-qjx8-664m-686j` | Override `>=3.0.6` | ✅ Remediado |
| `minimatch`, `glob`, `yaml`, `baseline-browser-mapping`, `esbuild` | Moderada / Baja | Advisories DoS / Path Traversal | Overrides a versiones parcheadas | ✅ Remediado |

---

## 2. Remediación SCA — Dependencias Backend (`vuln-api/requirements.in` y `requirements.txt`)

| Paquete | Severidad Previa | CVE / Advisory | Causa Raíz | Acción Aplicada | Estado Final |
| :--- | :---: | :--- | :--- | :--- | :---: |
| `ecdsa==0.19.2` | **ALTA** (CVSS 7.4) | `CVE-2024-23342` / `GHSA-wj6h-64fc-37mp` (Minerva timing attack) | Dependencia transitiva de `python-jose[cryptography]` (librería sin mantenimiento; upstream de `python-ecdsa` no publicará parche). | Migración de `python-jose[cryptography]` a **`PyJWT>=2.10.0`** en `vuln-api/app/auth.py` y `requirements.in`; eliminación de `passlib[bcrypt]` sin uso; recompilación con `pip-compile --generate-hashes`. | ✅ Eliminado de raíz (0 vulns) |

---

## 3. Remediación SAST — Código Fuente Backend (`vuln-api/app/`)

| Archivo | Regla / CWE | Severidad | Hallazgo | Remediación Aplicada | Estado |
| :--- | :--- | :---: | :--- | :--- | :---: |
| `vuln-api/app/auth.py` | Bandit `B105` / `CWE-798` | **ALTA / Crítica** | Fallback hardcodeado `os.getenv("JWT_SECRET", "dev-secret-key")`. | Eliminado el valor por defecto; validación *fail-fast* (`RuntimeError`) si `JWT_SECRET` no está definido. | ✅ Remediado |
| `vuln-api/app/seed_data.py` | Bandit `B608` / `CWE-89` | Media | Interpolación `f-string` en consulta `text(f"SELECT setval(... FROM {table})")`. | Reemplazado por diccionario estático de sentencias SQL literales (`_SEQUENCE_RESET_QUERIES`). | ✅ Remediado |
| `vuln-api/app/routers/vulns_router.py` | `CWE-209` (Information Disclosure) | Media | Exposición directa de `str(e)` al cliente en `POST /vulns/sync-all`. | Registro del error completo mediante `logger.exception(...)` en JSON y respuesta controlada al cliente. | ✅ Remediado |
| `vuln-api/app/clients/wazuh_client.py` | `CWE-532` / Hardening | Baja | Uso de `print(...)` volcando `resp.text` crudo y `DOMAINS_ALLOWLIST` sin `.strip()`. | Reemplazo por logging JSON estructurado sin volcar cuerpo de respuesta y sanitización con `.strip()`. | ✅ Remediado |

---

## 4. Política para Vulnerabilidades sin Parche en Imágenes Base (`ignore-unfixed: true`)

En el Stage 4 del pipeline (`.github/workflows/ci-cd.yml`), el escaneo de imágenes Docker (`Trivy Image`) se ejecuta sobre `python:3.12-slim-bookworm` (con `apt-get upgrade -y`) y `nginxinc/nginx-unprivileged:1.27-alpine` (con `apk upgrade --no-cache`) utilizando `ignore-unfixed: true`:

* **Justificación técnica:** Los mantenedores de Debian Bookworm y Alpine Linux marcan ciertos CVEs heredados de librerías del sistema base como `will_not_fix` o `unfixed` cuando no son explotables en la configuración mínima del contenedor o no existe aún versión corregida disponible en los repositorios oficiales.
* **Controles compensatorios activos:** Ejecución estricta `non-root` (`UID 10001` en API y `UID 101` en Frontend), `read_only: true` en el sistema de archivos raíz, `cap_drop: [ALL]`, `no-new-privileges:true`, aislamiento en 3 redes (`frontend-net`, `backend-net`, `db-net` interna) y actualización de paquetes del SO en cada build.
