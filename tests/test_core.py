import pytest

from decibella import (
    ExposureEvent,
    ProtectionUse,
    SymptomCheck,
    allowable_minutes,
    dose_percent_for,
    event_dose_percent,
    plan_day,
    time_left_at_level,
)
from decibella.core import plan_from_dict


def test_three_db_exchange_halves_time_and_doubles_dose():
    assert allowable_minutes(85) == pytest.approx(480)
    assert allowable_minutes(88) == pytest.approx(240)
    assert allowable_minutes(100) == pytest.approx(15, rel=0.03)
    assert dose_percent_for(88, 240) == pytest.approx(100)
    assert dose_percent_for(88, 120) == pytest.approx(50)


def test_protection_derating_and_worn_fraction_reduce_but_do_not_erase_dose():
    unprotected = ExposureEvent("concert", 60, dba=100)
    protected = ExposureEvent(
        "concert",
        60,
        dba=100,
        protection=ProtectionUse("foam plugs", fit_confidence="good", worn_fraction=1.0, nrr=29),
    )
    partial = ExposureEvent(
        "concert",
        60,
        dba=100,
        protection=ProtectionUse("foam plugs", fit_confidence="good", worn_fraction=0.5, nrr=29),
    )
    assert event_dose_percent(protected) < event_dose_percent(partial) < event_dose_percent(unprotected)
    assert protected.protection.attenuation_dba() <= 11.0


def test_plan_ranks_dominant_exposure_among_three_activities():
    report = plan_day(
        [
            ExposureEvent("commute", 45, preset="commute"),
            ExposureEvent("gym class", 50, preset="gym class"),
            ExposureEvent(
                "concert",
                120,
                dba=100,
                protection=ProtectionUse("filtered musician plugs", "good", 0.9),
            ),
        ],
        day="2026-05-03",
    )
    assert report["date"] == "2026-05-03"
    assert report["dominant_event"] == "concert"
    assert report["events"][0]["dose_percent"] >= report["events"][1]["dose_percent"]
    assert any("3 dB exchange" in rec for rec in report["recommendations"])
    assert "occupational/legal compliance" in report["safety_disclaimer"]


def test_symptom_red_flags_override_numeric_optimization():
    report = plan_day(
        [
            ExposureEvent(
                "headphones",
                20,
                dba=78,
                symptoms=SymptomCheck(sudden_change=True, one_sided=True),
            )
        ]
    )
    assert report["risk_state"] == "symptom boundary"
    assert report["red_flags"]
    assert any("seek professional" in rec.lower() for rec in report["recommendations"])


def test_time_left_after_existing_dose_uses_effective_protected_level():
    no_plugs = time_left_at_level(50, 94)
    plugs = time_left_at_level(50, 94, ProtectionUse("filtered musician plugs", "good", 1.0))
    assert plugs > no_plugs
    assert time_left_at_level(101, 85) == 0


def test_plan_from_dict_accepts_fixture_shape():
    payload = {
        "date": "2026-05-03",
        "events": [
            {"activity": "power tool", "minutes": 10, "dba": 102, "protection": "earmuffs"},
            {"activity": "fireworks nearby", "minutes": 2, "preset": "fireworks nearby", "impulse_flag": True},
        ],
    }
    report = plan_from_dict(payload)
    assert report["risk_state"] == "impulse caution"
    assert any(event["impulse_flag"] for event in report["events"])
