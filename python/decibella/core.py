"""Decibella conservative noise-dose and hearing protection planning model.

This module is intentionally deterministic and local-first. It is not a medical
device, diagnostic tool, calibrated sound meter, or occupational compliance
calculator. It uses a NIOSH-style 85 dBA / 8 h anchor with a 3 dB exchange rate
for consumer planning guidance.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from math import log2, pow
from typing import Any, Dict, Iterable, List, Optional

ANCHOR_DBA = 85.0
ANCHOR_MINUTES = 480.0
EXCHANGE_DB = 3.0

PRESET_DBA: Dict[str, float] = {
    "quiet room": 45.0,
    "conversation": 60.0,
    "busy cafe": 75.0,
    "city traffic": 82.0,
    "commute": 88.0,
    "gym class": 94.0,
    "headphones moderate": 80.0,
    "headphones loud": 92.0,
    "sports venue": 96.0,
    "concert": 100.0,
    "club": 101.0,
    "power tool": 102.0,
    "yard equipment": 98.0,
    "fireworks nearby": 120.0,
    "workshop": 95.0,
    "childcare/event room": 88.0,
    "custom": 85.0,
}

# Conservative real-world planning attenuations, not laboratory NRR promises.
PROTECTION_ATTENUATION_DBA: Dict[str, float] = {
    "none": 0.0,
    "foam plugs": 12.0,
    "filtered musician plugs": 9.0,
    "earmuffs": 15.0,
    "plugs + muffs": 20.0,
    "anc headphones": 4.0,
    "custom molded plugs": 13.0,
    "unknown": 0.0,
}

FIT_MULTIPLIER: Dict[str, float] = {
    "poor": 0.35,
    "uncertain": 0.55,
    "okay": 0.75,
    "good": 0.9,
    "excellent": 1.0,
}

RED_FLAG_SYMPTOMS = {
    "pain",
    "vertigo",
    "dizziness",
    "sudden_change",
    "sudden hearing change",
    "drainage",
    "one_sided",
    "one-sided",
    "persistent_ringing",
}


@dataclass(frozen=True)
class ProtectionUse:
    """How hearing protection was used during an event."""

    kind: str = "none"
    fit_confidence: str = "uncertain"
    worn_fraction: float = 0.0
    nrr: Optional[float] = None
    removed_notes: str = ""

    def attenuation_dba(self) -> float:
        if self.kind == "none" or self.worn_fraction <= 0:
            return 0.0
        base = PROTECTION_ATTENUATION_DBA.get(self.kind.lower(), PROTECTION_ATTENUATION_DBA["unknown"])
        if self.nrr is not None:
            # EPA/NIOSH-style consumer derating: subtract 7 for A-weighting, then halve.
            base = min(base or 999.0, max(0.0, (self.nrr - 7.0) * 0.5))
        fit = FIT_MULTIPLIER.get(self.fit_confidence.lower(), FIT_MULTIPLIER["uncertain"])
        return round(max(0.0, base * fit), 2)


@dataclass(frozen=True)
class SymptomCheck:
    ringing: bool = False
    muffled_hearing: bool = False
    pain: bool = False
    fullness: bool = False
    vertigo: bool = False
    sudden_change: bool = False
    drainage: bool = False
    one_sided: bool = False
    duration_after_event_hours: float = 0.0

    def red_flags(self) -> List[str]:
        flags: List[str] = []
        if self.pain:
            flags.append("ear pain")
        if self.vertigo:
            flags.append("vertigo/dizziness")
        if self.sudden_change:
            flags.append("sudden hearing change")
        if self.drainage:
            flags.append("ear drainage")
        if self.one_sided:
            flags.append("one-sided symptoms")
        if self.ringing and self.duration_after_event_hours >= 24:
            flags.append("ringing lasting 24+ hours")
        if self.muffled_hearing and self.duration_after_event_hours >= 24:
            flags.append("muffled hearing lasting 24+ hours")
        return flags

    def warning_notes(self) -> List[str]:
        notes: List[str] = []
        if self.ringing:
            notes.append("Ringing after noise is a warning sign; avoid stacking more loud exposure.")
        if self.muffled_hearing:
            notes.append("Muffled hearing can reflect temporary threshold shift; plan quiet recovery and monitor.")
        if self.fullness:
            notes.append("Ear fullness after noise deserves caution, especially if it persists or is one-sided.")
        notes.extend([f"Red flag: {flag}; seek professional medical/audiology guidance." for flag in self.red_flags()])
        return notes


@dataclass(frozen=True)
class ExposureEvent:
    activity: str
    minutes: float
    dba: Optional[float] = None
    preset: Optional[str] = None
    protection: ProtectionUse = field(default_factory=ProtectionUse)
    impulse_flag: bool = False
    intermittent_fraction: float = 1.0
    source_distance_note: str = ""
    symptoms: SymptomCheck = field(default_factory=SymptomCheck)
    notes: str = ""

    def estimated_dba(self) -> float:
        if self.dba is not None:
            return float(self.dba)
        key = (self.preset or self.activity or "custom").lower()
        return PRESET_DBA.get(key, PRESET_DBA["custom"])


def allowable_minutes(dba: float) -> float:
    """Recommended exposure minutes at a level using 85 dBA/8 h, 3 dB exchange."""
    return ANCHOR_MINUTES * pow(2.0, (ANCHOR_DBA - float(dba)) / EXCHANGE_DB)


def dose_percent_for(level_dba: float, minutes: float) -> float:
    if minutes <= 0:
        return 0.0
    return (float(minutes) / ANCHOR_MINUTES) * 100.0 * pow(2.0, (float(level_dba) - ANCHOR_DBA) / EXCHANGE_DB)


def equivalent_level_for_dose(dose_percent: float, minutes: float) -> Optional[float]:
    if dose_percent <= 0 or minutes <= 0:
        return None
    return ANCHOR_DBA + EXCHANGE_DB * log2((dose_percent / 100.0) * (ANCHOR_MINUTES / minutes))


def event_dose_percent(event: ExposureEvent) -> float:
    level = event.estimated_dba()
    minutes = max(0.0, event.minutes) * min(max(event.intermittent_fraction, 0.0), 1.0)
    worn = min(max(event.protection.worn_fraction, 0.0), 1.0)
    attenuation = event.protection.attenuation_dba()
    protected_minutes = minutes * worn
    unprotected_minutes = minutes * (1.0 - worn)
    return dose_percent_for(level - attenuation, protected_minutes) + dose_percent_for(level, unprotected_minutes)


def risk_state(total_dose_percent: float, has_red_flags: bool = False, has_impulse: bool = False) -> str:
    if has_red_flags:
        return "symptom boundary"
    if has_impulse:
        return "impulse caution"
    if total_dose_percent < 50:
        return "green"
    if total_dose_percent <= 100:
        return "yellow"
    return "red"


def time_left_at_level(total_dose_percent: float, level_dba: float, protection: ProtectionUse | None = None) -> float:
    remaining = max(0.0, 100.0 - total_dose_percent)
    if remaining <= 0:
        return 0.0
    p = protection or ProtectionUse()
    effective = float(level_dba) - p.attenuation_dba()
    minutes_for_100 = allowable_minutes(effective)
    return round(minutes_for_100 * remaining / 100.0, 1)


def recommendation_for_event(event: ExposureEvent, dose_percent: float) -> List[str]:
    level = event.estimated_dba()
    recs: List[str] = []
    if event.impulse_flag or level >= 115:
        recs.append("Impulse/blast-level noise boundary: avoid exposure where possible and use authoritative/professional safety guidance; ordinary earplugs are not a guarantee.")
    if dose_percent >= 100:
        recs.append(f"{event.activity} alone exceeds a full conservative daily budget because {level:.0f} dBA for {event.minutes:g} min stacks dose quickly under the 3 dB exchange rule.")
    elif dose_percent >= 50:
        recs.append(f"{event.activity} is a dominant exposure ({dose_percent:.0f}% dose); shorten duration, increase distance, or improve protection before adding more noise.")
    elif level >= 94:
        recs.append(f"At about {level:.0f} dBA, every 3 dB increase halves recommended time; pack fitted plugs and plan breaks.")
    if event.protection.kind.lower() == "none" and level >= 85:
        recs.append("No protection logged for 85+ dBA sound; consider well-fitted plugs/muffs and reduce time near the source.")
    if event.protection.kind.lower() != "none":
        att = event.protection.attenuation_dba()
        recs.append(f"Protection credited conservatively at {att:.1f} dBA because real attenuation depends on fit and worn fraction, not just the label.")
    recs.extend(event.symptoms.warning_notes())
    return recs


def plan_day(events: Iterable[ExposureEvent], day: str | None = None) -> Dict[str, Any]:
    event_list = list(events)
    rows: List[Dict[str, Any]] = []
    total = 0.0
    red_flags: List[str] = []
    has_impulse = False

    for event in event_list:
        dose = event_dose_percent(event)
        total += dose
        level = event.estimated_dba()
        flags = event.symptoms.red_flags()
        red_flags.extend([f"{event.activity}: {flag}" for flag in flags])
        has_impulse = has_impulse or event.impulse_flag or level >= 115
        rows.append(
            {
                "activity": event.activity,
                "estimated_dba": round(level, 1),
                "minutes": round(event.minutes, 1),
                "protection": event.protection.kind,
                "credited_attenuation_dba": event.protection.attenuation_dba(),
                "dose_percent": round(dose, 1),
                "allowable_minutes_at_level": round(allowable_minutes(level), 1),
                "recommendations": recommendation_for_event(event, dose),
                "impulse_flag": event.impulse_flag,
            }
        )

    rows.sort(key=lambda r: r["dose_percent"], reverse=True)
    total_minutes = sum(max(0.0, e.minutes) * min(max(e.intermittent_fraction, 0.0), 1.0) for e in event_list)
    leq = equivalent_level_for_dose(total, total_minutes) if total_minutes else None
    state = risk_state(total, bool(red_flags), has_impulse)
    summary_recs = _summary_recommendations(total, state, rows, red_flags, has_impulse)
    return {
        "date": day or date.today().isoformat(),
        "risk_state": state,
        "total_dose_percent": round(total, 1),
        "equivalent_continuous_dba": round(leq, 1) if leq is not None else None,
        "dominant_event": rows[0]["activity"] if rows else None,
        "events": rows,
        "red_flags": red_flags,
        "recommendations": summary_recs,
        "safety_disclaimer": "Planning guidance only; not diagnosis, calibrated measurement, medical advice, or occupational/legal compliance certification.",
    }


def _summary_recommendations(total: float, state: str, rows: List[Dict[str, Any]], red_flags: List[str], has_impulse: bool) -> List[str]:
    recs: List[str] = []
    if red_flags:
        recs.append("Stop stacking loud exposure and seek professional medical/audiology guidance for red-flag symptoms: " + "; ".join(red_flags))
    if has_impulse:
        recs.append("Impulse noise (fireworks, gunfire, sirens, impacts/blasts) is outside ordinary dose optimization; prioritize avoidance, distance, and authoritative protection guidance.")
    if total > 100:
        recs.append(f"Daily dose is {total:.0f}%, above the conservative 100% budget; skip the next loud stop or substantially reduce level/duration.")
    elif total >= 50:
        recs.append(f"Daily dose is {total:.0f}%; keep the rest of the day quiet and avoid stacking another 85+ dBA activity.")
    else:
        recs.append(f"Daily dose is {total:.0f}%; plan remains in the green zone if later noise is limited.")
    if rows:
        top = rows[0]
        recs.append(f"Dominant contributor is {top['activity']} at {top['dose_percent']}% dose; changing this item gives the biggest reduction.")
    recs.append("Mechanism: Decibella uses an 85 dBA/8 h anchor and a 3 dB exchange rate, so each +3 dB roughly doubles dose and halves recommended time.")
    return recs


def exposure_from_dict(data: Dict[str, Any]) -> ExposureEvent:
    prot = data.get("protection") or {}
    sym = data.get("symptoms") or {}
    if isinstance(prot, str):
        prot = {"kind": prot, "worn_fraction": 1.0 if prot.lower() != "none" else 0.0}
    return ExposureEvent(
        activity=str(data.get("activity", "custom")),
        minutes=float(data.get("minutes", data.get("duration_minutes", 0.0))),
        dba=None if data.get("dba") is None else float(data["dba"]),
        preset=data.get("preset"),
        protection=ProtectionUse(
            kind=str(prot.get("kind", prot.get("type", "none"))),
            fit_confidence=str(prot.get("fit_confidence", "uncertain")),
            worn_fraction=float(prot.get("worn_fraction", 0.0)),
            nrr=None if prot.get("nrr") is None else float(prot["nrr"]),
            removed_notes=str(prot.get("removed_notes", "")),
        ),
        impulse_flag=bool(data.get("impulse_flag", False)),
        intermittent_fraction=float(data.get("intermittent_fraction", 1.0)),
        source_distance_note=str(data.get("source_distance_note", "")),
        symptoms=SymptomCheck(
            ringing=bool(sym.get("ringing", False)),
            muffled_hearing=bool(sym.get("muffled_hearing", False)),
            pain=bool(sym.get("pain", False)),
            fullness=bool(sym.get("fullness", False)),
            vertigo=bool(sym.get("vertigo", False)),
            sudden_change=bool(sym.get("sudden_change", False)),
            drainage=bool(sym.get("drainage", False)),
            one_sided=bool(sym.get("one_sided", False)),
            duration_after_event_hours=float(sym.get("duration_after_event_hours", 0.0)),
        ),
        notes=str(data.get("notes", "")),
    )


def plan_from_dict(payload: Dict[str, Any]) -> Dict[str, Any]:
    return plan_day([exposure_from_dict(item) for item in payload.get("events", [])], day=payload.get("date"))
