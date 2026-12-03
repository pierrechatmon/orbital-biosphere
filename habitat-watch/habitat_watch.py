"""
habitat-watch: a life-support alarm monitor for a small space habitat.

It simulates the air in a sealed habitat minute by minute, breaks something
on purpose, and raises alerts the way an operations room would:
watch the readings, ignore sensor glitches, rank the problem, log it.

Run it:
    python habitat_watch.py --scenario scrubber
    python habitat_watch.py --scenario leak
    python habitat_watch.py --scenario oxygen --hours 48
    python habitat_watch.py --scenario nominal
    python habitat_watch.py --scenario spoof --integrity off    (the attack works)
    python habitat_watch.py --scenario spoof                    (the cross-check catches it)

Outputs (in the out/ folder): readings.csv, alerts.csv, telemetry.jsonl and a chart.
The telemetry file follows TELEMETRY.md, the shared format for every habitat module.
"""

import argparse
import csv
import json
import math
import random
from collections import deque
from pathlib import Path

# ---------------------------------------------------------------- physics
R = 8.314             # gas constant, J/(mol K)
CABIN_TEMP_K = 295.0  # about 22 C
PA_PER_MMHG = 133.322
WATER_VAPOR_MMHG = 47.0   # water vapor pressure in the lungs at body temperature

CO2_KG_PER_PERSON_DAY = 1.04   # NASA planning value, a day that includes exercise
O2_KG_PER_PERSON_DAY = 0.84    # planning value. NASA examples run 0.77 (rest) to 1.08 (exercise)
CO2_KG_PER_MOL = 0.04401
O2_KG_PER_MOL = 0.032

# ---------------------------------------------------------------- limits
# Carbon dioxide, 1-hour average, mmHg. Source: NASA OCHMO-TB-004.
CO2_CAUTION = 2.5     # staying under 2.5 keeps headache risk below 1%
CO2_WARNING = 3.0     # NASA-STD-3001 limit: 3 mmHg, 1-hour average
CO2_EMERGENCY = 4.5   # crews report fatigue, nausea and poor sleep above 4.5

# Inspired oxygen, 1-hour average, mmHg. Source: NASA OCHMO-TB-003 and TB-002.
O2_TARGET_LOW, O2_TARGET_HIGH = 145.0, 155.0   # normal range
O2_WARNING = 130.0    # my own tripwire, between the normal range and the limit
O2_EMERGENCY = 122.0  # absolute lower limit

# Cabin pressure, kPa. NASA allows 34.5 to 103 kPa for indefinite stays.
PRESSURE_SETPOINT = 101.3   # sea level, the same as the ISS
PRESSURE_FLOOR = 34.5
PRESSURE_CAUTION = 99.0     # my own tripwires for catching a leak early
PRESSURE_WARNING = 90.0

# Sensor integrity. CO2 building up adds gas to the cabin, so pressure rises with it.
# If pressure says gas is building up and the CO2 sensor does not, they disagree.
# This is my own check, not a NASA limit.
INTEGRITY_LIMIT_KPA = 0.1

SEVERITY_RANK = {"OK": 0, "CAUTION": 1, "WARNING": 2, "EMERGENCY": 3}
CLEAR_AFTER_MINUTES = 15   # an alert only clears after 15 calm minutes in a row


MODULE = "life-support"    # the name this module uses in the shared telemetry stream


def alert_record(minute, sensor, severity, change, message):
    return {"type": "alert", "t_min": minute, "time": clock(minute), "module": MODULE,
            "sensor": sensor.lower(), "severity": severity, "change": change, "message": message}


def mmhg(pascals):
    return pascals / PA_PER_MMHG


def clock(minute):
    """Mission time as HH:MM."""
    return f"{minute // 60:02d}:{minute % 60:02d}"


