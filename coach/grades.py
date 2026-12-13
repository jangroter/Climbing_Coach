"""Grade ladders and gym-colour mapping. Standard library only (Python 3.9+)."""
from __future__ import annotations

DISCIPLINES = ("boulder", "route")


def _ladder(start: int, end: int, upper: bool) -> list:
    out = []
    for n in range(start, end + 1):
        for letter in "abc":
            for plus in ("", "+"):
                g = "{}{}".format(n, letter) + plus
                out.append(g.upper() if upper else g)
    return out


# Font for boulders (capital letters), French for routes (small letters).
FONT = ["3", "4", "4+", "5", "5+"] + _ladder(6, 8, True) + ["9A"]
FRENCH = ["3", "4a", "4b", "4c", "5a", "5a+", "5b", "5b+", "5c", "5c+"] + _ladder(6, 9, False)
LADDERS = {"boulder": FONT, "route": FRENCH}


def ladder(discipline: str) -> list:
    return LADDERS[discipline]


def index(discipline: str, grade: str) -> int:
    """Position on the ladder. Raises ValueError for an unknown grade."""
    try:
        return LADDERS[discipline].index(grade)
    except (KeyError, ValueError):
        raise ValueError("'{}' is not a {} grade".format(grade, discipline))


def is_grade(discipline: str, grade: str) -> bool:
    return grade in LADDERS.get(discipline, ())


def normalise(discipline: str, text: str) -> str:
    """Accept '6a+' for a boulder or '6A+' for a route and fix the case."""
    text = (text or "").strip()
    for g in LADDERS.get(discipline, ()):
        if g.lower() == text.lower():
            return g
    raise ValueError("'{}' is not a {} grade".format(text, discipline))


def colour_to_grade(gyms: list, gym: str, discipline: str, colour: str):
    """Middle of the gym's range for this colour (rounded down), or None."""
    for row in gyms:
        if (row["gym"].lower(), row["discipline"], row["colour"].lower()) == (
            gym.lower(), discipline, colour.lower()):
            lo, hi = index(discipline, row["grade_low"]), index(discipline, row["grade_high"])
            return LADDERS[discipline][(lo + hi) // 2]
    return None
