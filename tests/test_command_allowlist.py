"""Only the commands of the library's functions can reach the arm."""

from __future__ import annotations

import pytest

import pydobotlab
from pydobotlab import DobotCommandNotAllowedError, JOGCmd, Magician, PTPMode
from pydobotlab.commands import READ_COMMANDS, WRITE_COMMANDS, CommandID
from pydobotlab.protocol import CTRL_QUEUED, CTRL_RW, pack, pack_floats
from pydobotlab.simulator import install_simulator, stop_all

SET_HOME_PARAMS = 30
SET_AUTO_LEVELING = 32
SET_END_EFFECTOR_PARAMS = 60
SET_DEVICE_NAME = 1
RESET_POSE = 11
SET_ANGLE_SENSOR_STATIC_ERROR = 140
SET_ANGLE_SENSOR_COEF = 141
SET_BASE_DECODER_STATIC_ERROR = 142
SET_WIFI_SSID = 151
SET_ARC_CMD = 101

REFUSED_WRITES = [
    SET_HOME_PARAMS,
    SET_AUTO_LEVELING,
    SET_END_EFFECTOR_PARAMS,
    SET_DEVICE_NAME,
    RESET_POSE,
    SET_ANGLE_SENSOR_STATIC_ERROR,
    SET_ANGLE_SENSOR_COEF,
    SET_BASE_DECODER_STATIC_ERROR,
    SET_WIFI_SSID,
    SET_ARC_CMD,
]


@pytest.fixture
def arm():
    """A connected arm on a fresh simulator, at full speed to keep tests short."""
    import serial as serial_module
    import serial.tools.list_ports as list_ports

    import pydobotlab.simulator as simulator

    saved = (serial_module.Serial, list_ports.comports, simulator._INSTALLED)
    simulator._INSTALLED = False
    install_simulator(arms=1)
    robot = Magician("/dev/sim0", via_broker=False, verbose=False)
    robot.connect()
    robot.motion_params = 100, 100
    yield robot
    robot.disconnect()
    stop_all()
    serial_module.Serial, list_ports.comports, simulator._INSTALLED = saved


@pytest.mark.parametrize(
    "name",
    [
        "send_command",
        "write_command",
        "queue_command",
        "read_command",
        "execute_command",
        "set_device_name",
    ],
)
def test_magician_has_no_raw_command_method(name):
    assert not hasattr(Magician, name)


def test_command_ids_are_not_exported():
    assert "CommandID" not in pydobotlab.__all__
    assert not hasattr(pydobotlab, "CommandID")


def test_every_command_id_is_sent_by_a_function():
    assert {int(command) for command in CommandID} == READ_COMMANDS | WRITE_COMMANDS


@pytest.mark.parametrize("command_id", REFUSED_WRITES)
@pytest.mark.parametrize("control", [CTRL_RW, CTRL_RW | CTRL_QUEUED])
def test_writes_without_a_function_are_refused(command_id, control):
    with pytest.raises(DobotCommandNotAllowedError, match=f"command {command_id} \\(write\\)"):
        pack(command_id, control, pack_floats(100.0, 0.0, 0.0, 0.0))


def test_the_direction_is_checked():
    pack(CommandID.GET_SET_DEVICE_NAME, 0)  # get_device_name
    with pytest.raises(DobotCommandNotAllowedError, match="write"):
        pack(CommandID.GET_SET_DEVICE_NAME, CTRL_RW, b"student\x00")
    pack(SET_HOME_PARAMS, 0)  # get_home_params
    with pytest.raises(DobotCommandNotAllowedError, match="write"):
        pack(SET_HOME_PARAMS, CTRL_RW, pack_floats(100.0, 0.0, 0.0, 0.0))
    pack(CommandID.SET_HOME_CMD, CTRL_RW | CTRL_QUEUED, bytes(4))  # set_home
    with pytest.raises(DobotCommandNotAllowedError, match="read"):
        pack(CommandID.SET_HOME_CMD, 0)


@pytest.mark.parametrize(
    "send",
    [
        lambda robot: robot._write_command(SET_HOME_PARAMS, pack_floats(100.0, 0.0, 0.0, 0.0)),
        lambda robot: robot._queue_command(SET_HOME_PARAMS, pack_floats(100.0, 0.0, 0.0, 0.0)),
        lambda robot: robot._send_command(SET_ANGLE_SENSOR_COEF, bytes(8), write=True),
        lambda robot: robot._transport.send_frame(SET_HOME_PARAMS, CTRL_RW, bytes(16)),
    ],
)
def test_private_routes_send_nothing_to_the_arm(arm, send):
    serial_port = arm._transport._serial
    sent = []
    write = serial_port.write
    serial_port.write = lambda data: sent.append(bytes(data)) or write(data)
    try:
        with pytest.raises(DobotCommandNotAllowedError):
            send(arm)
    finally:
        serial_port.write = write
    assert sent == []


def test_every_function_works_with_the_allowed_commands(arm):
    arm.set_home()
    assert arm.get_home_params() == (200.0, 0.0, 50.0, 0.0)
    arm.ptp(PTPMode.MOVJ_XYZ, 200, 0, 50, 0)
    arm.set_r(10)
    arm.jump_params = 100, 20
    assert arm.jump_params == (100, 20)
    arm.set_device_withl(False)
    arm.set_ptpl_params(50, 50)
    arm.set_ptpwithl_cmd(PTPMode.MOVJ_XYZ, 200, 0, 50, 0, 0)
    arm.set_multiplexing("DO_01", 1)
    arm.set_pwm("DO_02", 1000, 50)
    arm.set_do("DO_01", 1)
    arm.get_di("DI_03")
    arm.get_adc("AD_04")
    arm.set_endeffector_suctioncup(True, True)
    assert arm.get_endeffector_suctioncup() == (True, True)
    arm.set_endeffector_gripper(True, False)
    assert arm.get_endeffector_gripper() == (True, False)
    arm.set_endeffector_laser(False, False)
    assert arm.get_endeffector_laser() == (False, False)
    assert len(arm.get_endeffector_params()) == 3
    arm.set_infrared_sensor(1, True)
    arm.get_infrared_sensor(1)
    arm.set_color_sensor(2, True)
    arm.get_color_sensor()
    arm.wait(0.01)
    arm.get_pose()
    arm.get_posel()
    arm.clear_alarm()
    arm.get_arm_speed_ratio(0)
    arm.get_arm_speed_ratio(1)
    arm.set_lost_step_params(5)
    arm.set_lost_step_cmd()
    arm.get_lost_step_result()
    arm.set_converyor(arm.Stepper1, True, 100)
    arm.set_jog_common_params(50, 50)
    arm.get_jog_common_params()
    arm.set_cp_params(100, 50)
    arm.wait_for(arm.cp(200, 10, 50))
    arm.wait_for(arm.cp_laser(200, 10, 50, power=40))
    arm.move_to(200, 0, 50)
    arm.jog(JOGCmd.AP_DOWN)
    arm.jog_stop()
    with arm.batch():
        arm.ptp(PTPMode.MOVL_XYZ, 210, 0, 50, 0)
    arm.stop_queue()
    arm.force_stop_queue()
    arm.start_queue()
    arm.queued_cmd_left_space()
    arm.ensure_no_alarms()
    arm.get_device_serial_number()
    arm.get_device_name()
    arm.get_device_version()
