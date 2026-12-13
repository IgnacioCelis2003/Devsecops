# app/schemas/vuln_schemas.py
from datetime import datetime, timezone
import json
import re
from typing import Literal

from fastapi import HTTPException, Query
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

CVE_REGEX = re.compile(r"^CVE-\d{4}-\d{4,7}$")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
MAX_FILTER_ITEMS = 50
MAX_ENUM_ITEMS = 10
MAX_STRING_LENGTH = 128

AllowedSeverity = Literal[
    "critical",
    "high",
    "medium",
    "low",
    "info",
    "untriaged",
    "unknown",
]
AllowedStatus = Literal[
    "active",
    "resolved",
    "mitigated",
    "in_review",
    "fixed",
    "new",
    "persistent",
    "remediated",
]
AllowedSortBy = Literal[
    "last_seen",
    "first_seen",
    "detected_at",
    "published_at",
    "severity",
    "score_base",
    "cve_id",
    "status",
    "agent_name",
    "agent_id",
    "package_name",
    "package_arch",
    "os_full",
    "scanner_vendor",
    "connection_name",
    "dwell_time_days",
    "total_age_days",
    "tags",
]
AllowedEventType = Literal[
    "DETECTED",
    "REOPENED",
    "SEVERITY_CHANGED",
    "RESOLVED",
]