# ---------------------------------------------------------------- the habitat
class Habitat:
    """Tracks how many moles of each gas are in the cabin."""

    def __init__(self, volume_m3, crew):
        self.volume = volume_m3
        self.crew = crew
        self.pa_per_mol = R * CABIN_TEMP_K / volume_m3   # pressure added by one mole

        # Start at sea-level air: 21% oxygen, CO2 held at 2.0 mmHg, the rest nitrogen.
        total_mol = PRESSURE_SETPOINT * 1000 / self.pa_per_mol
        self.co2 = 2.0 * PA_PER_MMHG / self.pa_per_mol
        self.o2 = 0.21 * total_mol
        self.n2 = total_mol - self.o2 - self.co2

        # What the crew does to the air every minute.
        self.co2_made = crew * CO2_KG_PER_PERSON_DAY / CO2_KG_PER_MOL / 1440
        self.o2_used = crew * O2_KG_PER_PERSON_DAY / O2_KG_PER_MOL / 1440

        # The scrubber removes a fixed share of the CO2 each minute.
        # It is sized to hold the cabin steady at 2.0 mmHg.
        self.scrub_rate = self.co2_made / self.co2

        self.scrubber_on = True
        self.o2_generator_on = True
        self.leak_per_min = 0.0

    def step(self):
        """Advance the air by one minute."""
        self.co2 += self.co2_made
        if self.scrubber_on:
            self.co2 -= self.scrub_rate * self.co2

        self.o2 -= self.o2_used
        if self.o2_generator_on:
            self.o2 += self.o2_used

        if self.leak_per_min:
            keep = 1 - self.leak_per_min
            self.co2 *= keep
            self.o2 *= keep
            self.n2 *= keep

    def readings(self):
        """True values: CO2 in mmHg, inspired O2 in mmHg, pressure in kPa."""
        total_pa = (self.co2 + self.o2 + self.n2) * self.pa_per_mol
        o2_fraction = self.o2 / (self.co2 + self.o2 + self.n2)
        inspired_o2 = (mmhg(total_pa) - WATER_VAPOR_MMHG) * o2_fraction
        return mmhg(self.co2 * self.pa_per_mol), inspired_o2, total_pa / 1000


# ---------------------------------------------------------------- alert rules
def judge_co2(avg):
    if avg >= CO2_EMERGENCY:
        return "EMERGENCY", "Crew will feel it: fatigue and nausea. Move crew, start backup CO2 removal."
    if avg >= CO2_WARNING:
        return "WARNING", "Over the NASA limit of 3 mmHg. Crews report headaches here. Fix the scrubber now."
    if avg >= CO2_CAUTION:
        return "CAUTION", "CO2 is climbing toward the limit. Check the scrubber."
    return "OK", "CO2 back in the normal range."


def judge_o2(avg):
    if avg < O2_EMERGENCY:
        return "EMERGENCY", "Below the lowest oxygen level NASA allows. Crew on masks."
    if avg < O2_WARNING:
        return "WARNING", "Oxygen is well below normal. Restore the oxygen supply."
    if avg < O2_TARGET_LOW or avg > O2_TARGET_HIGH:
        return "CAUTION", "Oxygen is outside the normal range. Check the oxygen generator."
    return "OK", "Oxygen back in the normal range."


def judge_pressure(kpa):
    if kpa <= PRESSURE_FLOOR:
        return "EMERGENCY", "Below the lowest pressure NASA allows. Evacuate to a safe module."
    if kpa < PRESSURE_WARNING:
        return "WARNING", "Cabin has lost over 10% of its air. Find and seal the leak."
    if kpa < PRESSURE_CAUTION:
        return "CAUTION", "Pressure is dropping. Possible leak. Start a leak check."
    return "OK", "Pressure back in the normal range."


