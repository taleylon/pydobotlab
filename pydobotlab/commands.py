"""The protocol commands that pydobotlab sends to the Dobot Magician.

Every command has a single byte ID. The same ID is used for both the "set"
(write) and "get" (read) form of a command - the ``rw`` bit of the control byte
(see :mod:`pydobotlab.protocol`) selects which one.

:class:`CommandID` lists only the commands that the library's functions use, and
:func:`check_allowed` refuses every other command and every other direction of
these commands. :func:`pydobotlab.protocol.pack` calls it for each frame, so no
code path in the package (scripts, the control panel, the broker) can send a
command that has no function, for example one that moves the home position or
overwrites the calibration.

Reference: https://taleylon.github.io/pydobotlab/Dobot-Communication-Protocol-V1.1.5.pdf
"""

from __future__ import annotations

from enum import IntEnum

from .config import get_config
from .errors import DobotCommandNotAllowedError


class CommandID(IntEnum):
    # ---- Device information ------------------------------------------------
    GET_DEVICE_SN = 0
    GET_SET_DEVICE_NAME = 1
    GET_DEVICE_VERSION = 2
    GET_SET_DEVICE_WITH_L = 3
    GET_DEVICE_TIME = 4

    # ---- Real-time pose ----------------------------------------------------
    GET_POSE = 10  # x, y, z, r, j1..j4
    GET_POSE_L = 13  # sliding rail position

    # ---- Alarms ------------------------------------------------------------
    GET_ALARMS_STATE = 20
    CLEAR_ALL_ALARMS_STATE = 20  # same id, write-side

    # ---- HOME --------------------------------------------------------------
    GET_SET_HOME_PARAMS = 30  # read only: writing would move the arm's home position
    SET_HOME_CMD = 31

    # ---- End effector ------------------------------------------------------
    GET_SET_END_EFFECTOR_PARAMS = 60  # read only: the end-effector offsets
    GET_SET_END_EFFECTOR_LASER = 61
    GET_SET_END_EFFECTOR_SUCTION_CUP = 62
    GET_SET_END_EFFECTOR_GRIPPER = 63

    # ---- JOG ---------------------------------------------------------------
    GET_SET_JOG_COMMON_PARAMS = 72
    SET_JOG_CMD = 73

    # ---- PTP ---------------------------------------------------------------
    GET_SET_PTP_JUMP_PARAMS = 82
    GET_SET_PTP_COMMON_PARAMS = 83
    SET_PTP_CMD = 84
    GET_SET_PTP_L_PARAMS = 85
    SET_PTP_WITH_L_CMD = 86

    # ---- Continuous path (CP) ----------------------------------------------
    GET_SET_CP_PARAMS = 90
    SET_CP_CMD = 91
    SET_CP_LE_CMD = 92  # continuous path with laser power (laser engraving)

    # ---- Wait --------------------------------------------------------------
    SET_WAIT_CMD = 110

    # ---- Extended I/O ------------------------------------------------------
    GET_SET_IO_MULTIPLEXING = 130
    GET_SET_IO_DO = 131
    GET_SET_IO_PWM = 132
    GET_IO_DI = 133
    GET_IO_ADC = 134
    SET_E_MOTOR = 135
    GET_SET_COLOR_SENSOR = 137
    GET_SET_INFRARED_SENSOR = 138

    # ---- Lost-step detection -----------------------------------------------
    GET_SET_LOST_STEP_PARAMS = 170
    SET_LOST_STEP_CMD = 171

    # ---- Queued execution control ------------------------------------------
    SET_QUEUED_CMD_START_EXEC = 240
    SET_QUEUED_CMD_STOP_EXEC = 241
    SET_QUEUED_CMD_FORCE_STOP_EXEC = 242
    SET_QUEUED_CMD_CLEAR = 245
    GET_QUEUED_CMD_CURRENT_INDEX = 246
    GET_QUEUED_CMD_LEFT_SPACE = 247


