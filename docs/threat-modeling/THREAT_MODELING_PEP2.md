# Threat Modeling — VulnApp + Wazuh (Grupo 3)

**Bloque 1 · PEP2 DevOps/SecOps**  
**Alcance:** arquitectura de VulnApp desplegada en `https://158.170.12.103/grupo3/`, con el proxy compartido de la universidad, las tres redes de contenedores y el consumo del Wazuh Indexer.

> **Estado:** DFD, fronteras de confianza, matriz STRIDE e hipótesis de Threat Hunting completados. Este documento es el informe final del Bloque 1.

---

## 1. Resumen ejecutivo

VulnApp es una aplicación Vue + FastAPI que consolida vulnerabilidades provenientes del **Wazuh Indexer**. El acceso de usuarios se realiza exclusivamente a través del proxy compartido de la universidad, bajo el prefijo **`/grupo3`**. El proxy enruta hacia el Nginx propio de la aplicación en el puerto **8103**; ese Nginx sirve la SPA y proxya `/api` hacia la API FastAPI en la red interna. La API valida JWT/RBAC, consulta TimescaleDB por TLS y consulta el Indexer con HTTPS + Basic Auth y scroll.

El DFD separa explícitamente:

- El **proxy compartido** (infraestructura de la universidad) del **Nginx de VulnApp**.
- El **plano de aplicación** (usuarios → proxy → frontend → API → DB/Indexer) del **plano de gestión** (VPN + Jenkins → host → contenedores).
- Las **tres redes** `frontend-net`, `backend-net` y `db-net` (interna).
- Los **secretos** (`.env`, `JWT_SECRET`, `ENCRYPTION_KEY`, password de BD y certificados TLS) como un almacén del host, no como un proceso.

El análisis STRIDE identifica **17 amenazas**: **2 mitigadas**, **11 parciales** y **4 gaps**. Tras el PR #41, el sync individual y el cambio de conexiones exigen `admin`, `JWT_SECRET` falla al arrancar si falta, los logs de Nginx y Uvicorn son JSON y Nginx aplica CSP/HSTS/nosniff. Los riesgos residuales se concentran en el scope por `tags` (I-01), el listado de usuarios/conexiones (I-02), `allow_empty` en el sync (E-01), la credencial default del administrador (S-01) y la falta de validación TLS en TB-1/TB-3. La matriz no copia las mitigaciones que la rúbrica describe como existentes: las contrasta con el código y marca lo que realmente falta.

Las hipótesis **H-01** (compromiso de cadena de suministro) y **H-02** (abuso de filtrado para SSRF/exfiltración) están en la sección 8, con IoCs, consultas y reglas propuestas. La telemetría base ya existe (logs JSON), pero faltan actor, `request_id` y una salida persistente para consultas; por eso las reglas se marcan como diseño hasta completar R-01/R-02.

---

## 2. Supuestos y límites

1. **Único ingress:** `https://158.170.12.103/grupo3/`. El root `/` no sirve la aplicación (pantalla en blanco); el build usa `VITE_BASE=/grupo3/` y `VITE_API_URL=/grupo3/api`.
2. **Proxy compartido:** enruta `/grupo3` hacia el Nginx de VulnApp en `:8103`. Se asume que quita el prefijo `/grupo3` antes de reenviar; si no lo hace, el `location` del Nginx de VulnApp debe ajustarse.
3. **Puertos publicados:** el `docker-compose.yml` publica `8103:8443` y `8113:8080`. No se pudo verificar el firewall del host; se asume que no están expuestos fuera de la VPN. Si lo están, TB-1 se puede saltar accediendo directo a `https://158.170.12.103:8103/api/...`. La recomendación es bind a `127.0.0.1` o regla de firewall explícita.
4. **Redes:** producción usa el `docker-compose.yml` endurecido con `frontend-net`, `backend-net` y `db-net` (`internal: true`). No se modela el `prod_config` de red única.
5. **Wazuh:** VulnApp solo consume el **Indexer** (`wazuh-states-vulnerabilities-*`). No llama a la API del Manager ni a los agentes; esos componentes se muestran como contexto externo.
6. **Base de datos:** la conexión usa `sslmode=require`. Cifra el tránsito, pero **no verifica el certificado del servidor**; `verify-full` + CA queda como mejora.
7. **Motor de sincronización:** `wazuh_sync_service.py` es un módulo del proceso de la API (no un contenedor separado). El scroll lo ejecuta la API con `wazuh_client.py`; el motor recibe `raw_vulns`, normaliza, compara y persiste.
8. **Auditoría:** no existe colector externo. La rúbrica pide logs JSON (Nginx + Uvicorn) y `vulnerability_history`, no un SIEM. El repo ya configura logs JSON en Nginx y Uvicorn y registra `sync_logs` con actor; sigue sin escribir `user_interactions` y `vulnerability_history` no guarda actor ni `request_id`; se documenta como brecha parcial en la matriz.
9. **Proxy compartido (supuesto de operación):** se asume que no valida el certificado del backend, no aplica WAF y no tiene rate limiting; `proxy_ssl_verify off`. TB-1 queda como una frontera TLS sin autenticación del servidor. El responsable de operación indicó que el proxy “no bloquea ni valida nada”, pero no se dispone de su configuración.
10. **Secretos de producción:** el `.env` real tiene valores distintos a `.env.example`; `JWT_SECRET` no es `change-me` y `auth.py:16-18` falla al arrancar si falta, sin fallback. Los secretos siguen montados como `.env` y certificados en el host (D2/TB-7), fuera de Git.
11. **Roles:** el backend solo diferencia `admin` de no-admin. `analyst`, `viewer` y `auditor` son etiquetas; el control efectivo de alcance son los `tags`, y hoy ese control falla abierto cuando el usuario no tiene tags.
12. **Despliegue:** el pipeline Jenkins de la VPN universitaria es el mecanismo de despliegue. Accede por SSH a `grupo3@158.170.12.103` y ejecuta el redeploy sobre `~/vulnapp`; no se modela la configuración del controller ni la gestión de sus credenciales.

---

## 3. DFD

### 3.1 Nivel 0 — Contexto

![DFD Nivel 0 — Contexto de VulnApp + Wazuh](dfd_nivel0.png)

**Fuentes editables:**

- [`DFDNivel0.drawio`](DFDNivel0.drawio) — draw.io del contexto.
- [`DFDNivel0.mmd`](DFDNivel0.mmd) — Mermaid del contexto.

<details>
<summary>Ver código Mermaid del Nivel 0</summary>

