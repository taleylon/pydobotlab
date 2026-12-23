"""DobotLab behavior: setters wait for the arm, and arm alarms stop the program.

Runs against the simulator, which, like the real arm, executes its queue in
order and does not run it while an alarm is active.
"""

from __future__ import annotations

import struct
import time
from unittest.mock import Mock

import pytest

from pydobotlab import (
    Alarm,
    DobotAlarmError,
    DobotHomingError,
    DobotKinematicError,
    DobotLostStepError,
    DobotOverspeedError,
    DobotQueueFullError,
    DobotSystemAlarmError,
    Magician,
)
from pydobotlab.alarms import alarm_error, decode_alarms, encode_alarms
from pydobotlab.commands import CommandID
from pydobotlab.config import default_config, get_config, set_config
from pydobotlab.protocol import pack, unpack
from pydobotlab.simulator import FakeDobot, get_or_create_fake, install_simulator, stop_all

UNREACHABLE = {"x": -200, "y": 0, "z": 50, "r": 0}  # behind the base


@pytest.fixture
def robot():
    """A connected arm on a fresh simulator, at full speed to keep tests short."""
    import serial as serial_module
    import serial.tools.list_ports as list_ports

    import pydobotlab.simulator as simulator

    saved = (serial_module.Serial, list_ports.comports, simulator._INSTALLED)
    simulator._INSTALLED = False
    install_simulator(arms=1)
    arm = Magician("/dev/sim0", via_broker=False, verbose=False)
    arm.connect()
    arm.motion_params = 100, 100
    yield arm
    arm.disconnect()
    stop_all()
    serial_module.Serial, list_ports.comports, simulator._INSTALLED = saved


def position(arm: Magician) -> tuple[float, float, float]:
    pose = arm.get_pose()
    return round(pose.x, 3), round(pose.y, 3), round(pose.z, 3)


# -- setters wait and return True -------------------------------------------------


def test_motion_params_saves_the_speed_of_this_arm(robot):
    from pydobotlab.config import saved_arm_speed

    robot.motion_params = 40, 20
    assert robot.motion_params == (40, 20)
    assert saved_arm_speed(robot.get_device_serial_number()) == 40  # the panel sets it


def test_ptp_returns_true_after_the_move_has_ended(robot):
    assert robot.ptp(mode=1, x=250, y=30, z=20, r=0) is True
    assert position(robot) == (250, 30, 20)


def test_pick_and_place_runs_in_order_without_wait_calls(robot):
    robot.ptp(mode=1, x=220, y=80, z=0, r=0)
    assert robot.set_endeffector_suctioncup(enable=True, on=True) is True
    assert position(robot) == (220, 80, 0)
    robot.ptp(mode=1, x=220, y=-80, z=0, r=0)
    robot.set_endeffector_suctioncup(enable=True, on=False)
    assert position(robot) == (220, -80, 0)


def test_wait_pauses_the_program(robot):
    start = time.monotonic()
    assert robot.wait(0.3) is True
    assert time.monotonic() - start >= 0.3


def test_set_home_and_settings_return_true(robot):
    robot.ptp(mode=1, x=250, y=0, z=0, r=0)
    assert robot.set_home() is True
    assert position(robot) == (200, 0, 50)
    assert robot.set_do("DO_01", 1) is True


# -- alarms stop the program --------------------------------------------------------


def test_unreachable_target_raises_at_the_ptp_call(robot):
    with pytest.raises(DobotKinematicError) as raised:
        robot.ptp(mode=1, **UNREACHABLE)
    assert raised.value.alarms == ["PLAN_INVERSE_CALCULATION"]  # target out of the workspace
    assert "clear_alarm()" in str(raised.value)


def test_arm_refuses_every_command_until_the_alarm_is_cleared(robot):
    with pytest.raises(DobotKinematicError):
        robot.ptp(mode=1, **UNREACHABLE)
    with pytest.raises(DobotKinematicError):
        robot.set_endeffector_suctioncup(enable=True, on=True)

    assert robot.clear_alarm() is True
    assert robot.ptp(mode=1, x=230, y=0, z=30, r=0) is True


def test_set_home_homes_during_an_alarm_and_clears_it(robot):
    robot.ptp(mode=1, x=250, y=40, z=0, r=0)
    with pytest.raises(DobotKinematicError):
        robot.ptp(mode=1, **UNREACHABLE)
    assert robot.set_home() is True  # as in DobotLab: no alarm error, the arm homes
    assert position(robot) == (200, 0, 50)
    assert not robot.get_alarms()


