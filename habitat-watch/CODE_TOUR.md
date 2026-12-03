# Code tour: habitat_watch.py in seven stops

Read the file top to bottom with this next to it. Each stop is one section of the code.

## Stop 1: Physics constants

The numbers the crew and the air obey. One person makes 1.04 kg of CO2 a day. `R` and the cabin temperature turn an amount of gas into a pressure.

## Stop 2: Limits

Every alert threshold, in one place, with its source in a comment. To change when an alert fires, you change a number here and nothing else.

## Stop 3: The `Habitat` class

The cabin itself. It keeps count of how much CO2, oxygen and nitrogen is in the air.

- `__init__` fills the cabin with sea-level air and sizes the scrubber to hold CO2 at 2.0 mmHg.
- `step` moves the air forward one minute: the crew adds CO2 and uses oxygen, the machines undo that, and a leak removes a share of everything.
- `readings` turns the gas counts into what a sensor would show.

## Stop 4: The four `judge_` functions

Each takes one reading and returns a severity and a message. This is the triage step: OK, CAUTION, WARNING or EMERGENCY.

Three judge the air: `judge_co2`, `judge_o2` and `judge_pressure`. The fourth, `judge_integrity`, judges the sensors themselves. Stop 7 covers it.

## Stop 5: The `run` function

The main loop, one pass per minute.

1. Break something at the fault time.
2. Read the sensors and add a little noise.
3. Average CO2 and oxygen over the last 60 minutes.
4. Judge each sensor.
5. Log an alert only when the severity changes. Getting worse logs at once. Getting better has to hold for 15 minutes.
6. Write every reading to the telemetry stream.

## Stop 6: Outputs

`print_report` prints the timeline. `draw_chart` draws the picture. `main` reads the command-line options and saves the files.

## Stop 7: The spoof and the cross-check

Both live inside `run`.

**The spoof.** In the `spoof` scenario the scrubber dies and `spoofed` is set to True. From then on the CO2 reading is not taken from the cabin. It is copied from `co2_history`, the sensor's own last normal hour, played on a loop.

**The cross-check.** At minute 59 the program saves a baseline: normal pressure and normal CO2. Every minute after that it works out two numbers.

- `mismatch`: how much pressure has risen, minus the rise the CO2 sensor can explain. Near zero when the sensor is honest.
- `implied_co2`: what CO2 would have to be if all the extra pressure were CO2.

`judge_integrity` raises a WARNING when `mismatch` passes `INTEGRITY_LIMIT_KPA`, and an EMERGENCY when `implied_co2` passes the CO2 emergency level.

`--integrity off` skips the check, so you can watch the attack succeed.

## Four things to try

1. `--crew 6`. More people make CO2 faster. The alerts come sooner.
2. `--volume 300`. A bigger cabin dilutes the CO2. The alerts come later.
3. Change `CO2_WARNING` from 3.0 to 4.0 and run it again. One number moved the alert.
4. `--scenario spoof --integrity off`, then the same without `--integrity off`. Predict how many alerts each run raises.

If you can predict what each change does before you run it, you understand the code.
