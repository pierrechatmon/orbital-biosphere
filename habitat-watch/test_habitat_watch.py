"""
Checks that the simulation does what the physics says it should.

Run it:
    python test_habitat_watch.py
"""

import math

import habitat_watch as hw

CREW, VOLUME, FAULT_HOUR = 4, 150.0, 8.0


def simulate(scenario, hours=24, integrity=True):
    return hw.run(scenario, hours, CREW, VOLUME, FAULT_HOUR, seed=7, integrity=integrity)


def test_nominal_run_raises_no_alerts():
    rows, alerts, *_ = simulate("nominal")
    assert alerts == [], "a healthy habitat should stay quiet"
    settled = [r[2] for r in rows[420:]]          # after the glitch has left the 1-hour window
    assert all(1.9 < value < 2.1 for value in settled), "CO2 should hold near 2.0 mmHg"


def test_sensor_glitch_is_filtered():
    rows, alerts, fault_minute, glitch_minute, _ = simulate("scrubber")
    assert rows[glitch_minute][1] > 7.0, "the raw glitch reading should be far over every limit"
    early = [a for a in alerts if a[0] < fault_minute]
    assert early == [], "one junk reading must not raise an alert"


def test_co2_rises_at_the_rate_the_math_predicts():
    # Hand calculation: moles of CO2 the crew makes per hour, turned into pressure.
    mol_per_hour = CREW * hw.CO2_KG_PER_PERSON_DAY / hw.CO2_KG_PER_MOL / 24
    pa_per_mol = hw.R * hw.CABIN_TEMP_K / VOLUME
    expected = mol_per_hour * pa_per_mol / hw.PA_PER_MMHG        # about 0.48 mmHg per hour

    rows, *_ = simulate("scrubber")
    measured = (rows[12 * 60][2] - rows[10 * 60][2]) / 2          # average rise, hour 10 to 12
    assert abs(measured - expected) / expected < 0.05, (measured, expected)


def test_alerts_escalate_in_order():
    _, alerts, *_ = simulate("scrubber")
    raised = [a[2] for a in alerts if a[1] == "CO2" and a[5] == "RAISED"]
    assert raised == ["CAUTION", "WARNING", "EMERGENCY"], raised


def test_leak_loses_one_percent_of_air_per_hour():
    rows, *_ = simulate("leak")
    start, end = rows[8 * 60][5], rows[24 * 60][5]
    expected_ratio = math.exp(-0.01 * 16)                         # 16 hours of leaking
    assert abs(end / start - expected_ratio) < 0.01, (end / start, expected_ratio)


def test_telemetry_follows_the_shared_format():
    *_, telemetry = simulate("scrubber")
    readings = [t for t in telemetry if t["type"] == "reading"]
    alerts = [t for t in telemetry if t["type"] == "alert"]
    assert len(readings) == 4 * (24 * 60 + 1), "three sensors plus the integrity check, every minute"
    assert len(alerts) == 3
    for record in readings:
        assert set(record) == {"type", "t_min", "time", "module", "sensor", "value", "unit", "severity"}
        assert record["module"] == "life-support"
        assert record["severity"] in hw.SEVERITY_RANK


def test_spoofed_sensor_hides_the_failure_without_the_cross_check():
    rows, alerts, *_ = simulate("spoof", integrity=False)
    assert alerts == [], "with the cross-check off, the attack should go unnoticed"
    assert max(r[2] for r in rows) < hw.CO2_CAUTION, "the sensor keeps reporting normal air"
    assert max(r[7] for r in rows) > hw.CO2_EMERGENCY, "while the real air is past the emergency level"


def test_cross_check_catches_the_spoofed_sensor():
    _, alerts, fault_minute, *_ = simulate("spoof")
    raised = [a for a in alerts if a[1] == "INTEGRITY" and a[5] == "RAISED"]
    assert [a[2] for a in raised] == ["WARNING", "EMERGENCY"], raised
    assert raised[0][0] - fault_minute < 180, "caught within three hours of the fault"


def test_cross_check_stays_quiet_when_sensors_are_honest():
    for scenario, hours in (("nominal", 24), ("scrubber", 24), ("leak", 24), ("oxygen", 48)):
        _, alerts, *_ = simulate(scenario, hours)
        assert not [a for a in alerts if a[1] == "INTEGRITY"], f"false integrity alert in {scenario}"


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print(f"PASS  {test.__name__}")
    print(f"\n{len(tests)} checks passed.")