def test_set_home_raises_for_an_alarm_that_comes_back_after_homing(robot, monkeypatch):
    lasting = decode_alarms(encode_alarms([Alarm.PUBLIC_ANGLE_SENSOR_READ]))
    monkeypatch.setattr(robot, "get_alarms", lambda: lasting)
    with pytest.raises(DobotSystemAlarmError):
        robot.set_home()
    assert position(robot) == (200, 0, 50)  # homing itself ran


def test_set_home_raises_when_the_arm_stops_before_home(robot):
    config = default_config()
    config["motion"]["home_stall_seconds"] = 0.5
    set_config(config)
    robot.ptp(mode=1, x=250, y=0, z=0, r=0)
    get_or_create_fake("/dev/sim0")._queue_running = False  # homing neither moves nor ends
    with pytest.raises(DobotHomingError, match="Something may be blocking the arm"):
        robot.set_home()
    assert robot.ptp(mode=1, x=230, y=0, z=30, r=0) is True  # the arm takes new commands
    assert position(robot) == (230, 0, 30)
    assert robot.set_home() is True  # and homes again
    assert position(robot) == (200, 0, 50)


def test_device_time_counts_from_when_the_arm_started(robot):
    assert robot.get_device_time() >= 60_000  # the simulated arm started a minute ago
    get_or_create_fake("/dev/sim0").restart()
    assert robot.get_device_time() < 1_000


def test_commands_queued_before_an_alarm_do_not_resume_after_clearing(robot):
    with pytest.raises(DobotKinematicError):
        with robot.batch():
            robot.ptp(mode=1, **UNREACHABLE)
            robot.ptp(mode=1, x=260, y=0, z=0, r=0)
    robot.clear_alarm()
    time.sleep(0.3)
    assert position(robot) == (200, 0, 50)


def arm_with_lasting_alarms(alarms: list[Alarm]) -> Magician:
    """An arm whose alarms stay active whatever is sent to it."""
    arm = Magician(auto_start_queue=False)
    arm._transport = Mock(is_open=True)
    encoded = encode_alarms(alarms)

    def send_frame(command_id, control, params):
        if command_id == CommandID.GET_ALARMS_STATE:
            return unpack(pack(command_id, 0, encoded))
        return unpack(pack(command_id, control))

    arm._transport.send_frame.side_effect = send_frame
    return arm


def test_clear_alarm_raises_and_keeps_an_alarm_whose_cause_remains():
    arm = arm_with_lasting_alarms([Alarm.LIMIT_POS_J2])
    with pytest.raises(DobotKinematicError, match="still active after clear_alarm"):
        arm.clear_alarm()


def test_a_limit_alarm_says_to_jog_the_arm_back():
    messages = get_config()["messages"]
    arm = arm_with_lasting_alarms([Alarm.LIMIT_POS_PARALLELOGRAM])
    with pytest.raises(DobotKinematicError) as raised:
        arm.ensure_no_alarms()
    assert messages["limit_alarm_remedy"] in str(raised.value)
    assert "X- or J3+" in str(raised.value)
    with pytest.raises(DobotKinematicError) as raised:
        arm.clear_alarm()
    assert messages["limit_alarm_persists_remedy"] in str(raised.value)


def test_other_alarms_say_to_clear_them():
    messages = get_config()["messages"]
    arm = arm_with_lasting_alarms([Alarm.PUBLIC_ANGLE_SENSOR_READ])
    with pytest.raises(DobotSystemAlarmError) as raised:
        arm.ensure_no_alarms()
    assert messages["alarm_remedy"] in str(raised.value)
    with pytest.raises(DobotSystemAlarmError) as raised:
        arm.clear_alarm()
    assert messages["alarm_persists_remedy"] in str(raised.value)


@pytest.mark.parametrize(
    ("alarm", "error_class"),
    [
        (Alarm.PLAN_INVERSE_SINGULARITY, DobotKinematicError),
        (Alarm.MOVE_INVERSE_LIMIT, DobotKinematicError),
        (Alarm.LIMIT_NEG_J4, DobotKinematicError),
        (Alarm.LIMIT_POS_PARALLELOGRAM, DobotKinematicError),
        (Alarm.OVERSPEED_J3, DobotOverspeedError),
        (Alarm.LOST_STEP_J1, DobotLostStepError),
        (Alarm.PUBLIC_ANGLE_SENSOR_READ, DobotSystemAlarmError),
        (0x70, DobotAlarmError),  # not in the ALARM Description
    ],
)
def test_each_alarm_group_has_its_exception(alarm, error_class):
    active = decode_alarms(encode_alarms([alarm]))
    error = alarm_error(active, "heading", "remedy")
    assert type(error) is error_class
    assert isinstance(error, DobotAlarmError)
    assert error.alarms == active.names()