```mermaid
flowchart LR
  U["E1 / E2 · Usuarios<br/>admin · analyst · viewer · auditor"] <-->|"TB-0 · HTTPS /grupo3"| P0["P0 · Proxy compartido<br/>Nginx universidad · /grupo3"]
  P0 <-->|"TB-1 · HTTPS :8103"| V["VulnApp<br/>P1 Frontend · P2 API · P3 sync<br/>D1 TimescaleDB · D2 secretos"]
  V <-->|"TB-4 · HTTPS + Basic Auth<br/>scroll / vulnerabilidades"| I["E3 · Wazuh Indexer<br/>wazuh-states-vulnerabilities-*"]
  M["E4 · Wazuh Manager<br/>API no consumida"] -->|"índice"| I
  A["E5 · Wazuh Agents<br/>eventos de seguridad"] -->|"eventos"| M
  J["E6 · Jenkins<br/>VPN universidad · pipeline"] -.->|"TB-5 · VPN + Jenkins"| V

  classDef user fill:#fff2cc,stroke:#d6b656,stroke-width:1.5px
  classDef proc fill:#dae8fc,stroke:#6c8ebf,stroke-width:1.5px
  classDef sys fill:#dae8fc,stroke:#1f4e79,stroke-width:2px
  classDef ext fill:#f8cecc,stroke:#b85450,stroke-width:1.5px
  class U user
  class P0 proc
  class V sys
  class I,M,A,J ext
```

</details>

### 3.2 Nivel 1 — DFD con fronteras

![DFD Nivel 1 — VulnApp + Wazuh](dfd_vulnapp.png)

**Fuentes editables:**

- [`DFDDiagram.drawio`](DFDDiagram.drawio) — draw.io, con IDs `E*`, `P*`, `D*`, `F*`.
- [`DFDDiagram.mmd`](DFDDiagram.mmd) — Mermaid, para revisión rápida en Git/Markdown.

<details>
<summary>Ver código Mermaid del Nivel 1</summary>

```mermaid
flowchart LR
  subgraph CLIENT["Clientes / red externa - no confiable"]
    U1["E1 · Usuario Administrador<br/>rol admin"]
    U2["E2 · Usuario Analista / Viewer / Auditor<br/>analyst · viewer · auditor"]
  end

  subgraph UNI["Red universitaria / VPN"]
    PROXY("P0 · Proxy inverso Nginx compartido<br/>TLS · /grupo3 → :8103")
    JENKINS["E6 · Jenkins (VPN universidad)<br/>pipeline de despliegue"]

    subgraph HOST["Host 158.170.12.103"]
      subgraph FEZ["frontend-net"]
        FE("P1 · Frontend Nginx + SPA Vue<br/>TLS 8103→8443 · HTTP 8113→8080<br/>base /grupo3/")
      end

      subgraph APIZ["backend-net"]
        API("P2 · API FastAPI<br/>auth · users · vulns · wazuh-connections")
        SYNC("P3 · wazuh_sync_service.py<br/>módulo de P2 · mismo proceso API")
      end

      subgraph DBZ["db-net - internal"]
        DB[("D1 · TimescaleDB / PostgreSQL 15<br/>users · wazuh_connections · sync_logs<br/>wazuh_vulnerabilities · vulnerability_history<br/>vulnerability_events")]
      end

      SEC["D2 · Config / Secretos<br/>.env · JWT_SECRET · ENCRYPTION_KEY<br/>DB password · TLS certs"]
      DEPLOY["P4 · Despliegue remoto Jenkins<br/>SSH grupo3 · ~/vulnapp<br/>git fetch/reset · redeploy"]
      OTHER["Otros proyectos / workloads<br/>TB-6 · host compartido"]
    end

    subgraph WZ["Enclave Wazuh - externo"]
      IDX["E3 · Wazuh Indexer REST API<br/>wazuh-states-vulnerabilities-*"]
      MGR["E4 · Wazuh Manager API<br/>no consumido por VulnApp"]
      AG["E5 · Wazuh Agents"]
    end
  end

  U1 <-->|"TB-0 · HTTPS /grupo3<br/>login · JWT · filtros"| PROXY
  U2 <-->|"TB-0 · HTTPS /grupo3<br/>JWT · filtros"| PROXY
  PROXY <-->|"TB-1 · HTTPS /grupo3 → :8103"| FE
  FE <-->|"TB-2 · HTTP/JSON /api<br/>JWT Bearer · filtros"| API
  API <-->|"TB-3 · SQL TLS<br/>sslmode=require"| DB
  SEC -->|"TB-7 · env/secretos<br/>JWT_SECRET · ENCRYPTION_KEY · DATABASE_URL"| API
  SEC -.->|"TB-7 · TLS cert/key"| FE
  SEC -.->|"TB-7 · TLS cert/key"| DB
  API <-->|"TB-4 · HTTPS + Basic Auth<br/>scroll / vulnerabilidades"| IDX
  API -->|"raw_vulns"| SYNC
  SYNC -->|"normaliza · diff · historial/eventos · sync_logs"| DB
  MGR -->|"índice de vulnerabilidades"| IDX
  AG -->|"eventos"| MGR
  JENKINS -.->|"TB-5 · VPN + Jenkins<br/>SSH 22/TCP · usuario grupo3"| DEPLOY
  DEPLOY -.->|"despliegue"| FE
  DEPLOY -.->|"despliegue"| API
  DEPLOY -.->|"despliegue"| DB
  OTHER ---|"TB-6 · host compartido"| DEPLOY

  style CLIENT fill:#fafafa,stroke:#666,stroke-width:2px,stroke-dasharray: 6 4
  style UNI fill:#eef4fb,stroke:#1f4e79,stroke-width:2px,stroke-dasharray: 6 4
  style HOST fill:#fff7e6,stroke:#b45f06,stroke-width:2px,stroke-dasharray: 6 4
  style FEZ fill:#e8f0fe,stroke:#6c8ebf,stroke-width:1.5px
  style APIZ fill:#e6f4ea,stroke:#38761d,stroke-width:1.5px
  style DBZ fill:#f3e8fd,stroke:#674ea7,stroke-width:1.5px
  style WZ fill:#f3f3f3,stroke:#999,stroke-width:2px,stroke-dasharray: 4 3

  classDef user fill:#fff2cc,stroke:#d6b656,stroke-width:1.5px
  classDef proc fill:#dae8fc,stroke:#6c8ebf,stroke-width:1.5px
  classDef store fill:#d5e8d4,stroke:#82b366,stroke-width:1.5px
  classDef ext fill:#f8cecc,stroke:#b85450,stroke-width:1.5px
  classDef infra fill:#e1d5e7,stroke:#9673a6,stroke-width:1.5px,stroke-dasharray: 4 3
  classDef secret fill:#ffe6cc,stroke:#d79b00,stroke-width:1.5px
  classDef out fill:#f5f5f5,stroke:#999,stroke-width:1px,stroke-dasharray: 4 3
  class U1,U2 user
  class FE,API,SYNC proc
  class DB store
  class IDX,MGR,AG,JENKINS ext
  class PROXY,DEPLOY infra
  class SEC secret
  class OTHER out
```

</details>

---

## 4. Elementos del DFD

