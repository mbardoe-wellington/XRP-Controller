"""Measure a single drivetrain step. Hold G and tap Enter. Space aborts.
Category: Motor characterization
"""
import math
import time

IDLE, BASELINE, POWERED, STOPPING, COMPLETE, ABORTED = range(6)
PHASES = ("Idle", "Baseline", "Powered", "Coasting", "Complete", "Aborted")
MAX_MS = 5500
MAX_CM = 100
MAX_EFFORT = 0.45
# name, initial, minimum, maximum, decimal places
SETTINGS = (
    ("left_set", .20, -.45, .45, 3),
    ("right_set", .20, -.45, .45, 3),
    ("power_ms", 800, 300, 2200, 0),
    ("post_ms", 900, 300, 1800, 0),
    ("limit_cm", 45, 5, 100, 0),
    ("sample_ms", 50, 40, 100, 0),
    ("tail_ms", 350, 250, 700, 0),
)


def settings(keyboard):
    return {name: keyboard.data(name, initial, tunable=True, minimum=low,
                                maximum=high, decimals=digits)
            for name, initial, low, high, digits in SETTINGS}


def valid(p):
    for name, _, low, high, digits in SETTINGS:
        value = p.get(name)
        if type(value) not in (int, float) or not low <= value <= high:
            return False
        if not digits and int(value) != value:
            return False
    left, right = p["left_set"], p["right_set"]
    return (0 < max(abs(left), abs(right)) <= MAX_EFFORT and
            left * right >= 0 and abs(left - right) <= .10 + 1e-6)


def rates(delta_cm, dt, old_v, old_dt):
    # Velocities represent interval midpoints, not interval endpoints.
    v = delta_cm / dt
    a = 2 * (v - old_v) / (dt + old_dt) if old_dt else 0
    return v, a


def summary(rows, tail_ms):
    powered = [r for r in rows if r["trial_phase"] == POWERED]
    stop = next(r for r in rows if r["trial_phase"] == STOPPING)
    tail = [r for r in powered if r["trial_time_s"] >= stop["trial_time_s"] - tail_ms / 1000]
    final = rows[-1]
    # A phase boundary can split a regular interval into a very short sample.
    peaks = [rows[i] for i in range(2, len(rows))
             if min(rows[j]["trial_time_s"] - rows[j-1]["trial_time_s"]
                    for j in (i-1, i)) >= .02] or rows
    message = "Trial %d complete." % final["trial_number"]
    if tail:
        left = sum(r["left_velocity_cm_s"] for r in tail) / len(tail)
        right = sum(r["right_velocity_cm_s"] for r in tail) / len(tail)
        message += " End mean L/R/center %.2f/%.2f/%.2f cm/s, L-R %.2f." % (
            left, right, (left + right) / 2, left - right)
    message += " Powered %.2f cm, coast %.2f cm. Peak |center speed| %.2f cm/s, |wheel a| %.2f cm/s^2." % (
        stop["distance_cm"], final["distance_cm"] - stop["distance_cm"],
        max(abs(r["velocity_cm_s"]) for r in peaks),
        max(max(abs(r["left_acceleration_cm_s2"]), abs(r["right_acceleration_cm_s2"])) for r in peaks))
    if "heading_deg" in final:
        message += " Encoder heading %.1f deg." % final["heading_deg"]
    return message