# -- batch ----------------------------------------------------------------------------


def test_batch_queues_inside_the_block_and_waits_at_its_end(robot):
    with robot.batch():
        robot.ptp(mode=2, x=230, y=20, z=10, r=0)
        robot.ptp(mode=2, x=230, y=-20, z=10, r=0)
        assert position(robot) == (200, 0, 50)  # nothing runs inside the block
    assert position(robot) == (230, -20, 10)


def test_batch_discards_its_commands_when_the_block_raises(robot):
    with pytest.raises(RuntimeError):
        with robot.batch():
            robot.ptp(mode=2, x=230, y=20, z=10, r=0)
            raise RuntimeError("error in the program")
    time.sleep(0.3)
    assert position(robot) == (200, 0, 50)


def test_batch_fills_the_queue_to_its_last_slot(robot):
    get_or_create_fake("/dev/sim0").queue_capacity = 3
    with robot.batch():
        for y in (10, 20, 30):
            robot.ptp(mode=2, x=230, y=y, z=10, r=0)
    assert position(robot) == (230, 30, 10)


def sent_targets(arm: Magician) -> list[float]:
    """The y of every PTP move sent to the arm from now on, in order."""
    targets = []
    send = arm._send_command

    def recording_send(command_id, params=b"", **options):
        if command_id == CommandID.SET_PTP_CMD:
            targets.append(struct.unpack("<B4f", params)[2])
        return send(command_id, params, **options)

    arm._send_command = recording_send
    return targets


def test_batch_longer_than_the_queue_runs_every_command_in_order(robot):
    get_or_create_fake("/dev/sim0").queue_capacity = 3
    sent = sent_targets(robot)
    targets = [10, 20, 30, 40, 50, 40, 30, 20, 10, 0]
    with robot.batch():
        for y in targets:
            robot.ptp(mode=2, x=230, y=y, z=10, r=0)
        assert sent == [10, 20, 30]  # the rest wait until the block ends
        assert position(robot) == (200, 0, 50)
    assert sent == targets
    assert robot.queued_cmd_current_index() == len(targets)  # the arm dropped none
    assert position(robot) == (230, 0, 10)


def test_batch_sends_only_into_free_slots(robot):
    arm = get_or_create_fake("/dev/sim0")
    arm.queue_capacity = 3
    queue_lengths = []
    enqueue = arm.enqueue

    def recording_enqueue(*args, **options):
        queue_lengths.append(len(arm._queue))
        return enqueue(*args, **options)

    arm.enqueue = recording_enqueue
    with robot.batch():
        for _ in range(12):
            robot.wait(0.05)
    assert len(queue_lengths) == 12
    assert max(queue_lengths) < 3


def test_cp_returns_the_index_of_a_command_that_waits(robot):
    get_or_create_fake("/dev/sim0").queue_capacity = 3
    with robot.batch():
        indexes = [robot.cp(230, y, 10) for y in range(8)]
    assert indexes == list(range(indexes[0], indexes[0] + 8))
    assert robot.queued_cmd_current_index() == indexes[-1]


def test_long_batch_runs_nothing_when_the_block_raises(robot):
    get_or_create_fake("/dev/sim0").queue_capacity = 3
    with pytest.raises(RuntimeError):
        with robot.batch():
            for y in (10, 20, 30, 40, 50):
                robot.ptp(mode=2, x=230, y=y, z=10, r=0)
            raise RuntimeError("error in the program")
    time.sleep(0.3)
    assert position(robot) == (200, 0, 50)
    sent = sent_targets(robot)
    with robot.batch():  # sends none of the commands of the batch before it
        robot.ptp(mode=2, x=230, y=-10, z=10, r=0)
    assert sent == [-10]


def test_alarm_in_a_long_batch_raises_and_stops_it(robot):
    get_or_create_fake("/dev/sim0").queue_capacity = 3
    with pytest.raises(DobotKinematicError):
        with robot.batch():
            for y in (10, 20, 30, 40):
                robot.ptp(mode=2, x=230, y=y, z=10, r=0)
            robot.ptp(mode=1, **UNREACHABLE)
            for y in range(20):
                robot.ptp(mode=2, x=230, y=y, z=10, r=0)
    assert position(robot) == (230, 40, 10)
    robot.clear_alarm()
    time.sleep(0.3)
    assert position(robot) == (230, 40, 10)  # the rest of the batch was discarded


