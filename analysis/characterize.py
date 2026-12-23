"""Two transparent least-squares fits per wheel. No robot connection needed."""
import argparse
import csv
from html import escape
from math import copysign, isfinite, sqrt
from pathlib import Path
from statistics import mean

SIDES = ("left", "right")
REQUIRED = ("robot_time_ms", "trial_number", "trial_phase", "trial_time_s",
            "sample_index", "left_distance_cm", "right_distance_cm",
            "left_effort", "right_effort")
LOW_SPEED = 3.0       # cm/s
MIN_ACCEL = 15.0      # cm/s^2
WINDOW = .30          # seconds


def read_trials(path, volts=False):
    """Keep a reboot or repeated trial number from joining unrelated rows."""
    trials = []
    current = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = REQUIRED + (("battery_voltage",) if volts else ())
        missing = set(fields) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path}: missing Save columns: {', '.join(sorted(missing))}")
        for record in reader:
            if not record["trial_number"]:  # Parameter-only batch
                continue
            try:
                row = {key: float(record[key]) for key in REQUIRED}
                if not all(isfinite(x) for x in row.values()):
                    raise ValueError()
                if row["trial_number"] == 0:
                    continue
                if volts and row["trial_phase"] == 2:
                    row["battery_voltage"] = float(record["battery_voltage"])
                    if not 0 < row["battery_voltage"] < 20:
                        raise ValueError()
            except (ValueError, TypeError):
                if current:
                    current[-1]["invalid"] = True
                print(f"WARNING {path}:{reader.line_num}: invalid row or missing voltage")
                continue
            if (not current or row["trial_number"] != current[-1]["trial_number"]
                    or row["sample_index"] == 0):
                current = []
                trials.append(current)
            current.append(row)
    return trials


def problem(rows):
    phases = [r["trial_phase"] for r in rows]
    if 5 in phases:
        return "aborted"
    if sorted(set(phases)) != [1, 2, 3, 4] or phases != sorted(phases) or phases.count(4) != 1:
        return "incomplete or invalid phase order"
    if rows[0]["trial_time_s"] != 0 or rows[0]["trial_number"] <= 0:
        return "invalid timestamps"
    for i, row in enumerate(rows):
        if row.get("invalid") or row["sample_index"] != i:
            return "invalid or missing sample"
        if i and (row["trial_time_s"] <= rows[i-1]["trial_time_s"]
                  or row["robot_time_ms"] < rows[i-1]["robot_time_ms"]):
            return "invalid timestamps"
    for side in SIDES:
        efforts = {r[side + "_effort"] for r in rows if r["trial_phase"] == 2}
        if len(efforts) != 1 or abs(next(iter(efforts))) > .45001:
            return "invalid or changing effort"
        if any(r[side + "_effort"] != 0 for r in rows if r["trial_phase"] != 2):
            return "nonzero effort outside powered phase"
    return ""


def points(rows, side, volts, label):
    """Differentiate position at the middle of three strictly powered samples."""
    result = []
    error = problem(rows)
    for i, row in enumerate(rows):
        scale = row.get("battery_voltage") if volts else 1
        effort = row[side + "_effort"]
        point = dict(trial=label, index=row["sample_index"], time_s=row["trial_time_s"],
                     phase=row["trial_phase"], u=effort * scale if scale else None,
                     v=None, a=None, flag=error, residual=None, prediction_error=None)
        result.append(point)
        if error:
            continue
        if row["trial_phase"] != 2:
            point["flag"] = "coast" if row["trial_phase"] == 3 else "unpowered"
            continue
        if not effort or rows[i-1]["trial_phase"] != 2 or rows[i+1]["trial_phase"] != 2:
            point["flag"] = "unpowered wheel or boundary"
            continue
        first, middle, last = rows[i-1:i+2]
        h = middle["trial_time_s"] - first["trial_time_s"]
        k = last["trial_time_s"] - middle["trial_time_s"]
        if min(h, k) < .010 or max(h, k) > .15:
            point["flag"] = "invalid timing"
            continue
        x = side + "_distance_cm"
        before = (middle[x] - first[x]) / h
        after = (last[x] - middle[x]) / k
        v = (k * before + h * after) / (h + k)
        a = 2 * (after - before) / (h + k)
        point.update(v=v, a=a)
        if abs(v) < .01:
            point["flag"] = "stationary"
        elif abs(v) < LOW_SPEED:
            point["flag"] = "low speed"
        elif effort * v <= 0:
            point["flag"] = "wrong direction"
        else:
            point["flag"] = "powered"
    return result


def mark_plateau(data):
    """Accept a contiguous final 300 ms only if its speed range is small."""
    powered = [p for p in data if p["phase"] == 2]
    if len(powered) < 6:
        return None
    tail = []
    for p in reversed(powered[1:-1]):
        if p["flag"] != "powered":
            return None
        tail.append(p)
        if tail[0]["time_s"] - p["time_s"] >= WINDOW - 1e-8:
            break
    if len(tail) < 4 or tail[0]["time_s"] - tail[-1]["time_s"] < WINDOW - 1e-8:
        return None
    speeds = [p["v"] for p in tail]
    v = mean(speeds)
    if max(speeds) - min(speeds) > max(1.5, .08 * abs(v)):
        return None
    for p in tail:
        p["flag"] = "steady"
    return v, mean(p["u"] for p in tail)


