"""pydobotlab - pure-Python control library for the Dobot Magician robot arm.

Public surface kept small and stable; everything else lives in submodules.
"""

from __future__ import annotations

from .alarms import Alarm, AlarmSet
from .device import Dobot, Magician, Pose
from .discovery import (
    KNOWN_DOBOT_USB_IDS,
    DiscoveredDobot,
    Discovery,
    PortInfo,
    ProbeFailure,
    discover,
    discover_with_diagnostics,
    find_free_port,
    is_dobot,
    is_port_in_use,
    list_ports,
)
from .errors import (
    DobotAlarmError,
    DobotCommandNotAllowedError,
    DobotConfigError,
    DobotConnectionError,
    DobotError,
    DobotHomingError,
    DobotKinematicError,
    DobotLostStepError,
    DobotOverspeedError,
    DobotPermissionError,
    DobotPortInUseError,
    DobotProtocolError,
    DobotQueueFullError,
    DobotSystemAlarmError,
    DobotTimeoutError,
)
from .protocol import EndEffectorType, IOFunction, JOGCmd, JogMode, PTPMode

__all__ = [
    # Core
    "Magician",
    "Dobot",  # backwards-compat alias for Magician
    "Pose",
    "Alarm",
    "AlarmSet",
    "PTPMode",
    "JOGCmd",
    "JogMode",
    "EndEffectorType",
    "IOFunction",
    # Discovery (functions and class - both equivalent)
    "Discovery",
    "PortInfo",
    "DiscoveredDobot",
    "ProbeFailure",
    "KNOWN_DOBOT_USB_IDS",
    "list_ports",
    "discover",
    "discover_with_diagnostics",
    "find_free_port",
    "is_dobot",
    "is_port_in_use",
    # Errors
    "DobotError",
    "DobotProtocolError",
    "DobotCommandNotAllowedError",
    "DobotTimeoutError",
    "DobotHomingError",
    "DobotQueueFullError",
    "DobotConfigError",
    "DobotConnectionError",
    "DobotPortInUseError",
    "DobotPermissionError",
    "DobotAlarmError",
    "DobotKinematicError",
    "DobotOverspeedError",
    "DobotLostStepError",
    "DobotSystemAlarmError",
]

__version__ = "0.3"
