# app/schemas/__init__.py
from .auth_schemas import ChangePasswordRequest
from .user_schemas import NewUserRequest
from .vuln_schemas import (
    VulnEventFilterParams,
    VulnFilterParams,
    get_vuln_event_filters,
    get_vuln_filters,
)
from .wazuh_schemas import WazuhConnectionRequest, WazuhConnectionResponse

__all__ = [
    "ChangePasswordRequest",
    "NewUserRequest",
    "VulnEventFilterParams",
    "VulnFilterParams",
    "WazuhConnectionRequest",
    "WazuhConnectionResponse",
    "get_vuln_event_filters",
    "get_vuln_filters",
]
