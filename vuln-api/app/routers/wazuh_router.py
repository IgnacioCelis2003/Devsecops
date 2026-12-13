# app/routers/wazuh_router.py
import os
from urllib.parse import urlparse
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from ..db import get_db
from ..models import (
    SyncLog,
    User,
    VulnerabilityHistory,
    WazuhConnection,
    WazuhVulnerability,
)
from ..auth import get_current_user_enforcing_password_change, require_admin
from ..clients.wazuh_client import test_connection, fetch_all_vulns
from ..crypto import encrypt, decrypt
from ..schemas.wazuh_schemas import WazuhConnectionRequest
from ..services.wazuh_sync_service import (
    persist_vulnerability_events,
    process_wazuh_vulnerabilities,
)

router = APIRouter()

CONNECTION_NOT_FOUND = "Conexión no encontrada"
DOMAINS_ALLOWLIST = [
    domain.strip()
    for domain in os.getenv("DOMAINS_ALLOWLIST", "localhost").split(",")
    if domain.strip()
]


def _serialize_sync_log(item: SyncLog) -> dict:
    return {
        "id": item.id,
        "connection_id": item.connection_id,
        "connection_name": item.connection_name,
        "user_id": item.user_id,
        "username": item.username,
        "status": item.status,
        "synced_count": item.synced_count,
        "details": item.details,
        "created_at": item.created_at,
    }


def _record_sync_log(
    db: Session,
    *,
    connection_id: int | None,
    connection_name: str,
    current_user: User,
    status: str,
    synced_count: int = 0,
    details: str | None = None,
) -> None:
    db.add(
        SyncLog(
            connection_id=connection_id,
            connection_name=connection_name,
            user_id=current_user.id,
            username=current_user.username,
            status=status,
            synced_count=synced_count,
            details=details,
        )
    )
    db.commit()


@router.get("/sync-logs")
def list_sync_logs(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    connection_id: int | None = Query(None, ge=1),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(SyncLog)
    if connection_id is not None:
        query = query.filter(SyncLog.connection_id == connection_id)

    ordered = query.order_by(SyncLog.created_at.desc(), SyncLog.id.desc())
    total = ordered.count()
    latest = ordered.first()
    items = ordered.offset((page - 1) * page_size).limit(page_size).all()

    return {
        "latest": _serialize_sync_log(latest) if latest else None,
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_sync_log(item) for item in items],
    }


@router.get("")
def list_connections(
    current_user: User = Depends(get_current_user_enforcing_password_change), db: Session = Depends(get_db)
):
    conns = db.query(WazuhConnection).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "indexer_url": c.indexer_url,
            "wazuh_user": c.wazuh_user,
            "is_active": c.is_active,
            "tested": c.tested,
            "last_tested_at": c.last_tested_at,
            "last_test_ok": c.last_test_ok,
        }
        for c in conns
    ]