# Commands read by the library's functions (rw bit 0).
READ_COMMANDS: frozenset[int] = frozenset(
    {
        CommandID.GET_DEVICE_SN,
        CommandID.GET_SET_DEVICE_NAME,
        CommandID.GET_DEVICE_VERSION,
        CommandID.GET_DEVICE_TIME,
        CommandID.GET_POSE,
        CommandID.GET_POSE_L,
        CommandID.GET_ALARMS_STATE,
        CommandID.GET_SET_HOME_PARAMS,
        CommandID.GET_SET_END_EFFECTOR_PARAMS,
        CommandID.GET_SET_END_EFFECTOR_LASER,
        CommandID.GET_SET_END_EFFECTOR_SUCTION_CUP,
        CommandID.GET_SET_END_EFFECTOR_GRIPPER,
        CommandID.GET_SET_JOG_COMMON_PARAMS,
        CommandID.GET_SET_PTP_JUMP_PARAMS,
        CommandID.GET_SET_PTP_COMMON_PARAMS,
        CommandID.GET_IO_DI,
        CommandID.GET_IO_ADC,
        CommandID.GET_SET_COLOR_SENSOR,
        CommandID.GET_SET_INFRARED_SENSOR,
        CommandID.GET_QUEUED_CMD_CURRENT_INDEX,
        CommandID.GET_QUEUED_CMD_LEFT_SPACE,
    }
)

# Commands written by the library's functions (rw bit 1), immediate or queued.
WRITE_COMMANDS: frozenset[int] = frozenset(
    {
        CommandID.GET_SET_DEVICE_WITH_L,
        CommandID.CLEAR_ALL_ALARMS_STATE,
        CommandID.SET_HOME_CMD,
        CommandID.GET_SET_END_EFFECTOR_LASER,
        CommandID.GET_SET_END_EFFECTOR_SUCTION_CUP,
        CommandID.GET_SET_END_EFFECTOR_GRIPPER,
        CommandID.GET_SET_JOG_COMMON_PARAMS,
        CommandID.SET_JOG_CMD,
        CommandID.GET_SET_PTP_JUMP_PARAMS,
        CommandID.GET_SET_PTP_COMMON_PARAMS,
        CommandID.SET_PTP_CMD,
        CommandID.GET_SET_PTP_L_PARAMS,
        CommandID.SET_PTP_WITH_L_CMD,
        CommandID.GET_SET_CP_PARAMS,
        CommandID.SET_CP_CMD,
        CommandID.SET_CP_LE_CMD,
        CommandID.SET_WAIT_CMD,
        CommandID.GET_SET_IO_MULTIPLEXING,
        CommandID.GET_SET_IO_DO,
        CommandID.GET_SET_IO_PWM,
        CommandID.SET_E_MOTOR,
        CommandID.GET_SET_COLOR_SENSOR,
        CommandID.GET_SET_INFRARED_SENSOR,
        CommandID.GET_SET_LOST_STEP_PARAMS,
        CommandID.SET_LOST_STEP_CMD,
        CommandID.SET_QUEUED_CMD_START_EXEC,
        CommandID.SET_QUEUED_CMD_STOP_EXEC,
        CommandID.SET_QUEUED_CMD_FORCE_STOP_EXEC,
        CommandID.SET_QUEUED_CMD_CLEAR,
    }
)


def check_allowed(command_id: int, *, is_write: bool) -> None:
    """Raise unless a library function sends ``command_id`` in this direction.

    Raises:
        DobotCommandNotAllowedError: the command, or this direction of it, is
            not one the library sends.
    """
    allowed = WRITE_COMMANDS if is_write else READ_COMMANDS
    if command_id not in allowed:
        message = get_config()["messages"]["command_not_allowed"]
        raise DobotCommandNotAllowedError(
            message.format(command_id=command_id, direction="write" if is_write else "read")
        )
