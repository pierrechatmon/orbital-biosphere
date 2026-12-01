# Code tour: habitat_watch.py in six stops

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

## Stop 4: The three `judge_` functions

Each takes one reading and returns a severity and a message. This is the triage step: OK, CAUTION, WARNING or EMERGENCY.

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

## Three things to try

1. `--crew 6`. More people make CO2 faster. The alerts come sooner.
2. `--volume 300`. A bigger cabin dilutes the CO2. The alerts come later.
3. Change `CO2_WARNING` from 3.0 to 4.0 and run it again. One number moved the alert.

If you can predict what each change does before you run it, you understand the code.