def diagnostics(observed, errors):
    if not errors:
        return "no usable samples"
    avg = mean(observed)
    variance = sum((x - avg)**2 for x in observed)
    sse = sum(e**2 for e in errors)
    r2 = f"{1 - sse / variance:.4f}" if variance else "undefined"
    return (f"n={len(errors)}, RMSE={sqrt(sse / len(errors)):.5g}, "
            f"bias={mean(errors):.5g}, R²={r2}")


def fit(trials):
    steady = []
    moving = []
    notes = []
    for data in trials:
        plateau = mark_plateau(data)
        if plateau:
            steady.append(plateau)
        else:
            notes.append(f"{data[0]['trial']}: {problem_flag(data)}")
        moving.extend(p for p in data if p["flag"] in ("powered", "steady"))

    # Multiply by sign(v) so forward and reverse share the same intercept.
    x = [abs(v) for v, u in steady]
    y = [copysign(1, v) * u for v, u in steady]
    if len(set(round(speed, 1) for speed in x)) < 3 or max(x) - min(x) < 5:
        return None, steady, [], notes + ["WARNING Need three or more stable, distinct speeds spanning 5 cm/s."]
    if len(set(round(value, 3) for value in y)) < 3:
        return None, steady, [], notes + ["WARNING Collect more distinct effort magnitudes."]
    if not (any(v < 0 for v, u in steady) and any(v > 0 for v, u in steady)):
        notes.append("WARNING Missing forward or reverse steady trials.")
    x_mean, y_mean = mean(x), mean(y)
    kV = sum((a - x_mean)*(b - y_mean) for a, b in zip(x, y)) / sum((a - x_mean)**2 for a in x)
    kS = y_mean - kV * x_mean
    errors = [b - kS - kV*a for a, b in zip(x, y)]
    notes.append(f"kS={kS:.6g}, kV={kV:.6g}. Steady fit " + diagnostics(y, errors))
    if len(steady) < 6:
        notes.append("WARNING Few steady intervals. Repeat trials in both directions.")
    if sqrt(mean(e*e for e in errors)) > .1 * mean(y):
        notes.append("WARNING Large steady residuals. Inspect wheel slip and speed range.")
    if kS < 0 or kV <= 0:
        notes.append("WARNING Unexpected signs. Check encoder direction, battery and plateaus.")

    # Use only accelerating, powered windows outside the steady interval.
    dynamic = []
    for p in moving:
        residual = p["u"] - kS * copysign(1, p["v"]) - kV * p["v"]
        p["residual"] = residual
        if p["flag"] == "powered" and abs(p["a"]) >= MIN_ACCEL and p["v"] * p["a"] > 0:
            p["flag"] = "accelerating"
            dynamic.append(p)
    pairs = [(p["a"], p["residual"]) for p in dynamic]
    if len(pairs) < 6 or len({p["trial"] for p in dynamic}) < 2:
        return None, steady, pairs, notes + ["WARNING Insufficient acceleration in two or more trials for kA."]
    kA = sum(a*r for a, r in pairs) / sum(a*a for a, r in pairs)
    notes.append(f"kA={kA:.6g}. Acceleration fit " +
                 diagnostics([r for a, r in pairs], [r - kA*a for a, r in pairs]))
    if sum((r - kA*a)**2 for a, r in pairs) > .25 * sum(r*r for a, r in pairs):
        notes.append("WARNING Acceleration explains little of the residual. Check noise and timing.")
    if kA <= 0:
        notes.append("WARNING Nonpositive kA. Inspect acceleration noise and timing.")
    if not any(a < 0 for a, r in pairs) or not any(a > 0 for a, r in pairs):
        notes.append("WARNING Only one direction contributes acceleration data.")
    return (kS, kV, kA), steady, pairs, notes


def problem_flag(data):
    return next((p["flag"] for p in data if p["flag"].startswith(("aborted", "invalid", "incomplete", "nonzero"))), "no qualifying plateau")


def evaluate(model, trials):
    kS, kV, kA = model
    used = []
    for data in trials:
        for p in data:
            if p["flag"] not in ("powered", "steady", "accelerating"):
                continue
            p["residual"] = p["u"] - kS * copysign(1, p["v"]) - kV * p["v"]
            p["prediction_error"] = p["residual"] - kA * p["a"]
            used.append(p)
    return diagnostics([p["u"] for p in used], [p["prediction_error"] for p in used])