def test_batch_raises_when_the_arm_drops_a_command(robot):
    get_or_create_fake("/dev/sim0").queue_capacity = 3
    robot.queued_cmd_left_space = lambda: 5  # as if others then filled two of the slots
    with pytest.raises(DobotQueueFullError, match="did not take command 4"):
        with robot.batch():
            for y in (10, 20, 30, 40):
                robot.ptp(mode=2, x=230, y=y, z=10, r=0)
    time.sleep(0.3)
    assert position(robot) == (200, 0, 50)


def test_batch_stops_when_the_arm_drops_a_command_while_it_runs(robot):
    get_or_create_fake("/dev/sim0").queue_capacity = 3
    free_slots = iter([3])
    robot.queued_cmd_left_space = lambda: next(free_slots, 5)
    with pytest.raises(DobotQueueFullError, match="did not take command 4"):
        with robot.batch():
            robot.wait(1)  # keeps the queue full
            for y in (10, 20, 30, 40):
                robot.ptp(mode=2, x=230, y=y, z=10, r=0)
    time.sleep(0.3)
    assert position(robot) == (200, 0, 50)


def test_batch_reads_the_free_space_once(robot):
    reads = []
    read_free_space = robot.queued_cmd_left_space

    def counting_read():
        reads.append(1)
        return read_free_space()

    robot.queued_cmd_left_space = counting_read
    with robot.batch():
        for y in (10, 20, 30):
            robot.ptp(mode=2, x=230, y=y, z=10, r=0)
    assert len(reads) == 1


def test_commands_outside_a_batch_do_not_read_the_free_space(robot):
    robot.queued_cmd_left_space = Mock(side_effect=AssertionError("read outside a batch"))
    robot.ptp(mode=2, x=230, y=10, z=10, r=0)
    assert position(robot) == (230, 10, 10)


def test_simulator_reports_the_free_space_of_its_queue():
    arm = FakeDobot("/dev/sim-space", queue_capacity=5)
    try:
        arm.handle_frame(pack(CommandID.SET_QUEUED_CMD_STOP_EXEC, 1))
        move = struct.pack("<B4f", 1, 260.0, 0.0, 50.0, 0.0)
        arm.handle_frame(pack(CommandID.SET_PTP_CMD, 3, move))
        arm.handle_frame(pack(CommandID.SET_PTP_CMD, 3, move))
        reply = unpack(arm.handle_frame(pack(CommandID.GET_QUEUED_CMD_LEFT_SPACE, 0)))
        assert struct.unpack("<I", reply.params[:4]) == (3,)
    finally:
        arm.stop()


def test_simulator_drops_a_command_sent_to_a_full_queue():
    arm = FakeDobot("/dev/sim-full", queue_capacity=2)
    try:
        arm.handle_frame(pack(CommandID.SET_QUEUED_CMD_STOP_EXEC, 1))
        move = struct.pack("<B4f", 1, 260.0, 0.0, 50.0, 0.0)
        replies = [unpack(arm.handle_frame(pack(CommandID.SET_PTP_CMD, 3, move))) for _ in range(4)]
        indexes = [struct.unpack("<Q", reply.params[:8])[0] for reply in replies]
        assert indexes == [1, 2, 2, 2]  # as the real arm answers
    finally:
        arm.stop()


# -- the simulator queue and the shared arm -------------------------------------------


def test_simulator_runs_a_later_command_only_after_the_move_before_it():
    arm = FakeDobot("/dev/sim-order", speed_mm_per_s=100.0)
    try:
        move = struct.pack("<B4f", 1, 260.0, 0.0, 50.0, 0.0)
        arm.handle_frame(pack(CommandID.SET_PTP_CMD, 3, move))
        suction = unpack(
            arm.handle_frame(pack(CommandID.GET_SET_END_EFFECTOR_SUCTION_CUP, 3, b"\x01\x01"))
        )
        (suction_index,) = struct.unpack("<Q", suction.params[:8])
        current = unpack(arm.handle_frame(pack(CommandID.GET_QUEUED_CMD_CURRENT_INDEX, 0)))
        assert struct.unpack("<Q", current.params[:8])[0] < suction_index
    finally:
        arm.stop()


def test_a_finished_program_leaves_the_queue_running_for_the_next_one(robot):
    robot.ptp(mode=1, x=240, y=0, z=40, r=0)
    robot.disconnect()
    panel_side = Magician("/dev/sim0", via_broker=False, verbose=False, auto_start_queue=False)
    panel_side.connect()
    try:
        assert panel_side.set_home() is True
    finally:
        panel_side.disconnect()