def judge_integrity(mismatch_kpa, implied_co2):
    """Cross-check: does the CO2 sensor agree with what cabin pressure implies?"""
    if mismatch_kpa < INTEGRITY_LIMIT_KPA:
        return "OK", "CO2 sensor agrees with cabin pressure again."
    if implied_co2 >= CO2_EMERGENCY:
        return "EMERGENCY", ("CO2 sensor cannot be trusted. Pressure implies real CO2 is past "
                             "4.5 mmHg. Treat this as a CO2 emergency.")
    return "WARNING", ("CO2 sensor disagrees with cabin pressure. Gas is building up that the "
                       "sensor does not show. Measure CO2 by hand.")


# ---------------------------------------------------------------- the run
def run(scenario, hours, crew, volume, fault_hour, seed, integrity=True):
    rng = random.Random(seed)
    hab = Habitat(volume, crew)
    fault_minute = int(fault_hour * 60)
    glitch_minute = 5 * 60 + 12        # one bad CO2 reading, to test the filter

    co2_hour = deque(maxlen=60)        # last 60 one-minute readings
    o2_hour = deque(maxlen=60)
    pressure_hour = deque(maxlen=60)
    real_co2_hour = deque(maxlen=60)   # what an honest sensor would have read
    co2_history = []                   # every honest CO2 reading, for the replay attack
    co2_baseline = pressure_baseline = None
    spoofed = False
    state = {"CO2": "OK", "O2": "OK", "PRESSURE": "OK", "INTEGRITY": "OK"}
    calm_minutes = {"CO2": 0, "O2": 0, "PRESSURE": 0, "INTEGRITY": 0}
    rows, alerts, telemetry = [], [], []

    for minute in range(hours * 60 + 1):
        # Break something on purpose.
        if minute == fault_minute:
            if scenario == "scrubber":
                hab.scrubber_on = False
            elif scenario == "spoof":
                hab.scrubber_on = False          # the same real failure...
                spoofed = True                   # ...but the CO2 sensor now lies about it
            elif scenario == "oxygen":
                hab.o2_generator_on = False
            elif scenario == "leak":
                hab.leak_per_min = 0.01 / 60     # loses about 1% of its air per hour

        # Read the sensors. Real sensors are a little noisy.
        co2, o2, pressure = hab.readings()
        co2_raw = co2 + rng.gauss(0, 0.03)
        o2_raw = o2 + rng.gauss(0, 0.4)
        pressure_raw = pressure + rng.gauss(0, 0.02)
        if minute == glitch_minute:
            co2_raw += 6.0                       # a single junk spike

        co2_history.append(co2_raw)
        real_co2_hour.append(co2_raw)
        if spoofed:
            # Replay attack: the monitor is fed the hour of normal readings from just
            # before the fault, on a loop. The fake data has natural-looking noise.
            start = max(0, fault_minute - 60)
            co2_raw = co2_history[start + (minute - fault_minute) % max(1, fault_minute - start)]

        co2_hour.append(co2_raw)
        o2_hour.append(o2_raw)
        pressure_hour.append(pressure_raw)
        co2_avg = sum(co2_hour) / len(co2_hour)
        o2_avg = sum(o2_hour) / len(o2_hour)
        pressure_avg = sum(pressure_hour) / len(pressure_hour)
        real_co2_avg = sum(real_co2_hour) / len(real_co2_hour)

        # Sensor integrity. Learn what normal looks like in the first hour. After that,
        # compare how much pressure has risen with how much the CO2 sensor says it rose.
        if minute == 59:
            co2_baseline, pressure_baseline = co2_avg, pressure_avg
        mismatch, implied_co2 = 0.0, co2_avg
        if co2_baseline is not None:
            pressure_rise = pressure_avg - pressure_baseline              # kPa
            co2_rise = (co2_avg - co2_baseline) * PA_PER_MMHG / 1000      # mmHg to kPa
            mismatch = pressure_rise - co2_rise
            implied_co2 = co2_baseline + pressure_rise * 1000 / PA_PER_MMHG
        rows.append((minute, co2_raw, co2_avg, o2_raw, o2_avg, pressure_raw, mismatch, real_co2_avg))

        # Judge each sensor. Only log when the severity changes,
        # so the log shows events and not thousands of repeats.
        # Getting worse is logged right away. Getting better has to hold for
        # 15 minutes first, so a reading that hovers on a limit does not
        # flip the alarm on and off.
        checks = (
            ("CO2", co2_avg, "mmHg", judge_co2(co2_avg)),
            ("O2", o2_avg, "mmHg", judge_o2(o2_avg)),
            ("PRESSURE", pressure_raw, "kPa", judge_pressure(pressure_raw)),
        )
        if integrity:
            checks += (("INTEGRITY", mismatch, "kPa", judge_integrity(mismatch, implied_co2)),)
        for sensor, value, unit, (severity, message) in checks:
            if SEVERITY_RANK[severity] > SEVERITY_RANK[state[sensor]]:
                alerts.append((minute, sensor, severity, round(value, 2), unit, "RAISED", message))
                telemetry.append(alert_record(minute, sensor, severity, "raised", message))
                state[sensor] = severity
                calm_minutes[sensor] = 0
            elif SEVERITY_RANK[severity] < SEVERITY_RANK[state[sensor]]:
                calm_minutes[sensor] += 1
                if calm_minutes[sensor] >= CLEAR_AFTER_MINUTES:
                    alerts.append((minute, sensor, severity, round(value, 2), unit, "CLEARED", message))
                    telemetry.append(alert_record(minute, sensor, severity, "cleared", message))
                    state[sensor] = severity
                    calm_minutes[sensor] = 0
            else:
                calm_minutes[sensor] = 0

        # Every reading also goes into the shared telemetry stream (see TELEMETRY.md).
        for sensor, value, unit, _ in checks:
            telemetry.append({"type": "reading", "t_min": minute, "time": clock(minute),
                              "module": MODULE, "sensor": sensor.lower(),
                              "value": round(value, 3), "unit": unit, "severity": state[sensor]})

        hab.step()

    return rows, alerts, fault_minute, glitch_minute, telemetry


