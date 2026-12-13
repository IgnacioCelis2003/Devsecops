# app/clients/wazuh_client.py
import base64
import logging
import os
from urllib.parse import quote, urlparse

import requests

logger = logging.getLogger(__name__)

VULN_INDEX = "wazuh-states-vulnerabilities-*"
_ca_bundle = os.getenv("WAZUH_CA_BUNDLE")
VERIFY_SSL = _ca_bundle if _ca_bundle else (os.getenv("VERIFY_SSL", "True").lower() == "true")
DOMAINS_ALLOWLIST = [
    domain.strip()
    for domain in os.getenv("DOMAINS_ALLOWLIST", "localhost").split(",")
    if domain.strip()
]


def is_safe_url(url: str) -> bool:
    hostname = urlparse(url).hostname
    return hostname in DOMAINS_ALLOWLIST


def get_auth_header(user, password):
    """Genera el header de autenticación en Base64."""
    auth_str = f"{user}:{password}"
    encoded_auth = base64.b64encode(auth_str.encode("utf-8")).decode("utf-8")
    return {"Authorization": f"Basic {encoded_auth}", "Content-Type": "application/json"}


def fetch_all_vulns(
    indexer_url: str,
    wazuh_user: str,
    wazuh_password: str,
    agent_id: str | None = None,
):
    if not is_safe_url(indexer_url):
        raise ValueError(f"URL no permitida: {indexer_url}")
        
    parsed = urlparse(indexer_url)
    safe_base_url = f"{parsed.scheme}://{parsed.netloc}{quote(parsed.path)}"
    
    # 1. Iniciamos el contexto de scroll
    url = f"{safe_base_url}/{VULN_INDEX}/_search?scroll=2m"
    headers = get_auth_header(wazuh_user, wazuh_password)
    body = {
        "size": 5000, # Tamaño por lote
        "_source": True,
        "query": (
            {"term": {"agent.id": agent_id}}
            if agent_id is not None
            else {"match_all": {}}
        ),
    }

    all_hits = []
    scroll_id = None
    try:
        resp = requests.post(url, json=body, headers=headers, verify=VERIFY_SSL, timeout=300)
        resp.raise_for_status()
        
        data = resp.json()
        scroll_id = data.get("_scroll_id")
        hits = data.get("hits", {}).get("hits", [])

        while hits:
            all_hits.extend([h["_source"] for h in hits])
            logger.info(
                "Vulnerabilidades obtenidas desde Wazuh",
                extra={"event": "wazuh_fetch_batch", "count": len(all_hits)},
            )

            # 2. Pedimos el siguiente lote
            scroll_resp = requests.post(
                f"{safe_base_url}/_search/scroll",
                json={
                    "scroll": "2m",
                    "scroll_id": scroll_id
                },
                headers=headers,
                verify=VERIFY_SSL,
                timeout=60
            )
            scroll_resp.raise_for_status()
            
            scroll_data = scroll_resp.json()
            # Actualizamos el scroll_id y los hits para la siguiente iteración
            scroll_id = scroll_data.get("_scroll_id")
            hits = scroll_data.get("hits", {}).get("hits", [])

    finally:
        # 3. Limpieza: Liberar el scroll en el servidor
        if scroll_id:
            try:
                requests.delete(
                    f"{safe_base_url}/_search/scroll",
                    json={"scroll_id": [scroll_id]},
                    headers=headers,
                    verify=VERIFY_SSL,
                    timeout=10
                )
            except Exception as e:
                logger.warning(
                    "Error limpiando scroll de Wazuh",
                    extra={"event": "wazuh_scroll_cleanup_error", "indexer_url": safe_base_url},
                    exc_info=e,
                )

    return all_hits


def test_connection(indexer_url: str, wazuh_user: str, wazuh_password: str) -> bool:
    if not is_safe_url(indexer_url):
        logger.warning(
            "Connection test failed: URL not in allowlist",
            extra={"event": "wazuh_url_blocked", "indexer_url": indexer_url},
        )
        return False
    try:
        parsed = urlparse(indexer_url)
        # Construir la URL garantizando que el path está debidamente sanitizado con quote()
        safe_url = f"{parsed.scheme}://{parsed.netloc}{quote(parsed.path)}"
        
        headers = get_auth_header(wazuh_user, wazuh_password)
        resp = requests.get(
            safe_url,
            headers=headers,
            verify=VERIFY_SSL,
            timeout=10
        )
        logger.info(
            "Wazuh connection test completed",
            extra={
                "event": "wazuh_connection_test",
                "indexer_url": safe_url,
                "status_code": resp.status_code,
            },
        )
        return resp.status_code == 200
    except Exception as e:
        logger.error(
            "Error testing Wazuh connection",
            extra={"event": "wazuh_connection_error", "indexer_url": indexer_url},
            exc_info=e,
        )
        return False