| ID | Tipo | Elemento | Zona / notas |
|---|---|---|---|
| **E1** | Entidad externa | Usuario Administrador | Cliente/VPN. Login, CRUD de usuarios, CRUD de conexiones Wazuh, sync. |
| **E2** | Entidad externa | Usuario Analista / Viewer / Auditor | Cliente/VPN. Dashboard, filtros, timeline; alcance por `tags`. |
| **E6** | Entidad externa | Jenkins (VPN universidad) | Red universitaria/VPN. Pipeline CI/CD que despliega contra `grupo3@158.170.12.103` y `~/vulnapp`. |
| **P0** | Proceso | Proxy inverso Nginx compartido | Red universitaria, fuera del límite de VulnApp. TLS, `/grupo3`, forward a `:8103`. |
| **P1** | Proceso | Frontend Nginx + SPA Vue | `frontend-net` + `backend-net`. Estáticos, TLS 8103→8443, redirect 8113→8080, proxy `/api`. |
| **P2** | Proceso | API FastAPI | `backend-net` + `db-net`. `/auth`, `/users`, `/vulns`, `/wazuh-connections`; JWT/RBAC. |
| **P3** | Proceso | Motor de Evolución Temporal | `wazuh_sync_service.py`, módulo del proceso de P2. Normaliza, compara y persiste historial/eventos y `sync_logs`. |
| **P4** | Proceso | Despliegue remoto Jenkins | Host. Ejecuta por SSH `git fetch/reset` y el redeploy del stack en `~/vulnapp`; no es runtime de la aplicación. |
| **D1** | Almacén | TimescaleDB / PostgreSQL 15 | `db-net` interna. `users`, `wazuh_connections`, `wazuh_vulnerabilities`, `vulnerability_history`, `vulnerability_events`, `sync_logs`; `user_interactions` sin escritura. |
| **D2** | Almacén | Config / Secretos | Host. `.env`, `JWT_SECRET`, `ENCRYPTION_KEY`, password de BD y certificados TLS; mounts read-only. |
| **E3** | Entidad externa | Wazuh Indexer REST API | Enclave Wazuh. `wazuh-states-vulnerabilities-*`; HTTPS Basic Auth; scroll. |
| **E4** | Entidad externa | Wazuh Manager API | Enclave Wazuh. Alimenta el Indexer; **sin flujo directo desde VulnApp**. |
| **E5** | Entidad externa | Wazuh Agents | Enclave Wazuh. Envían eventos al Manager; fuera de alcance. |

---

## 5. Flujos de datos

| ID | Ruta | Datos / control |
|---|---|---|
| **F1** | E1 → P0 | HTTPS `/grupo3`; login `username/password`, JWT, filtros (`agent`, CVE, severidad, paquete, fechas), paginación. |
| **F1B** | E2 → P0 | HTTPS `/grupo3`; JWT, filtros y consultas de solo lectura según rol/tags. |
| **F2** | P0 → P1 | HTTPS `:8103`; estáticos y `/api`; el proxy enruta `/grupo3`. |
| **F3** | P1 → P2 | JSON `/api`; JWT Bearer; RBAC y `tags`. |
| **F4** | P2 ↔ D1 | SQL TLS `sslmode=require`; usuarios, conexiones, vulnerabilidades, historial, eventos y `sync_logs`. |
| **F5A** | D2 → P1 | Certificado y clave TLS del Nginx de VulnApp. |
| **F5B** | D2 → P2 | `.env`, `JWT_SECRET`, `ENCRYPTION_KEY`, `DATABASE_URL`, CA de Wazuh. |
| **F5C** | D2 → D1 | Certificado y clave TLS de PostgreSQL. |
| **F6** | P2 ↔ E3 | HTTPS Basic Auth; `_search?scroll=2m`, `_search/scroll`; JSON de vulnerabilidades. |
| **F7** | E1 → P2 → D1/E3 | `indexer_url`, `wazuh_user`, `wazuh_password`; validación de allowlist; test de conexión; cifrado Fernet. |
| **F8** | P2/P3 → D1 | Normalización/diff; `vulnerability_history`, `vulnerability_events` y `sync_logs`; persistencia de eventos en background. |
| **F9** | E6 → P4 → P1/P2/D1 | Jenkins (VPN) → SSH `grupo3` → `~/vulnapp`; sync, verificación TLS, redeploy y health check. |
| **F10** | E4 → E3 | Índice de vulnerabilidades; externo, fuera de VulnApp. |
| **F11** | E5 → E4 | Eventos de agentes; externo, fuera de VulnApp. |

---

## 6. Fronteras de confianza

| ID | Frontera | Mapeo rúbrica | Nota |
|---|---|---|---|
| **TB-0** | Cliente/VPN ↔ proxy compartido | Parte de #1 | TLS/VPN; el cliente no es confiable. |
| **TB-1** | Proxy compartido ↔ Nginx de VulnApp (`frontend-net`) | **#1** | HTTPS `:8103`; prefijo `/grupo3`; P0 fuera del límite de VulnApp y **sin validación TLS** (supuesto de operación). Frontera más débil del diseño. |
| **TB-2** | Nginx de VulnApp ↔ API (`backend-net`) | **#2** | JSON, JWT Bearer, filtros. |
| **TB-3** | API ↔ TimescaleDB (`db-net` interna) | **#3** | SQL TLS `sslmode=require`. |
| **TB-4** | API ↔ Wazuh Indexer | **#4** | HTTPS, Basic Auth, CA/verify, allowlist. |
| **TB-5** | VPN + Jenkins ↔ host/contenedores | Contexto | Plano de despliegue, no tráfico de la aplicación. |
| **TB-6** | Host compartido/otros proyectos ↔ VulnApp | Contexto | Aislamiento por redes y cgroups. |
| **TB-7** | Secretos/configuración ↔ consumidores | Contexto | `.env`, claves y certificados TLS. |

La rúbrica pide cuatro fronteras; la #1 se desdobla en **TB-0 + TB-1** para no tratar el proxy compartido como confiable. TB-5, TB-6 y TB-7 son contexto de despliegue y se incluyen para que la matriz STRIDE no asuma que “estar dentro de la VPN” equivale a estar autorizado.

TB-1 es la frontera más débil: se asume que P0 no valida el certificado de P1, no aplica WAF ni rate limiting, y el compose publica `8103/8113` en el host. La matriz la trata como no confiable y recomienda `proxy_ssl_verify on` con CA interna, bind a `127.0.0.1` y firewall explícito.

---

## 7. Matriz STRIDE

### 7.1 Criterios

- **Cobertura:** cada fila referencia un elemento o frontera del DFD (`P*`, `D*`, `TB-*`, `F*`).
- **Estado:** **Mitigado** = control implementado y efectivo para la amenaza; **Parcial** = el control existe pero tiene una condición o brecha; **Gap** = no hay control efectivo.
- **Riesgo residual:** se evalúa después de los controles actuales, no el riesgo teórico. Escala Alto / Medio / Bajo.
- **Trazabilidad:** archivo y línea del repositorio. Las rutas de backend son relativas a `vuln-api/app/`; las de frontend, a `frontend/src/`; `frontend/nginx.conf`, `docker-compose.yml` y `db-init/` son relativas a la raíz del repo. Cuando el control está fuera del repo (proxy, firewall, SSH) se indica como configuración externa y se contrasta con el supuesto de operación.

