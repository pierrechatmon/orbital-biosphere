# Shared telemetry format

Every Orbital Biosphere module writes its data in this one format. That is what lets a new module plug into Splunk, the mission control screen and every other module without custom work.

The file is JSON Lines: one JSON record per line. Splunk reads it directly.

## A reading

One per sensor, per minute.

```json
{"type": "reading", "t_min": 635, "time": "10:35", "module": "life-support", "sensor": "co2", "value": 3.002, "unit": "mmHg", "severity": "WARNING"}
```

| Field | Meaning |
|---|---|
| `type` | `reading` |
| `t_min` | Minutes since the mission started |
| `time` | The same time as HH:MM |
| `module` | Which module sent it, for example `life-support` or `greenhouse` |
| `sensor` | Short lowercase name, for example `co2` |
| `value` | The number |
| `unit` | The unit, for example `mmHg` or `kPa` |
| `severity` | `OK`, `CAUTION`, `WARNING` or `EMERGENCY` at that minute |

## An alert

One each time a severity changes.

```json
{"type": "alert", "t_min": 635, "time": "10:35", "module": "life-support", "sensor": "co2", "severity": "WARNING", "change": "raised", "message": "Over the NASA limit of 3 mmHg. Crews report headaches here. Fix the scrubber now."}
```

| Field | Meaning |
|---|---|
| `type` | `alert` |
| `change` | `raised` or `cleared` |
| `message` | What it means for the crew and what to do |

The other fields match a reading.

## Sensors so far

| `sensor` | Unit | What it is |
|---|---|---|
| `co2` | mmHg | Carbon dioxide, 1-hour average |
| `o2` | mmHg | Inspired oxygen, 1-hour average |
| `pressure` | kPa | Cabin pressure |
| `integrity` | kPa | Not a physical sensor. The pressure rise the CO2 sensor does not explain. Near zero when the sensors agree. Added in module 02. |

## Rules for new modules

1. Use your own `module` name.
2. Keep sensor names short and lowercase.
3. Always include a unit.
4. Use the same four severity words.
