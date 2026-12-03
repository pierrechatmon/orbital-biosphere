# Development log

How Orbital Biosphere went from an idea to a working module. Newest entries at the bottom.

Version numbers count public releases. The builds before the first release are described here so the whole story is on record.

## November 29, 2026: the idea

I wanted one project that joins space, biology and security. I picked a space habitat, in the style of the ISS.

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

I went with B. A habitat that works comes before a habitat that looks good, so the monitoring, the security and the mission control software come first.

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

## December 1: version 1, first public release

Published the repository at github.com/pierrechatmon/orbital-biosphere. Version 1 contains module 01, habitat-watch: the air model, four scenarios, the alert logic, six checks and the shared telemetry format.

## December 1: the data goes into Splunk

Started a Splunk Cloud trial and uploaded the scrubber run. Splunk is the tool many security teams use to search logs, so this is the same work a SOC analyst does, on my own data.

Two problems, both worth remembering.

1. **257 lines became one event.** With the default settings Splunk glued many lines together. Fix: set the source type to `_json`, under Structured. After that the file came in as 4,326 events, one per line.
2. **The search came back empty the next time I opened it.** Nothing was lost. The time picker had reset to the last 24 hours, and my events are stamped with mission time. Fix: set it to All time. Lesson: before deciding data is gone, check the time range.

Before the first search I predicted 3 alerts. The search `type=alert | stats count` returned 3.

Then I built a dashboard: three number tiles, a CO2 chart with the limit lines drawn on it, oxygen, pressure and the alert log. One small bug there too. The tiles showed 9 and 13 instead of 9.48 and 13.4, because the tile rounds by default. Fix: set the number of decimal places in the dashboard source.

## December 2: the spoofed sensor

Module 01 trusts its sensors. This entry is about what happens when one lies.

First I listed how a reading could be faked: at the sensor, on the wire, in the software through a bad update, or by an insider. Then I picked the simplest fake to build, a replay. After the scrubber fails, the CO2 sensor repeats its own last normal hour.

Two predictions before running it.

| Run | My prediction | Result |
|---|---|---|
| Spoof, cross-check off | No alerts at all | No alerts. Sensor showed a peak of 2.10 mmHg. The real air reached 9.48. |
| Spoof, cross-check on | Caught, but later than 09:33 | Warning at 10:06, emergency at 13:42 |

Both held.

The check works because CO2 is a gas. When it builds up, cabin pressure rises. If pressure climbs and the CO2 sensor stays flat, the two disagree, and the program raises an alert on the disagreement. It caught the fake 2 hours 6 minutes after the fault, 33 minutes slower than an honest sensor would have.

Added three checks to the test file, nine in total. One of them proves the cross-check raises no false alarm in any honest run.

Loaded the spoofed run into Splunk and added a second half to the dashboard: what the sensor reported, the pressure clue, the disagreement line and the two integrity alerts.

What I am not claiming: this check is not ready for a real habitat. Temperature swings and pressure control would both blur the clue, and an attacker who also fakes the pressure sensor beats it. The limits are written up in the module 02 page.

## December 2: version 2

Version 2 adds module 02, infrastructure security: the Splunk dashboard, the `spoof` scenario and the sensor cross-check. The write-up is in `habitat-watch/splunk/`.

## Backlog, not scheduled

- A third independent signal for the cross-check
- Temperature in the air model

## Next

- Version 3 will be module 03: mission control in NASA's Open MCT