def graph(title, pairs, xlabel, ylabel, lines=()):
    """A standalone SVG plot with symmetric axes and no plotting dependency."""
    all_points = pairs + [point for line in lines for point in line]
    if not all_points:
        return f"<p>{title}: no usable data</p>"
    xmax, ymax = [max(.00001, max(abs(p[j]) for p in all_points)) for j in (0, 1)]
    def xy(x, y):
        return 265 + 185*x/xmax, 150 - 105*y/ymax
    parts = [f'<svg viewBox="0 0 520 320" width="510" role="img" aria-label="{title}">',
             f'<text x="265" y="24">{title}</text>',
             '<path stroke="#748693" d="M80 150 H450 M265 45 V255"/>']
    for t in (-1, -.5, 0, .5, 1):
        x, y = xy(t*xmax, t*ymax)
        parts.append(f'<text x="{x}" y="274">{t*xmax:.3g}</text>'
                     f'<text x="42" y="{y+4}">{t*ymax:.3g}</text>')
    parts.append(f'<text x="265" y="301">{xlabel}</text><text x="110" y="43">{ylabel}</text>')
    for line in lines:
        coords = " ".join("%.2f,%.2f" % xy(x, y) for x, y in line)
        parts.append(f'<polyline stroke="#c74b12" stroke-width="2" fill="none" points="{coords}"/>')
    for x, y in pairs:
        parts.append('<circle cx="%.2f" cy="%.2f" r="3" fill="#006975" opacity=".7"/>' % xy(x, y))
    return "".join(parts) + "</svg>"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("training", type=Path, nargs="+")
    parser.add_argument("--validate", type=Path, nargs="+", default=[])
    parser.add_argument("--volts", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("motor_report"))
    args = parser.parse_args()
    units = "V (pack × effort)" if args.volts else "normalized effort"
    report = ['<!doctype html><meta charset="utf-8"><title>Wheel models</title>',
              '<style>body{font:16px system-ui;margin:3%;color:#163149}svg{max-width:100%;'
              'text-anchor:middle;font:13px system-ui;background:#f6f9fa}pre{white-space:pre-wrap}</style>',
              f"<h1>Wheel models · {units}</h1><p>Points are observations. Orange lines are training fits. "
              "Errors are observed minus predicted input. Velocity in cm/s, acceleration in cm/s².</p>"]
    groups = {"train": [], "validation": []}
    seen = set()
    for group, paths in zip(groups, (args.training, args.validate)):
        for path in paths:
            try:
                trials = read_trials(path, args.volts)
            except (ValueError, OSError) as error:
                parser.error(str(error))
            for n, rows in enumerate(trials):
                fingerprint = tuple(tuple(r[key] for key in REQUIRED) for r in rows)
                if fingerprint in seen:
                    parser.error(f"Repeated trial in {path}. Use independent recordings.")
                seen.add(fingerprint)
                label = f"{path} #{n+1} (trial {rows[0]['trial_number']:g})"
                groups[group].append((label, rows))
    for path in args.training + args.validate:
        if path.resolve() in [(args.output / name).resolve() for name in ("left.csv", "right.csv", "index.html")]:
            parser.error("Choose an output folder separate from the input data.")
    args.output.mkdir(parents=True, exist_ok=True)
    for side in SIDES:
        train, validation = [[points(rows, side, args.volts, label) for label, rows in trials]
                             for trials in groups.values()]
        model, steady, dynamic, notes = fit(train)
        curves, line = [], []
        if model:
            kS, kV, kA = model
            for sign in (-1, 1):
                limit = sign * max(abs(v) for v, u in steady)
                curves.append([(0, sign*kS), (limit, sign*kS + kV*limit)])
            limit = max(abs(a) for a, r in dynamic)
            line = [[(-limit, -limit*kA), (limit, limit*kA)]]
            notes.append("Training: " + evaluate(model, train))
            for trial in validation:
                notes.append("Validation " + trial[0]["trial"] + ": " + evaluate(model, [trial]))
            result = evaluate(model, validation)
            notes.append(("WARNING No usable independent validation" if result == "no usable samples"
                          else "Held-out trials: " + result))
        text = side.upper() + " · " + units + "\n" + "\n".join(notes)
        print(text)
        report.append("<pre>" + escape(text) + "</pre>")
        report.append(graph("Steady intervals", steady, "velocity (cm/s)", units, curves))
        report.append(graph("Acceleration fit", dynamic, "acceleration (cm/s²)", "residual", line))
        with (args.output / (side + ".csv")).open("w", newline="", encoding="utf-8") as stream:
            writer = None
            for group, data in (("train", train), ("validation", validation)):
                errors = []
                for trial in data:
                    for p in trial:
                        if writer is None:
                            writer = csv.DictWriter(stream, ["group", *p])
                            writer.writeheader()
                        writer.writerow(dict(group=group, **p))
                        if p["prediction_error"] is not None:
                            errors.append((p["v"], p["prediction_error"]))
                if errors:
                    report.append(graph(group + " errors", errors, "velocity (cm/s)", "error"))
    output = args.output / "index.html"
    output.write_text("\n".join(report), encoding="utf-8")
    print("Open", output.resolve())


if __name__ == "__main__":
    main()
