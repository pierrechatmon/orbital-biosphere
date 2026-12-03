# Module 02: infrastructure security

The life-support monitor from module 01, watched in Splunk, then attacked on purpose.

Module 01 asks: is the air safe? Module 02 asks a harder question: **can I trust the sensor that says the air is safe?**

## The short version

- The CO2 scrubber fails at 08:00 in two runs.
- In run 1 the CO2 sensor tells the truth. The normal alerts catch it.
- In run 2 the CO2 sensor is spoofed. It replays old normal readings, so every CO2 alert stays silent while the real air goes bad.
- A cross-check against cabin pressure catches the lie 2 hours 6 minutes after the fault.

## Run 1: honest sensor

![Splunk dashboard, run 1](dashboard_run1.png)

Three alerts, in order: caution at 09:33, warning at 10:35, emergency at 13:41. CO2 peaks at 9.48 mmHg and spends 13.4 hours over the NASA limit of 3.0.

## Run 2: spoofed sensor

![Splunk dashboard, run 2](dashboard_run2.png)

| | Sensor reported | Really in the air |
|---|---|---|
| Peak CO2 | 2.10 mmHg | 9.48 mmHg |
| CO2 alerts | 0 | Should have been 3 |

With the cross-check switched off, the program raises nothing. The crew would learn about it from the headaches.

## How the fake works

The spoof is a replay. From the fault onward, the CO2 sensor repeats its own last normal hour, over and over. The numbers look alive because they are real numbers. They are just old.

This is the trick Stuxnet used in 2010. It recorded normal readings from the centrifuges, then played them back to the operators while it damaged the machines.

## How the check catches it

A sensor can lie. Physics cannot.

1. CO2 is a gas. When it builds up, it adds gas to the cabin.
2. More gas in a sealed box means more pressure.
3. So if cabin pressure climbs and the CO2 sensor stays flat, one of them is wrong.

The program learns what normal looks like in the first hour. After that it tracks one number every minute:

```
disagreement = pressure rise - the rise the CO2 sensor can explain
```

| Disagreement | Alert | Time in this run |
|---|---|---|
| 0.1 kPa or more | WARNING: sensor disagrees with cabin pressure. Measure CO2 by hand. | 10:06 |
| Pressure implies real CO2 past 4.5 mmHg | EMERGENCY: treat this as a CO2 emergency | 13:42 |

The warning comes 33 minutes later than the honest run's first alert. That is the cost of detecting a lie from a side effect instead of reading the gas directly.

## Where a sensor reading can be faked

A reading passes through four places before a person sees it. Each one is a place to lie.

| Place | What it means | The usual defense |
|---|---|---|
| The sensor | The device itself is fooled or swapped | Physical access control, tamper seals, a second sensor of a different kind |
| The wire | The signal is changed between the sensor and the computer | Signed or encrypted messages, network segmentation |
| The software | The program that reads the sensor is altered, for example by a bad update | Signed updates, change control, allow lists |
| The screen | The data is right but the display is changed | Access control on the dashboard, a second view from a separate system |

This module does not attack any of those. It simulates the result, a sensor that reports false values, and tests the last line of defense: checking one signal against another.

## Known limits

These are real, and I would rather say them than hide them.

- **Temperature is fixed.** In this model the cabin stays at 22 C. In a real cabin, a 1 degree change moves pressure by about 0.3 kPa, three times my alert limit. A real check has to correct for temperature first.
- **Pressure is not controlled.** A real habitat adds and vents gas to hold pressure steady. That would hide the clue. A real check would also need the logs of those valves.
- **One witness.** If the attacker also fakes the pressure sensor, this check fails. It needs a third independent signal. Module 04's plants and the oxygen generator's power draw are candidates.
- **It says "disagree", not "who".** The alert tells the crew two sensors disagree. Finding out which one is wrong still takes a hand measurement.
- **The first hour is trusted.** The baseline comes from the first hour. An attack that starts before then would poison it.

## Run it yourself

The spoofed run, in Python:

```
python habitat_watch.py --scenario spoof --integrity off
python habitat_watch.py --scenario spoof
```

The first line shows the attack working. The second shows the check catching it.

To rebuild the dashboard in Splunk:

1. Upload `out/telemetry_scrubber.jsonl` and `out/telemetry_spoof.jsonl`. Set the source type to `_json`, under Structured. Without that, Splunk merges many lines into one event.
2. Set the time picker to **All time**. The events are stamped with mission time, not upload time.
3. Create a Classic dashboard, open Source, and paste in [`habitat_watch_dashboard.xml`](habitat_watch_dashboard.xml).

## Three of the searches, explained

Count the alerts in a run:

```
source="telemetry_scrubber.jsonl" type=alert | stats count
```

- `source=...` picks one uploaded file.
- `type=alert` keeps only alert records.
- `|` hands the results to the next command.
- `stats count` counts what is left.

Draw CO2 with the limit lines on the same chart:

```
source="telemetry_scrubber.jsonl" type=reading sensor=co2
| timechart span=10m avg(value) as "CO2"
| eval "Caution 2.5"=2.5, "NASA limit 3.0"=3.0, "Emergency 4.5"=4.5
```

- `timechart span=10m avg(value)` averages the readings in 10-minute buckets.
- `eval` adds three constant columns. Splunk draws each one as a flat line.

How long the fake went unnoticed:

```
source="telemetry_spoof.jsonl" type=alert
| stats min(t_min) as first
| eval hours=round((first - 480) / 60, 1)
```

- `stats min(t_min)` finds the minute of the first alert.
- `480` is the fault time, 08:00, in minutes.
- The result is 2.1 hours.

## Files

| File | What it is |
|---|---|
| `habitat_watch_dashboard.xml` | The dashboard source, 16 panels |
| `dashboard_run1.png`, `dashboard_run2.png` | The dashboard, both halves |
| `habitat_watch-2026-12-02.pdf` | The dashboard exported from Splunk as a PDF |
| `../out/telemetry_spoof.jsonl` | The spoofed run in the [shared telemetry format](../TELEMETRY.md) |
| `../out/chart_spoof.png` | Real CO2 against what the sensor reported |
