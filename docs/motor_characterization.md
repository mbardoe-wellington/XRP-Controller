# Measure your XRP's drivetrain

Can you predict how much motor effort a wheel needs from its velocity and
acceleration? Collect one step response at a time. Estimate a separate model
for each wheel, then test both on runs you kept out of the fit.

    u = kS sign(v) + kV v + kA a

Here v is signed wheel speed in cm/s and a is acceleration in cm/s². Forward
is positive. Start with normalized input u (a fraction of full motor effort).
The laptop analysis reads files only. Nothing sends gains to the robot.

## Try the analysis before driving

From the project root in the laptop terminal, run this as one command.

    python analysis/characterize.py analysis/synthetic/training.csv --validate analysis/synthetic/validation.csv --output practice

Open `practice/index.html` in a browser. The left and right CSVs beside it
show every sample's trial, time, phase, input, calculated velocity and
acceleration, classification, residual and final prediction error. The
script needs only standard Python. Use a fresh output folder for each
investigation because another run replaces the reports there.

[The generator](../analysis/make_synthetic.py) integrates the ideal response
to a step, with an unrelated decay after power removal. It supplies 8
training and 4 new validation runs. The artificial pack is 6 V throughout.

| Synthetic wheel | kS | kV | kA |
| --- | ---: | ---: | ---: |
| Left | 0.060 | 0.008 | 0.0012 |
| Right | 0.080 | 0.009 | 0.0018 |

These are invented classroom data. Differences from the fit arise even
without noise because we sample a continuous curve at discrete times. Run
`python analysis/make_synthetic.py` to regenerate the two practice files.

## Set up on the floor

1. Use a level, open lane with space on both sides and beyond both ends.
   Work with a partner who can cut motor power. Keep people, cables, edges
   and obstacles out of the route. The travel cutoff measures wheel rotation
   and cannot contain a coasting or slipping robot. Keep hands off moving wheels.