### 7.2 Matriz

| ID | Categoría | Elemento / TB | Amenaza | Impacto | Control actual (trazable) | Estado | Residual |
|---|---|---|---|---|---|---|---|
| **S-01** | Spoofing | P2 · TB-0/TB-2 · F1/F3 | `admin/admin` se crea en el primer arranque; un atacante que llega antes del cambio toma la cuenta y cambia la contraseña. | Alto | `main.py:55-82` crea `admin/admin`; `auth.py:66-72` obliga el cambio antes del resto; `auth_router.py:65-115` exige contraseña fuerte. No hay password aleatoria ni límite de login por IP; el diccionario es por username y en memoria (`auth_router.py:22-56`). | **Parcial** | Alto |
| **S-02** | Spoofing | P1/P2 · TB-2 · F3 | XSS o extensión maliciosa lee `localStorage.token`; el JWT HS256 dura 60 min y no se puede revocar. | Alto | `Login.vue:72-80` guarda token y rol en `localStorage`; `authInterceptor.js:3-10` lo envía; `auth.py:31-35` firma HS256/60 min; `nginx.conf:31-36` añade CSP, pero no hay cookie HttpOnly ni revocación. | **Parcial** | Medio |
| **S-03** | Spoofing | P2 · TB-2 · F3 | Si falta `JWT_SECRET`, el proceso podría firmar tokens con un valor conocido del repositorio. | Alto | `auth.py:16-18` falla al arrancar si `JWT_SECRET` no existe; `.env` de producción con valor distinto de `change-me`; el compose inyecta el entorno (`docker-compose.yml:40-43`). Ya no hay fallback `dev-secret-key`. | **Mitigado** | Bajo |
| **T-01** | Tampering | P0→P1 (TB-1) y P2→D1 (TB-3) · F2/F4 | Se asume que el proxy no valida el certificado self-signed de `:8103` y `sslmode=require` no verifica el certificado de PostgreSQL; un MITM puede interceptar o alterar tráfico. | Alto | `nginx.conf:22-24` certificado self-signed; `docker-compose.yml:43` `sslmode=require`; `db-net` interna (`docker-compose.yml:102-104`); proxy sin `proxy_ssl_verify` (supuesto de operación). | **Gap** | Medio |
| **T-02** | Tampering | D1 · TB-3 · F4/F8 | Un admin comprometido o un error borra `wazuh_connections` y con ello `vulnerability_history` y `wazuh_vulnerabilities`; no hay trigger que impida UPDATE/DELETE. | Medio | `wazuh_router.py:189-219` borra historial y vulnerabilidades; `db-init/10-init.sql:71-77` sin trigger; eventos con FK `ON DELETE SET NULL` (`10-init.sql:83-84`). | **Gap** | Medio |
| **T-03** | Tampering | P2↔E3 · TB-4 · F6 | La allowlist solo compara `hostname`; acepta `http://` (Basic Auth en claro) y sigue redirecciones, lo que permite SSRF hacia hosts no allowlisted. | Alto | `wazuh_client.py:21-23` allowlist de hostname; `:26-30` Basic Auth; `:61,76-85,97-103,127-132` usan `verify` pero no `allow_redirects=False`; sin política de egreso. | **Parcial** | Medio |
| **T-04** | Tampering | P2/D1 · TB-3 · F3/F4 | Payloads en `agent`, `cve`, `search`, etc. alteran el SQL. | Alto | SQLAlchemy ORM parametrizado (`vulns_router.py:220-230`); `_escape_like` (`:342-343`); `sort_by` allowlist (`:248-275`); validación Pydantic (`vuln_schemas.py:97-171`); sin SQL crudo con input. | **Mitigado** | Bajo |
| **R-01** | Repudiation | P1/P2 · TB-0/TB-1/TB-2 · F1-F3 | No se registran login, CRUD de usuarios/conexiones ni sync con usuario, rol y acción; `user_interactions` existe pero no se escribe. | Medio | `logging_config.py:20-63` y `main.py:102-119` emiten JSON con método, ruta, estado, IP y duración; `nginx.conf:3-4` define access log JSON. Faltan `user`, `role`, `action` y `request_id`; `user_interactions` solo se borra (`users_router.py:98-101`). | **Parcial** | Medio |
| **R-02** | Repudiation | D1/P2 · TB-3 · F4/F8/F9 | `vulnerability_history` no guarda actor, IP ni request ID; no se puede atribuir un cambio de rol o borrado de conexión. | Medio | `sync_logs` guarda usuario y conexión (`10-init.sql:99-109`; `wazuh_router.py:50-71,292-303`; `vulns_router.py:68-79`); `vulnerability_history` no tiene actor (`10-init.sql:71-77`) y su lectura no lo devuelve (`vulns_router.py:429-455`); el borrado de conexión no deja evento de auditoría (`wazuh_router.py:189-219`). | **Parcial** | Medio |
| **I-01** | Information Disclosure | P2 · TB-2 · F3 | Un viewer/analyst con `tags=[]` ve todas las vulnerabilidades; `/vulns/events` y `/vulns/{id}/history` no aplican tags. | Alto | Filtro solo si `current_user.tags` es truthy (`vulns_router.py:161-180`); eventos sin filtro (`:361-426`); historial sin filtro (`:429-455`); usuario nuevo con `tags=[]` (`users_router.py:36-43`). | **Gap** | Alto |
| **I-02** | Information Disclosure | P2 · TB-2 · F3 | Cualquier usuario autenticado lista todos los usuarios y todas las conexiones Wazuh con `indexer_url` y `wazuh_user`. | Medio | `users_router.py:49-60` usa `get_current_user_enforcing_password_change`, no admin; `wazuh_router.py:100-117` igual y devuelve URL/usuario; sin redacción. | **Gap** | Medio |
| **I-03** | Information Disclosure | P1/P2 · TB-1/TB-2 | `/api/docs` expuesto y errores/logs con detalles internos; los headers ya existen, pero no cubren la documentación ni todos los errores. | Medio | `nginx.conf:30-36` aplica CSP/HSTS/X-Frame-Options/nosniff/Referrer-Policy; `main.py:94` mantiene docs por defecto; `wazuh_client.py:104-109,116-119,133-146` registra URL y error; `vulns_router.py:86-110` devuelve errores genéricos. | **Parcial** | Bajo |
| **D-01** | Denial of Service | P2 · TB-0/TB-2 · F1 | Fuerza bruta distribuida sin límite por IP; 5 intentos bloquean una cuenta válida; el diccionario es en memoria y no se comparte entre workers; el proxy no limita. | Medio | `auth_router.py:22-56` (dict por username, 15 min); bcrypt (`auth.py:22-29`); sin rate limit por IP ni en proxy (supuesto de operación). | **Parcial** | Medio |
| **D-02** | Denial of Service | P2/E3/D1 · TB-2/TB-3/TB-4 · F4/F6 | Scroll de 5000 por lote, timeout 300 s y sin tope total; `sync-all` recorre todas las conexiones; un admin puede lanzar sync repetidos. | Medio | `wazuh_client.py:48-56,61,76-85`; `vulns_router.py:47-52`; `wazuh_router.py:244-252`; cgroups `docker-compose.yml:15-16,51-52,82-83`; sin rate limit de sync. | **Parcial** | Medio |
| **E-01** | Elevation of Privilege | P2/D1 · TB-2/TB-3 · F3/F4/F8 | `allow_empty=true` salta la protección y marca como `RESOLVED` todo lo activo que Wazuh no devuelva; el sync ya es admin-only, pero un admin comprometido o un error puede vaciar el inventario. | Alto | `wazuh_router.py:244-252` exige `require_admin`; `:249` sigue exponiendo `allow_empty`; `wazuh_sync_service.py:206-213` omite la protección; tests `tests/test_api.py:204-214` (403 viewer) y `:598-606` (409 payload vacío). | **Parcial** | Bajo |
| **E-02** | Elevation of Privilege | P2/P1 · TB-2 · F3 | `role or "admin"` convierte un rol vacío o nulo en admin; solo se aplica admin vs no-admin; analyst/viewer/auditor son equivalentes; el frontend confía en `localStorage.role`. | Medio | `auth.py:75-84` fallback admin; `users_router.py:21,57`; `models/user.py:18` default viewer; `require_role` solo admin; UI `App.vue:109-114`, `router/index.js:72-73`. | **Parcial** | Medio |
| **E-03** | Elevation of Privilege | P1/P2/D1 · TB-5/TB-6 | Escape de contenedor al host compartido; el usuario SSH del pipeline Jenkins es root-equivalente; montajes de TLS/`.env`. | Alto | API non-root `vuln-api/Dockerfile:22-31`; frontend UID 101 `frontend/Dockerfile:28`; `cap_drop: ALL`, `no-new-privileges`, `read_only` (`docker-compose.yml:17-20,53-59,84-92`); sin docker socket; credenciales SSH del pipeline root-equivalentes (TB-5). | **Parcial** | Medio |