class Trial:
    def __init__(self, drive, battery=None):
        self.drive = drive
        self.battery = battery
        self.number = 0
        self.phase = IDLE
        self.armed = False
        self.rows = []
        self.index = 0
        self.effort = (0, 0)
        self.messages = []
        self.reason = ""
        self.old_v = [0, 0]
        self.sample_time = None

    def active(self):
        return self.phase in (BASELINE, POWERED, STOPPING)

    def change(self, phase, reason=""):
        self.effort = ((self.p["left_set"], self.p["right_set"])
                       if phase == POWERED else (0, 0))
        self.drive.set_effort(*self.effort)
        self.phase = phase
        self.phase_start = self.elapsed
        self.reason = reason
        self.messages.append("Trial %d: %s %s" % (self.number, PHASES[phase], reason))

    def positions(self):
        return (self.drive.get_left_encoder_position(), self.drive.get_right_encoder_position())

    def start(self, now, p):
        self.p = p.copy()
        self.number += 1
        self.start_tick = self.last_tick = now
        self.elapsed = self.phase_start = 0
        self.origin = self.previous = self.positions()
        self.travel = [0, 0]
        self.rows = []
        self.index = 0
        self.sample_time = None
        self.old_dt = 0
        self.old_v = [0, 0]
        self.change(BASELINE)

    def step(self, now, connected, keys, p):
        if not self.active():
            if not connected or "space" in keys or self.index < len(self.rows):
                self.armed = False
                return
            if "enter" not in keys:
                self.armed = True
                return
            ready = self.armed and "g" in keys
            self.armed = False
            if not ready:
                return
            if not valid(p):
                self.messages.append("Check effort limits, direction and timing. Release Enter.")
                return
            self.start(now, p)

        self.elapsed = time.ticks_diff(now, self.start_tick)
        loop_ms = time.ticks_diff(now, self.last_tick)
        self.last_tick = now
        age = self.elapsed - self.phase_start
        before = self.phase
        if not connected or "space" in keys or "g" not in keys:
            self.change(ABORTED, "Link lost, Space or G released.")
        elif self.elapsed >= MAX_MS or loop_ms > 100 or self.elapsed < 0:
            self.change(ABORTED, "Time limit or delayed control loop.")

        pos = self.positions()
        for i in range(2):
            self.travel[i] += abs(pos[i] - self.previous[i])
        self.previous = pos
        if not all(math.isfinite(x) for x in pos):
            raise ValueError("Invalid encoder position")
        if self.active():
            if max(self.travel) >= min(MAX_CM, self.p["limit_cm"]):
                self.change(ABORTED, "Wheel travel limit.")
            elif self.phase == BASELINE:
                if max(self.travel) > .5:
                    self.change(ABORTED, "Movement during baseline.")
                elif age >= 1000:
                    self.change(POWERED)
            elif self.phase == POWERED and age >= min(2200, self.p["power_ms"]):
                self.change(STOPPING)
            elif self.phase == STOPPING and age >= self.p["post_ms"]:
                self.change(COMPLETE)

        if (self.sample_time is None or before != self.phase or
                self.elapsed - self.sample_time >= self.p["sample_ms"]):
            self.sample(pos, loop_ms)
            if self.phase == COMPLETE:
                self.messages.append(summary(self.rows, self.p["tail_ms"]))

    def sample(self, pos, loop_ms):
        dt = (self.elapsed - self.sample_time) / 1000 if self.sample_time is not None else 0
        row = {"trial_number": self.number, "trial_time_s": self.elapsed / 1000,
               "trial_phase": self.phase, "sample_index": len(self.rows),
               "loop_time_ms": loop_ms, "trial_can_start": 0}
        for i, side in enumerate(("left", "right")):
            v, a = rates(pos[i] - self.last_pos[i], dt, self.old_v[i], self.old_dt) if dt else (0, 0)
            self.old_v[i] = v
            row[side + "_effort"] = self.effort[i]
            row[side + "_distance_cm"] = round(pos[i] - self.origin[i], 5)
            row[side + "_velocity_cm_s"] = round(v, 3)
            row[side + "_acceleration_cm_s2"] = round(a, 3)
            motor = getattr(self.drive, side + "_motor", None)
            if hasattr(motor, "get_position_counts"):
                row[side + "_encoder"] = motor.get_position_counts()
        self.old_dt = dt
        self.last_pos = pos
        self.sample_time = self.elapsed
        left, right = row["left_distance_cm"], row["right_distance_cm"]
        row["distance_cm"] = (left + right) / 2
        row["velocity_cm_s"] = round(sum(self.old_v) / 2, 3)
        track = getattr(self.drive, "wheel_track", 0)
        if track > 0:
            row["heading_deg"] = round((right - left) * 180 / (math.pi * track), 3)
        if self.battery:
            try:
                voltage = self.battery()
                if voltage > 0 and math.isfinite(voltage):
                    row["battery_voltage"] = round(voltage, 4)
            except (OSError, ValueError, NotImplementedError):
                self.battery = None
        if self.number:
            row.update(self.p)
        self.rows.append(row)


def run(drive, keyboard, battery=None):
    drive.set_effort(0, 0)
    try:
        drive.set_zero_effort_behavior(False)
        trial = Trial(drive, battery)
        preview = Trial(drive, battery)
        preview.origin = preview.positions()
        preview.elapsed = 0
        keyboard.set_telemetry_interval(5)
        last_idle = None
        p = {}
        while True:
            busy = trial.active() or trial.index < len(trial.rows)
            keyboard.update(allow_changes=not busy)
            connected = keyboard.is_connected()
            keys = keyboard.get_pressed_keys()
            now = time.ticks_ms()
            if not busy and connected and (last_idle is None or
                    time.ticks_diff(now, last_idle) >= 400 or keyboard.just_pressed("enter")):
                if last_idle is None and trial.phase == ABORTED:
                    trial.messages.append(trial.reason)
                p = settings(keyboard)
                last_idle = now
                # Advertise columns before students choose Save and start recording.
                preview.rows = []
                preview.sample_time = None
                preview.sample(preview.positions(), 0)
                status = preview.rows[0]
                status["trial_can_start"] = int(trial.armed and valid(p))
                keyboard.send_data(status)

            trial.step(now, connected, keys, p)
            if not connected:
                last_idle = None
                keyboard.set_telemetry_interval(5)
                trial.messages = []
                trial.index = len(trial.rows)
            elif trial.index < len(trial.rows):
                # Zero interval keeps each measurement separate. Retry a full queue.
                keyboard.set_telemetry_interval(0)
                if keyboard.send_data(trial.rows[trial.index]):
                    trial.index += 1
                    if not trial.active() and trial.index == len(trial.rows):
                        keyboard.set_telemetry_interval(5)
                        last_idle = now
            # Send the completion summary only after all samples have been queued.
            if (connected and trial.messages and
                    (trial.active() or trial.index == len(trial.rows)) and
                    keyboard.send_telemetry(trial.messages[0])):
                trial.messages.pop(0)
            time.sleep_ms(1)
    finally:
        drive.set_effort(0, 0)


if __name__ == "__main__":
    from XRPLib.differential_drive import DifferentialDrive
    from wellington_xrp import WirelessKeyboard

    drive = DifferentialDrive.get_default_differential_drive()
    drive.set_effort(0, 0)
    battery = None
    try:
        from XRPLib.board import Board
        battery = Board.get_default_board().get_battery_voltage
    except (ImportError, AttributeError, OSError):
        pass
    run(drive, WirelessKeyboard(name="Wellington-XRP-Motor", timeout_ms=250), battery)