def _as_utc(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _validate_safe_string(value: str, field_name: str, max_length: int = MAX_STRING_LENGTH) -> str:
    if CONTROL_CHARS_RE.search(value):
        raise ValueError(f"{field_name} contiene caracteres de control no permitidos")
    cleaned = value.strip()
    if len(cleaned) > max_length:
        raise ValueError(f"{field_name} excede la longitud máxima de {max_length} caracteres")
    return cleaned


def _validate_string_list(
    values: list[str] | None,
    field_name: str,
    max_items: int = MAX_FILTER_ITEMS,
    max_length: int = MAX_STRING_LENGTH,
) -> list[str] | None:
    if values is None:
        return None
    if len(values) > max_items:
        raise ValueError(f"{field_name} supera el máximo de {max_items} elementos")
    cleaned_items: list[str] = []
    for raw in values:
        item = _validate_safe_string(raw, field_name, max_length=max_length)
        if not item:
            raise ValueError(f"{field_name} no puede contener valores vacíos")
        cleaned_items.append(item)
    return cleaned_items or None


class VulnFilterParams(BaseModel):
    page: int = Field(1, ge=1, le=10000)
    page_size: int = Field(50, ge=1, le=500)
    connection_id: int | None = Field(None, ge=1)
    agent_name: list[str] | None = None
    package_name: list[str] | None = None
    cve_id: list[str] | None = None
    tags: list[str] | None = None
    severity: list[AllowedSeverity] | None = None
    status: list[AllowedStatus] | None = None
    score_min: float | None = Field(None, ge=0.0, le=10.0)
    score_max: float | None = Field(None, ge=0.0, le=10.0)
    search: str | None = Field(None, max_length=MAX_STRING_LENGTH)
    date_from: datetime | None = None
    date_to: datetime | None = None
    sort_by: AllowedSortBy = "last_seen"
    sort_dir: Literal["asc", "desc"] = "desc"

    @field_validator("agent_name", "package_name", "tags")
    @classmethod
    def validate_text_lists(cls, v: list[str] | None, info) -> list[str] | None:
        return _validate_string_list(v, info.field_name)

    @field_validator("cve_id")
    @classmethod
    def validate_cve_list(cls, v: list[str] | None) -> list[str] | None:
        items = _validate_string_list(v, "cve_id", max_length=32)
        if items is None:
            return None
        normalized: list[str] = []
        for item in items:
            upper = item.upper()
            if not CVE_REGEX.match(upper):
                raise ValueError(f"cve_id inválido: '{item}'. Formato esperado: CVE-YYYY-NNNN")
            normalized.append(upper)
        return normalized

    @field_validator("severity", mode="before")
    @classmethod
    def normalize_severity(cls, v: list[str] | None) -> list[str] | None:
        items = _validate_string_list(v, "severity", max_items=MAX_ENUM_ITEMS, max_length=32)
        if items is None:
            return None
        return [item.lower() for item in items]

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, v: list[str] | None) -> list[str] | None:
        items = _validate_string_list(v, "status", max_items=MAX_ENUM_ITEMS, max_length=32)
        if items is None:
            return None
        return [item.lower() for item in items]

    @field_validator("search")
    @classmethod
    def validate_search(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = _validate_safe_string(v, "search")
        return cleaned or None

    @field_validator("date_from", "date_to")
    @classmethod
    def normalize_dates(cls, v: datetime | None) -> datetime | None:
        return _as_utc(v)

    @model_validator(mode="after")
    def validate_ranges(self) -> "VulnFilterParams":
        if self.date_from is not None and self.date_to is not None:
            if self.date_from > self.date_to:
                raise ValueError("date_from debe ser menor o igual que date_to")
        if self.score_min is not None and self.score_max is not None:
            if self.score_min > self.score_max:
                raise ValueError("score_min debe ser menor o igual que score_max")
        return self


class VulnEventFilterParams(BaseModel):
    connection_id: int | None = Field(None, ge=1)
    event_type: AllowedEventType | None = None
    agent_id: str | None = Field(None, min_length=1, max_length=64)
    cve_id: str | None = None
    from_ts: datetime | None = None
    to_ts: datetime | None = None
    limit: int = Field(100, ge=0, le=1000)
    offset: int = Field(0, ge=0)

    @field_validator("event_type", mode="before")
    @classmethod
    def normalize_event_type(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = _validate_safe_string(v, "event_type", max_length=32)
        return cleaned.upper() if cleaned else None

    @field_validator("agent_id")
    @classmethod
    def validate_agent_id(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = _validate_safe_string(v, "agent_id", max_length=64)
        if not cleaned:
            raise ValueError("agent_id no puede estar vacío")
        return cleaned

    @field_validator("cve_id")
    @classmethod
    def validate_event_cve_id(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = _validate_safe_string(v, "cve_id", max_length=32).upper()
        if not CVE_REGEX.match(cleaned):
            raise ValueError(f"cve_id inválido: '{v}'. Formato esperado: CVE-YYYY-NNNN")
        return cleaned

    @field_validator("from_ts", "to_ts")
    @classmethod
    def normalize_event_dates(cls, v: datetime | None) -> datetime | None:
        return _as_utc(v)

    @model_validator(mode="after")
    def validate_event_date_range(self) -> "VulnEventFilterParams":
        if self.from_ts is not None and self.to_ts is not None:
            if self.from_ts > self.to_ts:
                raise ValueError("from debe ser menor o igual que to")
        return self


def get_vuln_filters(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(50, ge=1, le=500),
    connection_id: int | None = Query(None, ge=1),
    agent_name: list[str] | None = Query(None),
    package_name: list[str] | None = Query(None),
    cve_id: list[str] | None = Query(None),
    tags: list[str] | None = Query(None),
    severity: list[str] | None = Query(None),
    status: list[str] | None = Query(None),
    score_min: float | None = Query(None, ge=0, le=10),
    score_max: float | None = Query(None, ge=0, le=10),
    search: str | None = Query(None),
    date_from: datetime | None = Query(None),
    date_to: datetime | None = Query(None),
    sort_by: str = Query("last_seen"),
    sort_dir: str = Query("desc"),
) -> VulnFilterParams:
    try:
        return VulnFilterParams(
            page=page,
            page_size=page_size,
            connection_id=connection_id,
            agent_name=agent_name,
            package_name=package_name,
            cve_id=cve_id,
            tags=tags,
            severity=severity,
            status=status,
            score_min=score_min,
            score_max=score_max,
            search=search,
            date_from=date_from,
            date_to=date_to,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=json.loads(exc.json(include_url=False)),
        ) from exc


def get_vuln_event_filters(
    connection_id: int | None = Query(None, ge=1),
    event_type: str | None = Query(None),
    agent_id: str | None = Query(None),
    cve_id: str | None = Query(None),
    from_ts: datetime | None = Query(None, alias="from"),
    to_ts: datetime | None = Query(None, alias="to"),
    limit: int = Query(100, ge=0, le=1000),
    offset: int = Query(0, ge=0),
) -> VulnEventFilterParams:
    try:
        return VulnEventFilterParams(
            connection_id=connection_id,
            event_type=event_type,
            agent_id=agent_id,
            cve_id=cve_id,
            from_ts=from_ts,
            to_ts=to_ts,
            limit=limit,
            offset=offset,
        )
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=json.loads(exc.json(include_url=False)),
        ) from exc
