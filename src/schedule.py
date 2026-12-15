import re
from typing import Dict, List, Tuple
from src.schemas import MedicineItem, MedicineSchedule, ScheduleRow

SCHEDULE_DISCLAIMER = (
    "This schedule only restates your doctor's prescription. It is not medical advice. "
    "If anything is unclear or does not match your paper prescription, ask your doctor or pharmacist. "
    "Do not change doses on your own."
)

_FREQ_SLOTS: Dict[str, Tuple[str, List[str]]] = {
    "OD": ("Once daily", ["Morning"]),
    "QD": ("Once daily", ["Morning"]),
    "BD": ("Twice daily", ["Morning", "Night"]),
    "BID": ("Twice daily", ["Morning", "Night"]),
    "TDS": ("Three times daily", ["Morning", "Afternoon", "Night"]),
    "TID": ("Three times daily", ["Morning", "Afternoon", "Night"]),
    "QID": ("Four times daily", ["Morning", "Afternoon", "Evening", "Night"]),
    "HS": ("At bedtime", ["Night"]),
    "SOS": ("Only if needed (SOS)", ["As Needed / Other"]),
    "PRN": ("Only if needed (PRN)", ["As Needed / Other"]),
}

_MEAL_MAP: Dict[str, str] = {
    "AC": "Before meals",
    "BEFORE MEALS": "Before meals",
    "BEFORE MEAL": "Before meals",
    "EMPTY STOMACH": "Before meals (empty stomach)",
    "PC": "After meals",
    "AFTER MEALS": "After meals",
    "AFTER MEAL": "After meals",
    "WITH MEALS": "With meals",
    "WITH FOOD": "With meals",
    "HS": "At bedtime",
    "AT BEDTIME": "At bedtime",
}


def _map_frequency(freq_raw: str, timing_raw: str) -> Tuple[str, List[str], bool]:
    """
    Deterministically map frequency_raw (+ optional timing_raw) to (when_label, slots, is_mapped).
    Never guesses unmappable values.
    """
    raw = freq_raw.strip()
    upper = raw.upper()

    if not raw:
        t_upper = timing_raw.strip().upper()
        if t_upper in {"HS", "AT BEDTIME"}:
            return "At bedtime (HS)", ["Night"], True
        return "Follow the doctor's written instruction: (not specified)", ["As Needed / Other"], False

    # Check 3-part pattern like 1+0+1 or 1-0-1
    m3 = re.fullmatch(r"(\d+)\s*[-+]\s*(\d+)\s*[-+]\s*(\d+)", raw)
    if m3:
        m_cnt, a_cnt, n_cnt = int(m3.group(1)), int(m3.group(2)), int(m3.group(3))
        slots: List[str] = []
        if m_cnt > 0:
            slots.append("Morning")
        if a_cnt > 0:
            slots.append("Afternoon")
        if n_cnt > 0:
            slots.append("Night")
        if not slots:
            return f"Follow the doctor's written instruction: {raw}", ["As Needed / Other"], False
        return f"{raw} ({', '.join(slots)})", slots, True

    # Check 4-part pattern like 1-0-1-1
    m4 = re.fullmatch(r"(\d+)\s*[-+]\s*(\d+)\s*[-+]\s*(\d+)\s*[-+]\s*(\d+)", raw)
    if m4:
        counts = [int(m4.group(i)) for i in range(1, 5)]
        slot_names = ["Morning", "Afternoon", "Evening", "Night"]
        slots = [name for cnt, name in zip(counts, slot_names) if cnt > 0]
        if not slots:
            return f"Follow the doctor's written instruction: {raw}", ["As Needed / Other"], False
        return f"{raw} ({', '.join(slots)})", slots, True

    if upper in _FREQ_SLOTS:
        desc, slots = _FREQ_SLOTS[upper]
        if upper in {"OD", "QD"} and timing_raw.strip().upper() in {"HS", "AT BEDTIME", "NIGHT"}:
            slots = ["Night"]
        return f"{upper} ({desc})", slots, True

    return f"Follow the doctor's written instruction: {raw}", ["As Needed / Other"], False


def _map_timing(timing_raw: str) -> str:
    raw = timing_raw.strip()
    if not raw:
        return "As written"
    upper = raw.upper()
    if upper in _MEAL_MAP:
        return _MEAL_MAP[upper]
    for key, val in _MEAL_MAP.items():
        if key in upper:
            return val
    return f"Follow the doctor's written instruction: {raw}"


def build_schedule(confirmed_medicines: List[MedicineItem]) -> MedicineSchedule:
    """
    Deterministically build a medicine schedule table and day-timeline from confirmed medicines.
    Uses NO LLM and never guesses unmappable frequencies or timings.
    """
    timeline: Dict[str, List[str]] = {
        "Morning": [],
        "Afternoon": [],
        "Evening": [],
        "Night": [],
        "As Needed / Other": [],
    }
    rows: List[ScheduleRow] = []
    unmapped_notes: List[str] = []

    for med in confirmed_medicines:
        if not med.name.strip():
            continue

        when_label, slots, mapped = _map_frequency(med.frequency_raw, med.timing_raw)
        meal_label = _map_timing(med.timing_raw)
        how_much = " ".join(p for p in [med.dose.strip(), med.form.strip()] if p).strip() or "As written"
        duration = med.duration.strip() or "As written"

        if not mapped:
            unmapped_notes.append(f"{med.name}: {when_label}")

        rows.append(
            ScheduleRow(
                medicine=med.name.strip(),
                strength=med.strength.strip(),
                how_much=how_much,
                when=when_label,
                before_after_meal=meal_label,
                duration=duration,
                instructions=med.instructions.strip(),
            )
        )

        entry_text = f"{med.name.strip()}"
        if med.strength.strip():
            entry_text += f" ({med.strength.strip()})"
        if how_much != "As written":
            entry_text += f" — {how_much}"
        if meal_label != "As written":
            entry_text += f" [{meal_label}]"

        for slot in slots:
            if slot in timeline:
                timeline[slot].append(entry_text)

    return MedicineSchedule(rows=rows, timeline=timeline, unmapped_notes=unmapped_notes)