# ---------------------------------------------------------------- outputs
def save_csv(path, header, rows):
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def print_report(scenario, rows, alerts, fault_minute, glitch_minute):
    print(f"\nHABITAT WATCH  /  scenario: {scenario}")
    print("-" * 78)
    timeline = []
    fault_names = {"spoof": "scrubber fails, and the CO2 sensor is spoofed to hide it"}
    if scenario != "nominal":
        timeline.append((fault_minute, f"FAULT INJECTED ({fault_names.get(scenario, scenario)})"))
    timeline.append((glitch_minute, f"CO2 sensor glitch read {rows[glitch_minute][1]:.1f} mmHg. "
                                    "No alert: the 1-hour average barely moved."))
    for minute, sensor, severity, value, unit, change, message in alerts:
        timeline.append((minute, f"{severity:<9} {sensor:<9} {value:>7} {unit:<4} {message}"))
    for minute, text in sorted(timeline, key=lambda item: item[0]):
        print(f"{clock(minute)}  {text}")
    if not alerts:
        print("No alerts. All readings stayed in range.")

    print("-" * 78)
    first = next((a for a in alerts if a[5] == "RAISED"), None)
    if first and scenario != "nominal":
        lead = first[0] - fault_minute
        print(f"First alert came {lead // 60} h {lead % 60} min after the fault.")
    worst = max((a[2] for a in alerts), key=SEVERITY_RANK.get, default="OK")
    print(f"Worst severity reached: {worst}")
    if scenario == "spoof":
        print(f"Peak CO2 the sensor reported: {max(r[2] for r in rows):.2f} mmHg")
        print(f"Peak CO2 that was really in the air: {max(r[7] for r in rows):.2f} mmHg")
    else:
        print(f"Peak CO2 (1-hour average): {max(r[2] for r in rows):.2f} mmHg")
    print(f"Lowest oxygen (1-hour average): {min(r[4] for r in rows):.1f} mmHg")
    print(f"Lowest pressure: {min(r[5] for r in rows):.1f} kPa\n")


