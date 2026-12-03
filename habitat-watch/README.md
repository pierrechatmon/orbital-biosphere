# habitat-watch

A life-support alarm monitor for a small space habitat, written in Python.

Module 01 of **Orbital Biosphere**, a habitat built from the inside out: start with oxygen, then add security, mission control, biology, architecture and robotics.

It simulates the air in a sealed habitat minute by minute, breaks something on purpose, and raises alerts the way an operations room would.

![CO2 scrubber failure](out/chart_scrubber.png)

## Why I built it

Three of my interests meet in one place here.

- **Space.** A habitat is a sealed box. The crew changes the air just by breathing.
- **Biology.** The limits are set by the human body. A little too much carbon dioxide brings on headaches. Too little oxygen affects thinking and judgment.
- **Security and IT operations.** Watching readings, ignoring false alarms, ranking a problem and logging it is the same loop a SOC analyst or an operations tech runs every shift.

## What it does

1. Models a habitat with a crew, a cabin volume, a CO2 scrubber and an oxygen generator.
2. Injects one fault: a scrubber failure, an oxygen generator failure, a slow leak, or a scrubber failure hidden by a spoofed sensor.
3. Reads three noisy sensors every minute: carbon dioxide, inspired oxygen and cabin pressure.
4. Judges each reading against limits and raises a CAUTION, WARNING or EMERGENCY.
5. Checks the CO2 sensor against cabin pressure, so a sensor that lies gets caught.
6. Writes an alert log, a readings file, a chart and a telemetry stream in the [shared format](TELEMETRY.md) every later module will use.

## Run it

```
python -m pip install matplotlib
python habitat_watch.py --scenario scrubber
python habitat_watch.py --scenario leak
python habitat_watch.py --scenario oxygen --hours 48
python habitat_watch.py --scenario nominal
python habitat_watch.py --scenario spoof --integrity off
python habitat_watch.py --scenario spoof
```

Options: `--crew 4`, `--volume 150` (cubic meters), `--fault-hour 8`, `--seed 7`, `--integrity on` or `off`.

## Sample output

```
HABITAT WATCH  /  scenario: scrubber
05:12  CO2 sensor glitch read 8.1 mmHg. No alert: the 1-hour average barely moved.
08:00  FAULT INJECTED (scrubber)
09:33  CAUTION   CO2          2.5 mmHg CO2 is climbing toward the limit. Check the scrubber.
10:35  WARNING   CO2          3.0 mmHg Over the NASA limit of 3 mmHg. Crews report headaches here. Fix the scrubber now.
13:41  EMERGENCY CO2          4.5 mmHg Crew will feel it: fatigue and nausea. Move crew, start backup CO2 removal.

First alert came 1 h 33 min after the fault.
```

With a crew of four in a 150 cubic meter cabin, a dead scrubber puts the air over NASA's limit in about two and a half hours.

## The spoofed sensor

The `spoof` scenario is the same scrubber failure, but the CO2 sensor replays old normal readings to hide it.

![Spoofed sensor run](out/chart_spoof.png)

- With `--integrity off`, no alert is raised. The sensor reports a peak of 2.10 mmHg while the real air reaches 9.48.
- With the check on, the program notices that cabin pressure is rising and the CO2 sensor cannot explain it. It raises a warning at 10:06 and an emergency at 13:42.

The full write-up, the Splunk dashboard and the known limits are in [module 02](splunk/).

## How I checked it

```
python test_habitat_watch.py
```

Nine checks, all passing. Three cover the spoofed sensor: the attack works with the check off, the check catches it, and the check stays quiet in every honest run. The main check is a hand calculation:

- Four crew make about 3.9 moles of CO2 an hour.
- In a 150 cubic meter cabin at 22 C, that adds about 0.48 mmHg an hour.
- With the scrubber dead from 2.0 mmHg, the air reaches 3.0 mmHg about 2 hours later.
- The program raises the warning at 2 hours 35 minutes. The extra half hour is the 1-hour average catching up.

The simulation's rise rate matches the hand math to within 5%.

## Three ideas borrowed from a SOC

- **Filter the noise.** One junk sensor spike of 8 mmHg does not raise an alert, because alerts use a 1-hour average. NASA writes its CO2 limit as a 1-hour average for the same reason.
- **Log events, not repeats.** The log gets one line when a severity changes, not one line per minute.
- **No flapping.** An alert is raised right away, but it only clears after 15 calm minutes. A reading that hovers on a limit cannot flip the alarm on and off.

## Where the limits come from

| Reading | Level | Value | Source |
|---|---|---|---|
| CO2, 1-hour average | Caution | 2.5 mmHg | Staying under 2.5 keeps headache risk below 1% (NASA OCHMO-TB-004) |
| CO2, 1-hour average | Warning | 3.0 mmHg | NASA-STD-3001 limit (OCHMO-TB-004) |
| CO2, 1-hour average | Emergency | 4.5 mmHg | Crews report fatigue and nausea above 4.5 (OCHMO-TB-004) |
| Inspired oxygen | Normal range | 145 to 155 mmHg | NASA OCHMO-TB-002 |
| Inspired oxygen | Warning | 130 mmHg | My own tripwire, between the normal range and the limit |
| Inspired oxygen | Emergency | 122 mmHg | Absolute lower limit (OCHMO-TB-003) |
| Cabin pressure | Allowed range | 34.5 to 103 kPa | NASA OCHMO-TB-003 |
| Cabin pressure | Caution, warning | 99 and 90 kPa | My own tripwires for catching a leak early |

Sources:
- [NASA OCHMO-TB-004, Carbon Dioxide](https://www.nasa.gov/wp-content/uploads/2023/12/ochmo-tb-004-carbon-dioxide.pdf)
- [NASA OCHMO-TB-003, Habitable Atmosphere](https://www.nasa.gov/wp-content/uploads/2023/12/ochmo-tb-003-habitable-atmosphere.pdf)
- [NASA OCHMO-TB-002, Environmental Control and Life Support](https://www.nasa.gov/wp-content/uploads/2023/12/ochmo-tb-002-eclss.pdf)

## What is simplified

This is a teaching model, not flight software.

- The cabin is one well-mixed box at a fixed temperature.
- Each crew member makes 1.04 kg of CO2 and uses 0.84 kg of oxygen per day, at a steady rate. Real rates change with sleep and exercise.
- A failed part fails completely. There is no backup system and no repair.
- Humidity, temperature and trace gases are left out.
- Cabin pressure is not actively controlled. That is why the sensor cross-check works so cleanly here. [Module 02](splunk/) lists what a real one would need.

## Roadmap

**Phase I: give the habitat life**

| Module | What it adds | Tools |
|---|---|---|
| 01. Habitat-Watch (this one) | Air model, faults, alerts, telemetry | Python |
| 02. [Infrastructure security](splunk/) (built) | A dashboard, a spoofed sensor injected on purpose, and the check that catches it | Splunk, Python |
| 03. Mission control | Live and historical readings on one screen | NASA Open MCT |

**Phase II: make it habitable**

| Module | What it adds | Tools |
|---|---|---|
| 04. Biological infrastructure | Plants that use CO2 and make oxygen, tied into the air model | Python |
| 05. Space architecture | Crew quarters, lab and galley interiors | CAD, Blender |
| 06. Autonomous infrastructure | Robotic maintenance and equipment handling | ROS 2, Gazebo |

Later phases are ambitions, not commitments.

## How it was built

I built this with help from an AI assistant. I chose the project, ran every scenario, fixed bugs by hand, and can walk through each part of the code.
