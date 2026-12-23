# End effectors

Control the suction cup, gripper, and laser, and read their state.

Each `set_` method waits until the arm has executed the command (inside [`batch`](queue.md#batch), it only queues it), returns `True`, and raises a [`DobotAlarmError`](errors.md#dobotalarmerror) subclass if the arm reports an alarm. Each `get_` method reads from the arm at once.

| Member | Description |
|---|---|
| [`Magician.set_endeffector_suctioncup`](#set_endeffector_suctioncup) | Set the suction cup state. |
| [`Magician.set_endeffector_gripper`](#set_endeffector_gripper) | Set the gripper state. |
| [`Magician.set_endeffector_laser`](#set_endeffector_laser) | Set the laser state. |
| [`Magician.get_endeffector_suctioncup`](#get_endeffector_suctioncup) | Read the suction cup state. |
| [`Magician.get_endeffector_gripper`](#get_endeffector_gripper) | Read the gripper state. |
| [`Magician.get_endeffector_laser`](#get_endeffector_laser) | Read the laser state. |
| [`Magician.get_endeffector_params`](#get_endeffector_params) | Read the end-effector offsets. |
| [`EndEffectorType`](#endeffectortype) | End-effector identifiers. |

---

## `Magician.set_endeffector_suctioncup` {#set_endeffector_suctioncup}

```python
Magician.set_endeffector_suctioncup(enable, on) -> bool
```

Set the suction cup state.

**Parameters**

| Name | Type | Description |
|---|---|---|
| `enable` | `bool` | Power the suction cup pump. |
| `on` | `bool` | `True` applies suction. `False` releases. |

**Returns** `bool`: `True`.

**Example**

```python
bot.set_endeffector_suctioncup(True, True)  # pick
bot.set_endeffector_suctioncup(True, False)  # release
```

---

## `Magician.set_endeffector_gripper` {#set_endeffector_gripper}

```python
Magician.set_endeffector_gripper(enable, on) -> bool
```

Set the gripper state.

**Parameters**

| Name | Type | Description |
|---|---|---|
| `enable` | `bool` | Power the gripper. |
| `on` | `bool` | `True` closes the gripper. `False` opens it. |

**Returns** `bool`: `True`.

---

## `Magician.set_endeffector_laser` {#set_endeffector_laser}

```python
Magician.set_endeffector_laser(enable, on) -> bool
```

Set the laser state.

**Parameters**

| Name | Type | Description |
|---|---|---|
| `enable` | `bool` | Power the laser driver. |
| `on` | `bool` | `True` turns the laser on. `False` turns it off. |

**Returns** `bool`: `True`.

**See also** [`cp_laser`](motion.md#cp_laser).

---

## `Magician.get_endeffector_suctioncup` {#get_endeffector_suctioncup}

```python
Magician.get_endeffector_suctioncup() -> tuple[bool, bool]
```

Read the suction cup state the arm reports, as set with [`set_endeffector_suctioncup`](#set_endeffector_suctioncup) or the control panel.

**Returns** `tuple[bool, bool]`: `(enable, on)`.

**Raises** [`DobotProtocolError`](errors.md#dobotprotocolerror): the reply is too short.

**Example**

```python
enable, on = bot.get_endeffector_suctioncup()
```

---

## `Magician.get_endeffector_gripper` {#get_endeffector_gripper}

```python
Magician.get_endeffector_gripper() -> tuple[bool, bool]
```

Read the gripper state the arm reports, as set with [`set_endeffector_gripper`](#set_endeffector_gripper) or the control panel.

**Returns** `tuple[bool, bool]`: `(enable, on)`.

**Raises** [`DobotProtocolError`](errors.md#dobotprotocolerror): the reply is too short.

---

## `Magician.get_endeffector_laser` {#get_endeffector_laser}

```python
Magician.get_endeffector_laser() -> tuple[bool, bool]
```

Read the laser state the arm reports, as set with [`set_endeffector_laser`](#set_endeffector_laser) or the control panel.

**Returns** `tuple[bool, bool]`: `(enable, on)`.

**Raises** [`DobotProtocolError`](errors.md#dobotprotocolerror): the reply is too short.

---

## `Magician.get_endeffector_params` {#get_endeffector_params}

```python
Magician.get_endeffector_params() -> tuple[float, float, float]
```

Read the end-effector offsets stored in the arm: the end effector's length along X, Y, and Z. The offsets cannot be changed with pydobotlab.

**Returns** `tuple[float, float, float]`: `(x_bias, y_bias, z_bias)`, mm.

**Raises** [`DobotProtocolError`](errors.md#dobotprotocolerror): the reply is too short.

---

## `EndEffectorType` {#endeffectortype}

```python
class pydobotlab.EndEffectorType(IntEnum)
```

End-effector identifiers.

| Member | Value |
|---|---|
| `LASER` | 0 |
| `SUCTION_CUP` | 1 |
| `GRIPPER` | 2 |