2. With motor power disabled, install [the Wellington library](../README.md#install-the-library-with-thonny)
   on the XRP. In the laptop driver station select **Tools → Browse Examples**
   and open a copy of 09 in Thonny. Upload that single Python file to the
   XRP using **View → Files**. Stop any other robot program. Run the file
   using the XRP MicroPython interpreter. The analysis folder stays on the laptop.
   Avoid tethered driving. Use the classroom's approved untethered startup
   procedure and verify the correct program is running after any reset.
3. Run `python driver_station.py` in the laptop environment. Scan and connect
   to **Wellington-XRP-Motor**. With no driving keys pressed, roll the unpowered
   robot forward by hand over a measured distance. Both distance readings
   should increase by roughly that distance and decrease rolling backward.
   Idle displacement uses the program's initial position. Check both signs
   and scale before proceeding. Resolve discrepancies first.
4. With motor power still disabled, practice the start and stop sequence
   below. Confirm G release, Space, focus loss and disconnection abort trials.
   Reconnect with keys released. A disconnected run may simply end in the
   CSV without an abort row. The analysis rejects unfinished recordings.
5. Mark the starting axle position. For the first powered check use the
   defaults except lower `power_ms` to 300 and `limit_cm` to 15. With the
   area clear, enable motor power and repeat the short test. Confirm the
   direction and actual stopping behavior. If unexpected motion occurs,
   cut motor power. Do not proceed until the cause is understood.

### Controls and limits

Edit the numerical rows only while stopped. Wait for each accepted value.
Settings are frozen when the trial starts. A partial edit cannot change an
active step. Restarting the script restores defaults.

| Setting | Default | Allowed |
| --- | ---: | --- |
| left_set, right_set | 0.20 each | −0.45 to +0.45, difference at most 0.10 |
| power_ms | 800 | 300–2200 ms |
| post_ms | 900 | 300–1800 ms |
| limit_cm | 45 | 5–100 cm per wheel |
| sample_ms | 50 | 40–100 ms |
| tail_ms | 350 | 250–700 ms for the console end mean |

Use the same sign on both sides. Opposed signs and two zeros are rejected.
Set both negative for reverse. Slightly different efforts can produce a turn.
Fit the two wheels separately even when their commands match.

- Click the dashboard. Release Enter and wait for `trial_can_start` to be 1.
  **Hold G, tap Enter once, and keep holding G until the trial ends.**
  The first second is stationary. Motion over 0.5 cm during baseline aborts.
  The robot applies constant efforts, commands zero, then measures coast.
  There is no steering correction, speed control or automatic next run.
- **Space or releasing G aborts.** The dashboard clears keys on focus loss.
  This example requires G in fresh packets. Other autonomous examples may
  keep moving when focus changes. Keep the dashboard focused. A 250 ms
  command timeout, a control loop gap over 100 ms, a 5.5 s total limit,
  or accumulated absolute travel of either wheel reaching its limit also
  aborts. Zero effort is requested on exit or exception. These software
  checks require the robot loop to run. They cannot protect against every
  hardware fault or interpreter stall.
- The program requests coast at zero. Expect some continued travel.
  Completion means the observation time expired, not proof of rest. Confirm
  physical rest before approaching. Increase post time if the final speed
  is still substantial. Release keys, disable motor power and reposition by
  hand before the next trial. A fresh Enter press is required.

## Record evidence

Select Graph 1 for both wheel velocities, Graph 2 for both efforts and Graph 3
for distance if desired. Graph selection and Save selection are independent.
Scroll the channel table. Check **Save** for all of these analysis inputs.

    trial_number  trial_time_s  trial_phase  sample_index
    left_effort  right_effort  left_distance_cm  right_distance_cm

The recorder adds `robot_time_ms`. Also save **left_encoder**, **right_encoder**
and **battery_voltage** when visible, plus the seven settings above. Keep
the original CSV. The analysis never rewrites its input. For comparing the
display with the calculation, save the remaining measurements below.

- `trial_phase` uses 0 idle, 1 baseline, 2 powered, 3 coast, 4 complete,
  5 aborted. Idle preview uses trial 0. Each start increments the trial
  number and resets displacement, time and index. Keep each program session
  in its own file. A row at a phase change records the new command, while
  the distance just accumulated belongs to the preceding interval.
- `left_effort`, `right_effort` are the signed commands actually sent to
  set_effort, including zeros. They are distinct from the requested settings.
  Motor terminal voltage, current and delivered torque are not measured.
- `left_encoder`, `right_encoder` are signed XRPLib counts without trial
  zeroing when supported. Distance comes from XRPLib's direction-corrected
  revolutions times π times wheel diameter (standard default 6 cm).
  `distance_cm` and `velocity_cm_s` are left/right means.
  `heading_deg`, if available, is (right cm − left cm) divided by wheel
  track in cm, times 180/π. This is encoder geometry, not an IMU reading.
- `trial_time_s` is the measurement clock, based on rollover-safe tick
  differences. `loop_time_ms` is the latest control-loop interval.
  `robot_time_ms` is the existing robot telemetry timestamp at queueing.
  Bluetooth can lag. Use differences in trial time for derivatives.
- `left_velocity_cm_s` and `right_velocity_cm_s` divide position change by
  actual elapsed seconds. `left_acceleration_cm_s2` and
  `right_acceleration_cm_s2` divide velocity change by the time between
  successive interval midpoints. Initial unavailable rates show zero.
  With evenly spaced samples velocity lags about half a sample and
  acceleration one sample. There is no additional smoothing.

Click **Record CSV** before the baseline. Give each recording a distinct name.
Wait for the completion summary and the last rows to arrive before stopping
recording. The console reports end means, left minus right, peak absolute
speed and wheel acceleration, signed travel during power and coast, and
heading if available. A short end mean does not establish steady motion.
If the trial aborts or drops samples, repeat it. If delivery falls behind,
increase sample_ms. Avoid long intervals that hide the launch transient.

## Design your dataset

First identify the smallest effort that consistently starts motion in
each direction. Log failed starts separately. Breakaway effort can differ
from the fitted rolling friction term. Collect at least four well-spaced
moving efforts in each direction with repeats. Choose the time and distance
so speed can settle without hitting the cutoff. Never expand the lane
limits just to get a fit. Reserve **separate** recordings at other efforts
and on repeat runs for validation before looking at results.

Keep mass, battery condition and floor consistent. Measure actual axle
travel with a tape and compare to encoders. Compare peak acceleration,
stopping distance and heading drift at equal efforts. Then change one factor
such as surface, mass or battery charge. Does the model still predict well?
Slip, tire size and loading can affect both sides differently.

## Work the mathematics

1. Pick three adjacent powered positions. Divide each change by its own
   interval (h then k seconds) to get slopes b and c. The laptop computes
   v = (k b + h c)/(h+k) and a = 2(c−b)/(h+k) at the middle timestamp.
   This is a local quadratic derivative with one future sample and no
   extra filter. At 50 ms spacing, positions 0, 0.5, 1.2 cm give slopes
   10 and 14 cm/s, v = 12 cm/s and a = 80 cm/s². Noise grows rapidly
   with differentiation. Compare repeat runs before trusting a spike.
2. Inspect the flags in the output CSV. Only complete sequential trials
   qualify. Reject coast, mixed phases, zero commands, opposite motion,
   intervals outside 10–150 ms and |v| below 3 cm/s (below 0.01 is
   stationary). Terminal and phase-edge samples do not enter either fit.
3. Take one average per stable end interval. The last contiguous 0.30 s
   of interior powered points needs at least four samples and speed range
   no larger than the greater of 1.5 cm/s or 8% of absolute mean speed.
   The offline rule is independent of the console tail setting. Examine
   the actual graph for creeping trends. Compare forward and reverse points.
4. For steady motion set a ≈ 0. Fold the two directions together using
   x = |v| and y = u sign(v). The slope of y against x is kV and the
   intercept is kS. For example, (10, 0.14) and (30, 0.30) give
   kV = 0.16/20 = 0.008 and kS = 0.14 − 0.008 × 10 = 0.06. The script
   uses all qualifying trial means and prints its least-squares diagnostics.
5. Compute residual r = u − kS sign(v) − kV v. At u = 0.252, v = 12
   and a = 80, the example gives r = 0.096 and kA = 0.0012. Across
   accelerating samples the slope through zero is Σ(a r)/Σ(a²).
   The script requires |a| ≥ 15 cm/s², speed increasing in magnitude,
   and at least six points across two trials outside the steady windows.
   A powered transient can qualify even if its trial never settled.
   Unpowered stopping behavior needs a separate model.
6. Repeat independently for the other wheel. For normalized input the
   units of kS, kV and kA are dimensionless, s/cm and s²/cm respectively.
   With `--volts`, input is command × measured pack volts and the units
   become V, V·s/cm and V·s²/cm. This approximates effective voltage.
   It ignores driver losses and PWM details. Missing pack readings prevent
   using those trials in voltage mode. Never substitute a nominal voltage.

## Check predictions on new runs

    python analysis/characterize.py forward.csv reverse.csv --validate unseen.csv --output my_results

Add `--volts` and choose a separate output folder for the voltage model.
Check that measured voltage is plausible on your board. Compare errors in
the same units. Training files determine the constants. Validation uses
those constants unchanged to predict input from measured v and a. It does
not predict a whole trajectory. Do not reuse training rows for validation.

Read the signed error (observed input minus model), its mean (bias), and
root mean square error (RMSE). R² compares squared errors with the spread
of measured inputs. It is undefined within a constant-input trial. Look
for systematic residuals by direction, high-speed errors and left/right
differences. A large error on new trials matters even if training R² is
near one. Overlapping derivative windows are correlated. A high sample
count is not the same as independent experiments. If a warning appears,
collect better trials instead of treating the estimates as controller gains.

## Hardware references and verification

Reviewed XRPLib [drive geometry and effort](https://github.com/Open-STEM/XRP_MicroPython/blob/main/XRPLib/differential_drive.py),
[encoder direction, counts and zero behavior](https://github.com/Open-STEM/XRP_MicroPython/blob/main/XRPLib/encoded_motor.py)
and [battery sensing](https://github.com/Open-STEM/XRP_MicroPython/blob/main/XRPLib/board.py).
Firmware versions vary. Confirm sign, voltage, actual coast behavior, timing,
packet delivery and all stops on the classroom hardware before student use.
Automated checks use simulated hardware. No controller deployment is included.
