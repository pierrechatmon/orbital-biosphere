# Orbital Biosphere

A space habitat built in software, from the inside out. It starts with the air a crew breathes and adds one working system at a time.

![Splunk dashboard, spoofed sensor run](habitat-watch/splunk/dashboard_run2.png)

*A spoofed CO2 sensor hides a dead scrubber. A cross-check against cabin pressure catches the lie. [See module 02.](habitat-watch/splunk/)*

## Why

Three of my interests meet here: space, biology and security. A habitat is a sealed box where the limits are set by the human body, and where every reading has to be watched, trusted and logged. That is the same loop a security operations center runs.

## Modules

| Module | What it does | Status |
|---|---|---|
| 01. [habitat-watch](habitat-watch/) | Simulates cabin air, breaks a part on purpose and raises alerts against NASA limits | Built and verified |
| 02. [Infrastructure security](habitat-watch/splunk/) | A Splunk dashboard, a spoofed CO2 sensor injected on purpose, and the cross-check that catches it | Built and verified |
| 03. Mission control | Live and historical readings on one screen, in NASA's Open MCT | Planned |
| 04. Biological infrastructure | Plants that use CO2 and make oxygen, tied into the air model | Planned |
| 05. Space architecture | Crew quarters, lab and galley interiors | Planned |
| 06. Autonomous infrastructure | Robotic maintenance and equipment handling | Planned |

Every module writes its data in one [shared telemetry format](habitat-watch/TELEMETRY.md), so each new system plugs into the ones before it.

## Two results so far

**1. A dead CO2 scrubber puts the air over NASA's limit in about two and a half hours.** That is with four crew in a 150 cubic meter cabin.

![CO2 scrubber failure](habitat-watch/out/chart_scrubber.png)

**2. A spoofed CO2 sensor hides that failure completely.** Checking the sensor against cabin pressure catches the lie in about two hours.

![Real CO2 against what the sensor reported](habitat-watch/out/chart_spoof.png)

## Try it

```
cd habitat-watch
python -m pip install matplotlib
python habitat_watch.py --scenario scrubber
python habitat_watch.py --scenario spoof --integrity off
python habitat_watch.py --scenario spoof
python test_habitat_watch.py
```

## The story so far

[DEVLOG.md](DEVLOG.md) is the development log: the idea, the bugs, the research on existing simulators, the decisions and the experiments.

## How it was built

I built this with help from an AI assistant. I chose the project, ran every scenario, fixed bugs by hand, and can walk through each part of the code.