### 7.3 Resumen por categoría

| Categoría | IDs | Mitigado | Parcial | Gap |
|---|---|---:|---:|---:|
| Spoofing | S-01…S-03 | 1 | 2 | 0 |
| Tampering | T-01…T-04 | 1 | 1 | 2 |
| Repudiation | R-01…R-02 | 0 | 2 | 0 |
| Information Disclosure | I-01…I-03 | 0 | 1 | 2 |
| Denial of Service | D-01…D-02 | 0 | 2 | 0 |
| Elevation of Privilege | E-01…E-03 | 0 | 3 | 0 |
| **Total** | **17** | **2** | **11** | **4** |

### 7.4 Contraste con la rúbrica

La rúbrica describe varias mitigaciones en presente. Este es el estado verificable tras el PR #41:

| Categoría | Lo que afirma la rúbrica | Estado real | Evidencia |
|---|---|---|---|
| Spoofing | JWT firmado con `JWT_SECRET` fail-fast, Fernet y TLS | El JWT se firma y `JWT_SECRET` **sí** falla rápido si falta; Fernet existe. TLS sigue con certificado self-signed y el proxy no valida el backend. | `auth.py:16-18`; `crypto.py:5-7`; `nginx.conf:22-24` |
| Tampering | TLS, `db-net`, historial inmutable y `409` anti-borrado | TLS y `db-net` sí; el historial se borra con la conexión; el `409` solo protege un sync vacío. | `wazuh_router.py:189-219,308-319`; `10-init.sql:71-77` |
| Repudiation | Logs JSON de Nginx/Uvicorn con usuario/IP/acción + `vulnerability_history` | Los logs JSON y `sync_logs` ya existen; faltan `user`/`role`/`action`/`request_id` en la API, `user_interactions` no se escribe y el historial no tiene actor. | `nginx.conf:3-4`; `logging_config.py:20-63`; `main.py:102-119`; `10-init.sql:71-77,99-109` |
| Information Disclosure | CSP/HSTS/nosniff, errores controlados y `.env` fuera de Git | Los headers ya están; `.env` sigue ignorado; Swagger continúa expuesto y los logs registran URL/error del Indexer. | `.gitignore:1-7`; `nginx.conf:30-36`; `main.py:94`; `wazuh_client.py:104-109,116-119,133-146` |
| Denial of Service | Paginación, cgroups y rate limiting | Paginación y cgroups sí; el rate limit es en memoria, por usuario y no se comparte; el proxy no limita. | `vulns_router.py:97-99`; `docker-compose.yml:15-16,51-52,82-83`; `auth_router.py:22-56` |
| Elevation of Privilege | RBAC, tags y cambio obligatorio de contraseña | RBAC, sync admin-only y cambio de contraseña sí; los tags fallan abierto, `allow_empty` sigue disponible y `role or "admin"` persiste. | `auth.py:66-84`; `vulns_router.py:161-180`; `wazuh_router.py:244-252` |

### 7.5 Plan de remediación priorizado

| Prioridad | IDs | Acción | Destino |
|---|---|---|---|
| **P0** | I-01, I-02 | Helper único de scope por tags, deny-by-default; aplicarlo a `/vulns`, `/events` y `/{id}/history`; `require_admin` en listados de usuarios/conexiones o redactar URL/usuario. | `vulns_router.py`, `users_router.py`, `wazuh_router.py` |
| **P0** | S-01 | Password inicial aleatoria o `ADMIN_INITIAL_PASSWORD` obligatoria; no crear `admin/admin` en el arranque. | `main.py` |
| **P0** | T-01 | `proxy_ssl_verify on` + CA interna o certificado válido; `sslmode=verify-full` + CA; bind de `8103/8113` a `127.0.0.1` o firewall explícito. | Proxy (externo), `docker-compose.yml`, PostgreSQL |
| **P1** | E-01 | Eliminar `allow_empty` del API o exigir confirmación explícita y auditoría; conservar el `require_admin` y el `409` para payload vacío. | `wazuh_router.py`, `wazuh_sync_service.py` |
| **P1** | R-01, R-02 | Añadir `user`, `role`, `action`, `request_id` a los logs; escribir `user_interactions`; añadir actor/`request_id` a `vulnerability_history` y auditar el borrado de conexiones. | `logging_config.py`, `main.py`, `models/`, `wazuh_router.py` |
| **P1** | T-02 | Historial append-only o soft delete; trigger `BEFORE UPDATE OR DELETE`; FK `ON DELETE RESTRICT`. | `db-init/10-init.sql`, `wazuh_router.py` |
| **P1** | T-03 | Exigir `https`, `allow_redirects=False`, resolver y fijar IP, allowlist de esquema/host/puerto y política de egreso. | `wazuh_client.py`, infraestructura |
| **P1** | I-03 | `docs_url=None` en producción; no registrar URL completa del Indexer ni detalles de error. | `main.py`, `wazuh_client.py` |
| **P2** | E-02 | Enum de roles, eliminar fallback admin, permisos explícitos y validación en create/update. | `auth.py`, `users_router.py` |
| **P2** | D-01, D-02 | `limit_req` en proxy/Nginx; rate limit por IP+usuario en Redis; topes de scroll y sync asíncrono con cola. | Proxy, `auth_router.py`, `wazuh_client.py` |
| **P2** | E-03 | Credenciales SSH del pipeline con mínimo privilegio (sin grupo Docker, rootless o sudo limitado), seccomp/AppArmor, imágenes por digest. | Infraestructura, Dockerfiles |