def draw_chart(path, scenario, rows, alerts, fault_minute, title=None):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib is not installed, so no chart was drawn. (python -m pip install matplotlib)")
        return False

    hours = [r[0] / 60 for r in rows]
    bg, panel, ink, grid = "#0d1117", "#131a24", "#e8edf4", "#263041"
    amber, orange, red, line = "#f5c451", "#ff9d4d", "#ff6b6b", "#7ad7ff"

    spoof = scenario == "spoof"
    count = 4 if spoof else 3
    fig, axes = plt.subplots(count, 1, figsize=(11, 3 * count), sharex=True, facecolor=bg)
    fig.suptitle(title or f"Habitat Watch: {scenario} scenario", color=ink, fontsize=20,
                 fontweight="bold", x=0.07, ha="left", y=0.975 if spoof else 0.97)

    panels = (
        ("Carbon dioxide, 1-hour average (mmHg)", [r[2] for r in rows],
         ((CO2_CAUTION, amber, "caution 2.5"), (CO2_WARNING, orange, "NASA limit 3.0"),
          (CO2_EMERGENCY, red, "emergency 4.5")), "CO2", (1.5, 5.0)),
        ("Inspired oxygen, 1-hour average (mmHg)", [r[4] for r in rows],
         ((O2_TARGET_LOW, amber, "caution 145"), (O2_WARNING, orange, "warning 130"),
          (O2_EMERGENCY, red, "emergency 122")), "O2", (140.0, 156.0)),
        ("Cabin pressure (kPa)", [r[5] for r in rows],
         ((PRESSURE_CAUTION, amber, "caution 99"), (PRESSURE_WARNING, orange, "warning 90")),
         "PRESSURE", (97.5, 103.0)),
    )
    if spoof:
        panels += (("Sensor disagreement: pressure rise the CO2 sensor does not explain (kPa)",
                    [r[6] for r in rows], ((INTEGRITY_LIMIT_KPA, orange, "integrity limit 0.1"),),
                    "INTEGRITY", (-0.1, 0.3)),)
    for ax, (title, values, limits, sensor, always_show) in zip(axes, panels):
        ax.set_facecolor(panel)
        ax.plot(hours, values, color=line, linewidth=2.4)
        # Always show the normal range and the first limit, so a flat line reads as "fine".
        low, high = min(min(values), always_show[0]), max(max(values), always_show[1])
        if spoof and sensor == "CO2":
            # Draw what was really in the air next to what the sensor claimed.
            real = [r[7] for r in rows]
            ax.plot(hours, real, color=red, linewidth=2.2, linestyle=(0, (5, 3)))
            ax.text(hours[-1], real[-1], "real CO2 ", color=red, fontsize=11, fontweight="bold",
                    ha="right", va="bottom")
            ax.text(hours[-1], values[-1], "what the sensor reported ", color=line, fontsize=11,
                    fontweight="bold", ha="right", va="bottom")
            high = max(high, max(real))
        pad = (high - low) * 0.08
        ax.set_ylim(low - pad, high + pad)
        for index, (level, color, label) in enumerate(limits):
            if low - pad <= level <= high + pad:
                ax.axhline(level, color=color, linewidth=1.3, linestyle=(0, (6, 4)))
                # Labels sit at the left edge, stepped so they never overlap.
                ax.text(0.012 + 0.17 * index, level, label, color=color, fontsize=10,
                        va="bottom", ha="left", fontweight="bold",
                        transform=ax.get_yaxis_transform())
        for minute, s, severity, value, unit, change, message in alerts:
            if s == sensor and change == "RAISED":
                color = {"CAUTION": amber, "WARNING": orange, "EMERGENCY": red}[severity]
                ax.scatter([minute / 60], [values[minute]], color=color, s=70, zorder=5,
                           edgecolor=bg, linewidth=1.5)
        if scenario != "nominal":
            ax.axvline(fault_minute / 60, color=ink, linewidth=1, alpha=0.55)
        ax.set_title(title, color=ink, fontsize=12.5, loc="left", fontweight="bold", pad=8)
        ax.tick_params(colors=ink, labelsize=10.5)
        ax.grid(color=grid, linewidth=0.8)
        for spine in ax.spines.values():
            spine.set_visible(False)

    if scenario != "nominal":
        axes[-1].text(fault_minute / 60, axes[-1].get_ylim()[0], " fault injected", color=ink,
                      fontsize=10.5, va="bottom", ha="left")
    axes[-1].set_xlabel("Mission time (hours)", color=ink, fontsize=11.5)
    fig.text(0.07, 0.012, "Dots mark the moment each alert was raised. Limits: NASA OCHMO technical briefs.",
             color=ink, fontsize=10, alpha=0.85)
    fig.tight_layout(rect=(0.03, 0.03, 0.98, 0.96 if spoof else 0.95))
    fig.savefig(path, dpi=160, facecolor=bg)
    plt.close(fig)
    return True


