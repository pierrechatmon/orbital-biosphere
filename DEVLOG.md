# Development log

How Orbital Biosphere went from an idea to a working module. Newest entries at the bottom.

Version numbers count public releases. The builds before the first release are described here so the whole story is on record.

## November 29, 2026: the idea

I wanted one project that joins space and biology and still shows the security and IT skills I am applying for jobs with. I picked a space habitat, in the style of the ISS.

The first question was what to build first. A whole station is months of work. The air is the first thing a crew needs, so I started there.

## November 29: the first build

Built `habitat_watch.py` with help from an AI assistant.

- A sealed cabin with a crew, a CO2 scrubber and an oxygen generator
- Three faults to inject: scrubber failure, oxygen generator failure, slow leak
- Alerts at three levels: CAUTION, WARNING, EMERGENCY
- A chart and an alert log

The alert limits come from NASA's health and medical technical briefs. The first result: with four crew in a 150 cubic meter cabin, a dead scrubber puts the air over NASA's CO2 limit in about two and a half hours.

## November 29: three bugs found and fixed the same night

1. **Alerts flapping.** When a reading sat right on a limit, sensor noise flipped the alert on and off every few minutes. Fix: an alert is raised at once, but it only clears after 15 calm minutes.
2. **A wrong source.** One oxygen limit was credited to NASA, but the NASA number was about total cabin pressure, not oxygen. Fix: that limit is now labeled as my own tripwire.
3. **A chart nobody could read.** Limit labels overlapped and one panel was zoomed in on noise. Fix: labels are stepped, and each panel always shows its normal range.

## November 30: checking what already exists

Before going further, I looked at who has done this before.

| Project | Who | What it is |
|---|---|---|
| BioSim | TRACLabs with NASA Johnson | Full life support simulation with malfunctions |
| V-HAB | Technical University of Munich | Life support simulation checked against ISS data |
| HabSim | Purdue, NASA funded | Moon habitat with six disaster types and repairs |
| SIMOC | Began as an ASU capstone in 2017 | Mars habitat with crew and plants, used in schools |

What I learned:

- The field has a name: ECLSS, Environmental Control and Life Support Systems.
- As a simulator, mine is the smallest of these. That part is not original.
- None of the four deal with an attacker faking sensor data. That is the open lane, and it matches my security focus.

So the framing changed. This is not a habitat simulator. It is a security and operations monitor for habitat life support.

## November 30: the name and the plan

The whole habitat is called **Orbital Biosphere**. `habitat-watch` is module 01.

There was a real debate about what comes next.

- **Option A, shell first.** Copy the order the ISS was built in: a core module, then a hub with standard ports, then design the rooms inside a real-size shell.
- **Option B, inside out.** Make the habitat function first: air, then security, then mission control. Design the rooms later.

I went with B. I have already shown CAD work elsewhere. Splunk, telemetry and mission control software are the new skills, and they are the ones employers ask for.

One idea from option A survived: a standard that every module plugs into. That became the shared telemetry format.

Sensor spoofing moved up from module 6 to module 2, next to Splunk, because the research showed it is the original part.

## November 30: the second build, verified and connected

- Added six checks in `test_habitat_watch.py`. All pass.
- The main check is hand math. Four crew add about 0.48 mmHg of CO2 an hour. The program's rise rate matches that to within 5%.
- Added a shared telemetry format (`TELEMETRY.md`). Every reading and alert is written as one line of JSON that Splunk can read.

## November 30: first run on my own machine

Ran into this:

```
can't open file '...\habitat-watch\habitat_watch.py': No such file or directory
```

Cause: Windows extracted the zip as a `habitat-watch` folder inside another `habitat-watch` folder. The terminal was sitting in the outer one, where the file does not exist.

Fix:

```
cd habitat-watch
python habitat_watch.py
```

Lesson: when a program says a file is missing, check which folder the terminal is in before anything else.

## November 30: first experiments

A second setup problem: PowerShell did not know the word `pip`. Fix: ask Python to run it.

```
python -m pip install matplotlib
```

Then I walked through the code tour and opened every output file. Each scenario writes the same four files: alerts, a chart, readings and telemetry.

First experiment: six crew instead of four. I predicted the alerts would come sooner.

| Alert | 4 crew | 6 crew |
|---|---|---|
| Caution | 09:33 | 09:13 |
| Warning (NASA limit) | 10:35 | 09:53 |
| Emergency | 13:41 | 11:58 |

The prediction held. One thing I did not expect: six people make CO2 one and a half times as fast, but the first alert only came 20 minutes sooner. The alarm uses a 1-hour average, and that adds about half an hour of delay no matter what. Fewer false alarms costs detection speed.

Known bug: the last line of the report says a chart was saved even when matplotlib is missing and no chart was drawn. Fixed on December 1.

## December 1: first bug fix

The report said a chart was saved even when no chart was drawn. Cause: `draw_chart` never told the rest of the program whether it worked. Fix: it now returns True or False, and the last line only mentions the chart when it exists. Tested both ways, and all six checks pass.

## December 1: version 0.1, first public release

Published the repository. Version 0.1 contains module 01, habitat-watch: the air model, four scenarios, the alert logic, six checks and the shared telemetry format.

## Backlog, not scheduled

- A playable version: manage oxygen, water, power and food, and grow the habitat
- AI models competing to run the habitat
- Magazine-style case studies of each module

## Next

- Record episode 01
- Version 0.2 will be module 02: Splunk dashboards and the spoofed sensor check