### 7.6 Hallazgos clave

1. **La autorización sigue siendo el riesgo principal.** I-01 hace que un viewer sin tags vea todo; I-02 expone usuarios y conexiones a cualquier autenticado; E-02 convierte un rol vacío en admin. E-01 ya exige admin, pero `allow_empty` permite vaciar el inventario con una sola petición.
2. **La auditoría mejoró, pero no cierra la atribución.** Los logs JSON y `sync_logs` registran tráfico y syncs; `vulnerability_history` no guarda actor ni `request_id`, `user_interactions` no se escribe y el borrado de conexiones no deja un evento dedicado.
3. **TB-1 no tiene autenticación del servidor.** El proxy no valida el certificado self-signed de `:8103` y el compose publica `8103/8113`; un MITM o un acceso directo dejan la frontera débil. TB-3 cifra pero no autentica el certificado de PostgreSQL.
4. **Hay controles sólidos que sí se pueden defender:** SQLAlchemy parametrizado (T-04), `JWT_SECRET` fail-fast (S-03), Fernet, headers CSP/HSTS, logs JSON, sync admin-only, `db-net` interna, cgroups, contenedores non-root y `--require-hashes`/`npm ci --ignore-scripts`.
5. **La rúbrica ya acierta en varios puntos, pero sigue sobreestimando el resto.** JWT fail-fast, logs JSON y headers son reales; no lo son el historial inmutable, el rate limiting distribuido ni el scope por tags. La matriz deja esos puntos como parcial/gap con remediación trazable.

### 7.7 Cambios incorporados (PR #41)

El PR #41 (`298a0be`, `a7499f9`, `c7331e7`) movió la matriz de 1/8/8 a 2/11/4. Estos son los cambios que explican la reclasificación:

| Cambio | Evidencia | Efecto |
|---|---|---|
| `JWT_SECRET` fail-fast, sin fallback | `auth.py:16-18` | S-03 → **Mitigado** |
| Sync individual, creación, edición y borrado de conexiones solo admin | `wazuh_router.py:120-125,163-168,189-193,244-252`; test 403 en `tests/test_api.py:204-214` | E-01 → **Parcial** (queda `allow_empty`) |
| Logs JSON en Nginx y Uvicorn, con middleware de request | `nginx.conf:3-4`; `logging_config.py:20-63`; `main.py:102-119` | R-01 → **Parcial** |
| `sync_logs` con usuario, conexión, estado y detalle | `10-init.sql:99-109`; `wazuh_router.py:50-71,292-303`; `vulns_router.py:68-79` | R-02 → **Parcial** |
| Headers CSP, HSTS, X-Frame-Options, nosniff, Referrer-Policy y Permissions-Policy | `nginx.conf:30-36` | I-03 → **Parcial** |
| Validación Pydantic de filtros, `sort_by` allowlist y escapes `LIKE` | `vuln_schemas.py:97-171`; `vulns_router.py:220-230,248-275,342-343` | T-04 → **Mitigado** |
| Manejo de errores de Wazuh sin propagar el detalle al cliente | `wazuh_router.py:259-331`; `vulns_router.py:86-110` | D-02/E-01 contenidos; no cambian de estado |
| SAST/SCA, gitleaks y tests en CI | `.github/workflows/ci-cd.yml:29,140-176,257`; `tests/test_api.py` | Refuerza T-04 y la evidencia de regresión |

Los IDs y las hipótesis se mantienen; lo que cambia es el estado verificable y la referencia de línea.

---

## 8. Hipótesis de Threat Hunting

### 8.1 Prerrequisitos y fuentes de datos

Las hipótesis se escriben contra la arquitectura del DFD. La telemetría base ya existe (logs JSON de Nginx/Uvicorn y `sync_logs`), pero la atribución completa depende de campos que **todavía no están implementados**. La tabla distingue lo que existe de lo que hay que habilitar:

| Fuente | Uso en la hipótesis | Estado actual |
|---|---|---|
| Nginx JSON access log (`frontend/nginx.conf`) | `time`, `remote_addr`, `method`, `uri`, `status`, `bytes_sent`, `request_time`, `referrer`, `user_agent` | **Implementado (R-01 parcial)**. `log_format json_combined` existe, pero escribe a stdout y no incluye `request_id` ni `upstream_addr`. |
| FastAPI/Uvicorn JSON log | `event`, `method`, `path`, `status_code`, `client_ip`, `duration_ms`, `exception` | **Implementado (R-01 parcial)**. Falta `user`, `role`, `action`, `request_id` y query string. |
| Runtime de contenedores / Falco / Tetragon | `execve`, procesos hijos, conexiones de egreso, imagen y digest | **Parcial**. Hay cgroups y non-root, pero no política de egreso ni Falco. |
| Wazuh Indexer / Manager | Eventos de seguridad del enclave, alertas de red/host, agents | **Externo**. VulnApp solo consume el Indexer; el Manager no se consulta desde la app. |
| CI y artefactos | `requirements.txt`, `package-lock.json`, hashes, digest de imagen, Trivy/pip-audit | **Parcial**. `--require-hashes`, `npm ci --ignore-scripts` y Trivy existen; falta baseline firmado y verificación de digest. |
| `vulnerability_history` / `vulnerability_events` / `sync_logs` | Cambios del inventario, eventos del motor y auditoría de sync | **Parcial**. `sync_logs` guarda actor; historial y eventos no tienen actor ni `request_id` (R-02). |

**Convención:** las consultas usan los nombres reales de Nginx (`time`, `remote_addr`, `uri`, `status`, `bytes_sent`) y de la API (`path`, `status_code`, `client_ip`, `duration_ms`). Los campos `user`, `role`, `action`, `request_id`, `target_host`, `scheme`, `allowlisted` y `redirect_host` son **propuestos**: hasta completar R-01/R-02, las reglas que los usan son diseño y no consultas ejecutables.

**Vigencia tras el parche.** La hipótesis describe comportamiento adversario, no la vigencia de un fallo. Si se aplican las remediaciones de la sección 7.5, los intentos siguen llegando: cambia la respuesta esperada (de `200` a `401/403/422`), no la hipótesis. Las reglas se mantienen y, además, permiten verificar que el control nuevo está funcionando. Los IDs STRIDE se citan como impacto si el control falla, no como condición para que la hipótesis sea válida.