def main():
    parser = argparse.ArgumentParser(description="Life-support alarm monitor for a small space habitat.")
    parser.add_argument("--scenario", choices=["nominal", "scrubber", "oxygen", "leak", "spoof"], default="scrubber")
    parser.add_argument("--hours", type=int, default=24, help="how long to simulate")
    parser.add_argument("--crew", type=int, default=4)
    parser.add_argument("--volume", type=float, default=150.0, help="cabin air volume in cubic meters")
    parser.add_argument("--fault-hour", type=float, default=8.0, help="when the fault happens")
    parser.add_argument("--seed", type=int, default=7, help="change this to get different sensor noise")
    parser.add_argument("--integrity", choices=["on", "off"], default="on",
                        help="turn the sensor cross-check off to see an attack go unnoticed")
    args = parser.parse_args()

    protected = args.integrity == "on"
    rows, alerts, fault_minute, glitch_minute, telemetry = run(
        args.scenario, args.hours, args.crew, args.volume, args.fault_hour, args.seed, protected)

    # Runs with the cross-check off are saved under their own name, so both versions can be compared.
    name = args.scenario if protected else f"{args.scenario}_unprotected"
    title = None
    if args.scenario == "spoof":
        title = "Habitat Watch: spoofed sensor, " + ("cross-check on" if protected else "cross-check off")

    out = Path("out")
    out.mkdir(exist_ok=True)
    save_csv(out / f"readings_{name}.csv",
             ["minute", "co2_raw_mmHg", "co2_1h_avg_mmHg", "o2_raw_mmHg", "o2_1h_avg_mmHg", "pressure_kPa",
              "sensor_mismatch_kPa", "real_co2_1h_avg_mmHg"],
             [(r[0], *(round(x, 3) for x in r[1:])) for r in rows])
    save_csv(out / f"alerts_{name}.csv",
             ["mission_time", "sensor", "severity", "value", "unit", "change", "message"],
             [(clock(a[0]), *a[1:]) for a in alerts])
    with open(out / f"telemetry_{name}.jsonl", "w") as f:
        for record in telemetry:
            f.write(json.dumps(record) + "\n")
    print_report(args.scenario, rows, alerts, fault_minute, glitch_minute)
    chart_drawn = draw_chart(out / f"chart_{name}.png", args.scenario, rows, alerts, fault_minute, title)
    saved = "readings, alerts, telemetry and chart" if chart_drawn else "readings, alerts and telemetry"
    print(f"Saved {saved} to the {out}/ folder.")


if __name__ == "__main__":
    main()