@router.post("", status_code=201)
def create_connection(
    request: WazuhConnectionRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    # verify unique name
    if db.query(WazuhConnection).filter(WazuhConnection.name == request.name).first():
        raise HTTPException(
            status_code=400, detail="Ya existe una conexión con ese nombre"
        )

    # verify SSRF
    hostname = urlparse(request.indexer_url).hostname
    if hostname not in DOMAINS_ALLOWLIST:
        raise HTTPException(
            status_code=400, detail="El dominio del indexador no está en la lista de permitidos"
        )

    # try to connect before persisting
    ok = test_connection(request.indexer_url, request.wazuh_user, request.wazuh_password)
    if not ok:
        # do not store invalid configuration
        raise HTTPException(
            status_code=400,
            detail="No se pudo establecer conexión con el indexador Wazuh",
        )

    conn = WazuhConnection(
        name=request.name,
        indexer_url=request.indexer_url,
        wazuh_user=request.wazuh_user,
        wazuh_password=encrypt(request.wazuh_password),
        tested=True,
        last_tested_at=func.now(),
        last_test_ok=True,
    )
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return {"message": "Conexión creada", "id": conn.id}


@router.put("/{conn_id}")
def update_connection(
    conn_id: int,
    request: WazuhConnectionRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    conn = db.query(WazuhConnection).filter(WazuhConnection.id == conn_id).first()
    if not conn:
        raise HTTPException(status_code=404, detail=CONNECTION_NOT_FOUND)

    hostname = urlparse(request.indexer_url).hostname
    if hostname not in DOMAINS_ALLOWLIST:
        raise HTTPException(
            status_code=400, detail="El dominio del indexador no está en la lista de permitidos"
        )

    conn.name = request.name
    conn.indexer_url = request.indexer_url
    conn.wazuh_user = request.wazuh_user
    if request.wazuh_password:
        conn.wazuh_password = encrypt(request.wazuh_password)
    db.commit()
    return {"message": "Conexión actualizada"}


@router.delete("/{conn_id}")
def delete_connection(
    conn_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    conn = db.query(WazuhConnection).filter(WazuhConnection.id == conn_id).first()
    if not conn:
        raise HTTPException(status_code=404, detail=CONNECTION_NOT_FOUND)

    vuln_ids = select(WazuhVulnerability.id).where(
        WazuhVulnerability.connection_id == conn_id
    )
    db.execute(
        delete(VulnerabilityHistory).where(
            VulnerabilityHistory.vulnerability_id.in_(vuln_ids)
        )
    )
    db.execute(
        delete(WazuhVulnerability).where(
            WazuhVulnerability.connection_id == conn_id
        )
    )
    db.execute(
        update(SyncLog)
        .where(SyncLog.connection_id == conn_id)
        .values(connection_id=None)
    )
    db.delete(conn)
    db.commit()
    return {"message": "Conexión eliminada"}


@router.post("/{conn_id}/test")
def test_wazuh_connection(
    conn_id: int,
    current_user: User = Depends(get_current_user_enforcing_password_change),
    db: Session = Depends(get_db),
):
    conn = db.query(WazuhConnection).filter(WazuhConnection.id == conn_id).first()
    if not conn:
        raise HTTPException(status_code=404, detail=CONNECTION_NOT_FOUND)

    ok = test_connection(
        conn.indexer_url, conn.wazuh_user, decrypt(conn.wazuh_password)
    )

    conn.tested = True
    conn.last_tested_at = func.now()
    conn.last_test_ok = ok
    db.commit()

    return {"ok": ok, "message": "Conexión exitosa" if ok else "No se pudo conectar"}


@router.post("/{conn_id}/sync")
def sync_connection(
    conn_id: int,
    background_tasks: BackgroundTasks,
    agent_id: str | None = Query(None),
    allow_empty: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    conn = db.query(WazuhConnection).filter(WazuhConnection.id == conn_id).first()
    if not conn:
        raise HTTPException(status_code=404, detail=CONNECTION_NOT_FOUND)
    if not conn.is_active:
        raise HTTPException(status_code=400, detail="La conexión está inactiva")

    try:
        raw_vulns = fetch_all_vulns(
            conn.indexer_url,
            conn.wazuh_user,
            decrypt(conn.wazuh_password),
            agent_id=agent_id,
        )
    except Exception as exc:
        db.rollback()
        _record_sync_log(
            db,
            connection_id=conn.id,
            connection_name=conn.name,
            current_user=current_user,
            status="ERROR",
            synced_count=0,
            details="No se pudo consultar Wazuh; el inventario no se modificó.",
        )
        raise HTTPException(
            status_code=502,
            detail="No se pudo consultar Wazuh; el inventario no se modificó.",
        ) from exc

    try:
        event_rows: list[dict] = []
        count = process_wazuh_vulnerabilities(
            db,
            conn.id,
            raw_vulns,
            agent_id=agent_id,
            allow_empty=allow_empty,
            event_sink=event_rows,
        )
        db.add(
            SyncLog(
                connection_id=conn.id,
                connection_name=conn.name,
                user_id=current_user.id,
                username=current_user.username,
                status="SUCCESS",
                synced_count=count,
                details=f"{count} vulnerabilidades sincronizadas",
            )
        )
        db.commit()
        if event_rows:
            background_tasks.add_task(
                persist_vulnerability_events, db.get_bind(), event_rows
            )
    except ValueError as exc:
        db.rollback()
        _record_sync_log(
            db,
            connection_id=conn.id,
            connection_name=conn.name,
            current_user=current_user,
            status="ERROR",
            synced_count=0,
            details=str(exc),
        )
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception:
        db.rollback()
        _record_sync_log(
            db,
            connection_id=conn.id,
            connection_name=conn.name,
            current_user=current_user,
            status="ERROR",
            synced_count=0,
            details="Error inesperado durante la sincronización",
        )
        raise

    return {"synced": count, "connection": conn.name, "agent_id": agent_id}