### 8.2 H-01 — Compromiso de cadena de suministro

**Detonante.** Un atacante introduce una dependencia maliciosa en `vuln-api/requirements.txt` o `frontend/package.json`/`package-lock.json`, o compromete una imagen base, para interceptar tokens JWT y credenciales de Wazuh, o para abrir una conexión de egreso desde el contenedor `api`.

**Técnica MITRE ATT&CK.** `T1195.001` (Supply Chain Compromise: Compromise Software Dependencies and Development Tools), `T1552` (Unsecured Credentials), `T1071` (Application Layer Protocol) y `T1041` (Exfiltration Over C2 Channel).

**IoCs.**

- Cambio de hash de `vuln-api/requirements.txt`, `frontend/package-lock.json` o del digest de la imagen sin un commit/PR asociado.
- Dependencia nueva o versión inesperada que no aparece en el `requirements.in` o en el lockfile revisado.
- Conexiones salientes desde el contenedor `api` hacia IPs/dominios fuera de `DOMAINS_ALLOWLIST` o fuera del rango del Indexer.
- Procesos hijos inesperados dentro del contenedor `api`: `sh`, `bash`, `curl`, `wget`, `nc`, `pip`, `npm`, `python` lanzado desde otro proceso.
- Uso de credenciales Wazuh desde una IP o user-agent distinto al de la API, o picos de `401/403` en el Indexer.
- Lectura de `JWT_SECRET`, `ENCRYPTION_KEY` o `.env` por un proceso que no sea el arranque de la API.

**Consulta/Regla de Detección.**

1. **CI — drift de dependencias y artefactos.** Ejecutar antes de construir. La baseline de hashes es una **propuesta**: `.github/security/dependency-baseline.sha256` todavía no existe en el repo, así que el comando falla hasta que se cree y se firme.

```bash
# Falla si cambió un lockfile sin revisión explícita
git diff --exit-code -- vuln-api/requirements.txt frontend/package-lock.json

# Propuesta: baseline de hashes aprobada por el repo (aún no existe)
# sha256sum -c .github/security/dependency-baseline.sha256

# El Dockerfile ya exige hashes; esto detecta que alguien los quite
grep -q -- '--require-hashes' vuln-api/Dockerfile
grep -q -- 'npm ci --ignore-scripts' frontend/Dockerfile
```

2. **Runtime — egreso no allowlisted (Falco/Tetragon).** Regla de ejemplo; `allowed_wazuh_ips` se define con la IP del Indexer y la del proxy:

```yaml
- rule: VulnApp API egress outside Wazuh allowlist
  desc: Conexión saliente del contenedor api fuera de la allowlist de Wazuh
  condition: >
    outbound and container.name = "api" and
    not fd.sip in (allowed_wazuh_ips)
  output: >
    Egress no autorizado desde api (command=%proc.cmdline
    connection=%fd.name user=%user.name container=%container.name)
  priority: WARNING
  tags: [network, mitre_exfiltration, T1041]
```

Si no se despliega Falco, la alternativa mínima es exportar `conntrack`/`ss` del host y filtrar por la IP del contenedor `api`; Wazuh puede ejecutar ese comando con el módulo `command` y alertar sobre destinos nuevos.

3. **Runtime — proceso hijo inesperado en `api`.**

```yaml
- rule: Unexpected process in VulnApp API container
  desc: Shell o cliente de red lanzado dentro del contenedor api
  condition: >
    spawned_process and container.name = "api" and
    proc.name in (bash, sh, curl, wget, nc, pip, npm, python3)
  output: >
    Proceso inesperado en api (command=%proc.cmdline parent=%proc.pname
    user=%user.name container=%container.name)
  priority: WARNING
  tags: [process, mitre_execution, T1059]
```

4. **Wazuh — credenciales usadas fuera de patrón.** Regla de correlación sobre logs del Indexer: alertar si un `401/403` o un `200` con `wazuh_user` de VulnApp llega desde una IP que no es la del host `158.170.12.103`, o si el volumen de consultas se dispara fuera de la ventana de sync.

**Respuesta.**

1. Aislar el contenedor `api` y preservar la imagen/digest para análisis.
2. Revocar y rotar `wazuh_password`, `JWT_SECRET` y `ENCRYPTION_KEY`.
3. Reconstruir desde lockfiles y digest aprobados; no reutilizar la imagen sospechosa.
4. Revisar `vulnerability_history`/`vulnerability_events` y conexiones Wazuh creadas o modificadas.
5. Bloquear el destino de egreso en el firewall y abrir incidente.

**Cobertura STRIDE.** `S-02`, `T-03`, `I-03`, `E-03`. S-03 queda fuera porque el fail-fast de `JWT_SECRET` ya está mitigado; la hipótesis sigue detectando el robo de secretos por otras vías.

### 8.3 H-02 — Abuso de filtrado para SSRF / exfiltración

**Detonante.** Un usuario autenticado manipula `agent_name`, `cve_id`, `search`, fechas o la `indexer_url` de una conexión Wazuh para forzar peticiones hacia la red interna o exfiltrar datos a través de respuestas y redirecciones. La hipótesis detecta el intento aunque el backend lo rechace con `400/401/403/422`; no depende de que el control de filtrado esté ausente.

**Técnica MITRE ATT&CK.** `T1190` (Exploit Public-Facing Application), `T1041` (Exfiltration Over C2 Channel) y `T1071` (Application Layer Protocol).

**IoCs.**

- Picos de `400`/`401`/`403`/`422` en `/api/vulns` o `/api/wazuh-connections` desde la misma IP o el mismo usuario en menos de un minuto.
- `uri` (Nginx) con `http://`, `https://`, `file://`, `gopher://`, `169.254.169.254`, `127.0.0.1`, `localhost`, `[::1]`, `0.0.0.0`, `%00`, `%2f`, `..%2f` o `UNION SELECT`.
- Listas de filtros anormalmente largas, muchos valores distintos de `agent_name`/`cve_id`, o `search` con comodines y escapes.
- `POST /wazuh-connections` o `PUT /wazuh-connections/{id}` con `indexer_url` en `http://`, con `@` (userinfo), con host que no sea exactamente el allowlist, o seguido de un `test` que redirige a otro host.
- Respuestas `200` con `bytes_sent` muy superior a la línea base para el mismo usuario, o descargas repetidas del mismo conjunto de datos.
- Redirecciones de `test_connection` o del scroll hacia un host distinto del allowlisted.

**Consulta/Regla de Detección.**

1. **Nginx — patrones en `uri`.** Consulta `jq` sobre el access log JSON actual. Nginx escribe a stdout, así que primero hay que recolectarlo (`docker logs frontend` o un archivo montado); el ejemplo usa `/var/log/nginx/access.json` como destino de esa recolección:

