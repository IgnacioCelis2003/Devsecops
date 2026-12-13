# app/models/__init__.py
from .sync_log import SyncLog
from .user import User
from .user_interaction import UserInteraction
from .wazuh_connection import WazuhConnection
from .wazuh_vulnerability import WazuhVulnerability
from .vulnerability_history import VulnerabilityHistory
from .vulnerability_event import VulnerabilityEvent

__all__ = [
    "SyncLog",
    "User",
    "UserInteraction",
    "WazuhConnection",
    "WazuhVulnerability",
    "VulnerabilityHistory",
    "VulnerabilityEvent",
]