```bash
jq -r '
  select(.uri | test("(?i)(https?%3A%2F%2F|https?://|file%3A%2F%2F|file://|gopher%3A%2F%2F|gopher://|169\\.254\\.|127\\.0\\.0\\.1|localhost|%00|UNION(%20| )SELECT|\\.\\.%2F)"))
  | [.time, .remote_addr, .status, .uri] | @tsv
' /var/log/nginx/access.json
```

2. **Wazuh — frecuencia de 4xx y patrón.** Reglas de ejemplo para el decoder JSON de Nginx:

```xml
<group name="vulnapp,web,attack">
  <rule id="100300" level="0">
    <decoded_as>json</decoded_as>
    <field name="status" type="pcre2">^(400|401|403|422)$</field>
    <field name="uri" type="pcre2">^(/grupo3)?/api/(vulns|wazuh-connections)</field>
    <options>no_full_log</options>
  </rule>

  <rule id="100301" level="10" frequency="6" timeframe="60">
    <if_matched_sid>100300</if_matched_sid>
    <same_source_ip />
    <description>VulnApp: más de 5 respuestas 4xx desde la misma IP en 60 s en endpoints de datos</description>
    <mitre>
      <id>T1190</id>
      <id>T1041</id>
    </mitre>
  </rule>

  <rule id="100302" level="12">
    <decoded_as>json</decoded_as>
    <field name="uri" type="pcre2">(?i)(https?%3A%2F%2F|https?://|file%3A%2F%2F|file://|gopher%3A%2F%2F|gopher://|169\.254\.|127\.0\.0\.1|localhost|%00|UNION(%20| )SELECT)</field>
    <description>VulnApp: patrón SSRF/SQLi en uri</description>
    <mitre>
      <id>T1190</id>
      <id>T1041</id>
    </mitre>
  </rule>
</group>
```

3. **API — abuso de `indexer_url` y redirects.** Cuando se amplíe R-01, registrar en cada llamada a Wazuh: `event=wazuh_request`, `target_host`, `scheme`, `allowlisted`, `redirect_host`, `status`, `user`, `request_id`. Hoy el log JSON de la API solo tiene `event`, `method`, `path`, `status_code`, `client_ip` y `duration_ms`; los campos de Wazuh siguen siendo propuestos. Alertar si `scheme != https`, si `redirect_host` no está en el allowlist o si `allowlisted=false`. Consulta `jq`:

```bash
jq -r '
  select(.event == "wazuh_request" and
        (.scheme != "https" or .allowlisted == false or
         (.redirect_host != null and .redirect_host != .target_host)))
  | [.timestamp, .user, .target_host, .scheme, .redirect_host, .status] | @tsv
' /var/log/vulnapp/api.json
```

4. **API — correlación por usuario y `request_id`.** Agregar por `user`, `path` y `status` en ventanas de 60 s; un mismo usuario que acumula `400/401/403/422` en `/api/vulns` o `/api/wazuh-connections` y luego recibe `200` con un `bytes_sent` anómalo en Nginx es candidato a exfiltración. La regla funciona igual con el backend endurecido y no depende de que un control esté ausente.

**Respuesta.**

1. Bloquear la IP en el proxy/Nginx y revocar el JWT del usuario.
2. Revisar `wazuh_connections` por URLs `http://`, userinfo o hosts fuera del allowlist; desactivar las sospechosas.
3. Revisar el volumen de datos devuelto y los `SELECT`/consultas sobre `vulnerability_history` y `vulnerability_events`.
4. Rotar credenciales Wazuh si hubo redirect o `test_connection` hacia un host no allowlisted.
5. Añadir la IP y el patrón a la lista de bloqueo temporal y abrir incidente.

**Cobertura STRIDE.** `T-03`, `D-01`, `D-02`. La hipótesis detecta el intento de SSRF/abuso de filtros; no depende de que T-03 siga abierto.

### 8.4 Correlación con la matriz

| Hipótesis | STRIDE principal | Por qué |
|---|---|---|
| **H-01** | S-02, T-03, I-03, E-03 | La cadena de suministro puede robar el JWT/credenciales Wazuh y abrir egreso; el contenedor non-root y los hashes reducen, pero no eliminan, el riesgo. S-03 ya está mitigado por el fail-fast de `JWT_SECRET`. |
| **H-02** | T-03, D-01, D-02 | El filtrado y la `indexer_url` son la superficie más expuesta. La hipótesis detecta el intento de SSRF/abuso; si T-03 se corrige, el intento sigue siendo visible como `4xx`. |

### 8.5 Limitaciones y criterios de éxito

- **La telemetría base existe, pero la atribución está incompleta.** Nginx y Uvicorn ya emiten JSON; faltan `user`, `role`, `action` y `request_id`, y `vulnerability_history` no registra actor. Las consultas que usan esos campos quedan como diseño hasta completar R-01/R-02.
- **Nginx escribe a stdout.** Para ejecutar `jq` hay que recolectar el log (`docker logs frontend` o un archivo montado); el acceso directo a `/var/log/nginx/access.json` supone esa recolección.
- **Sin telemetría de egreso no se ve la exfiltración.** Falco/Tetragon o `conntrack` en el host son necesarios; el `allowlist` de `wazuh_client.py` es una validación de aplicación, no una política de red.
- **Los `4xx` tienen falsos positivos.** Hay que correlacionar por usuario, `request_id`, ruta y `user-agent`; un formulario mal validado o un token expirado no es un ataque.
- **La hipótesis no caduca con el parche.** Si se aplican las remediaciones de la sección 7.5, el atacante seguirá intentando el abuso y la regla seguirá detectando `400/401/403/422`; el hunt también sirve para comprobar que la remediación está activa.
- **Wazuh Manager no lo consume VulnApp.** Las reglas de H-01/H-02 se ejecutan en el enclave Wazuh o en el host; no se consultan desde la API.
- **Criterio de éxito:** H-01 detecta un cambio de lockfile/digest o un egreso no allowlisted en menos de 5 minutos y bloquea el build; H-02 detecta más de 5 `400/401/403/422` por IP en 60 s o un patrón SSRF/SQLi y bloquea la IP, con trazabilidad a `request_id`.

---

## 9. Cierre y siguientes pasos

1. Entregar este informe junto con los DFD editables (`DFDNivel0.drawio`, `DFDDiagram.drawio`) y sus PNG de alta resolución.
2. Aplicar las remediaciones **P0** de la sección 7.5 antes de exponer cambios nuevos.
3. Ajustar los umbrales y ventanas de H-01/H-02 con una línea base de tráfico cuando R-01/R-02 estén completos.
4. Cuando se implementen las remediaciones, actualizar el estado de las filas afectadas sin cambiar los IDs.
5. Mantener la trazabilidad de PR #41: si un cambio posterior revierte el fail-fast de `JWT_SECRET`, el sync admin-only o los logs JSON, la matriz debe volver a abrir S-03, E-01 o R-01.
