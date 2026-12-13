"""Optional import of a climber's own history from TopLogger.

TopLogger has no official export. This reads the same interface its web app uses,
which is undocumented and may change without notice. The login token is used for
the two requests below and is never saved, logged or shown.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from . import grades
from .store import new_id

URL = "https://app.toplogger.nu/graphql"
SOURCE = "toplogger"
MAX_BYTES = 100_000_000

_DAY_FIELDS = "id tickType wasRepeat climb { id grade holdColor { nameLoc } }"
HISTORY = f"""query History($userId: ID!) {{
  climbDays(userId: $userId, gymIdNotNull: true) {{
    id statsAtDate gym {{ name }}
    boulders: climbUserDays(climbType: "boulder") {{ {_DAY_FIELDS} }}
    routes: climbUserDays(climbType: "route") {{ {_DAY_FIELDS} }}
  }}
}}"""


class TopLoggerError(Exception):
    """Message is meant for the user and never contains the token."""


def extract_token(pasted: str) -> str:
    """Accepts the whole browser value ({"access": {"token": ...}, ...}) or just the access token."""
    pasted = pasted.strip()
    if pasted.startswith("{"):
        try:
            token = json.loads(pasted)["access"]["token"]
        except (ValueError, KeyError, TypeError):
            raise TopLoggerError("That text does not contain an access token. Copy the complete value.") from None
    else:
        token = pasted.strip('"')
    if not isinstance(token, str) or token.count(".") != 2 or any(ch.isspace() for ch in token):
        raise TopLoggerError("That does not look like a TopLogger login token.")
    return token


def _post(token: str, query: str, variables: dict) -> dict:
    req = urllib.request.Request(
        URL, data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}",
                 "User-Agent": "climbing-coach personal import"})
    expired = "TopLogger did not accept the login. Reload TopLogger in your browser, copy the value again and retry."
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.loads(r.read(MAX_BYTES))
    except urllib.error.HTTPError as e:
        raise TopLoggerError(expired if e.code in (401, 403) else f"TopLogger answered with error {e.code}.") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise TopLoggerError("Could not reach TopLogger. Check your internet connection.") from None
    except ValueError:
        raise TopLoggerError("TopLogger sent an answer this app does not understand.") from None
    if not isinstance(body, dict) or body.get("errors") or not isinstance(body.get("data"), dict):
        text = json.dumps(body.get("errors", "") if isinstance(body, dict) else "").lower()
        if "unauth" in text or "jwt" in text or "forbidden" in text:
            raise TopLoggerError(expired)
        raise TopLoggerError("TopLogger refused the request. Its interface may have changed; enter your pyramid by hand instead.")
    return body["data"]


def _scale(discipline: str) -> list:
    """(number, grade). TopLogger stores 6a as 600, 6a+ as 617, 6b as 633 and so on."""
    out = []
    for g in grades.ladder(discipline):
        n = int(g[0]) * 100
        rest = g[1:].lower()
        if rest[:1] in ("a", "b", "c") and rest:
            n += round("abc".index(rest[0]) * 100 / 3 + (100 / 6 if rest.endswith("+") else 0))
        elif rest == "+":
            n += 50
        out.append((n, g))
    return out


def to_grade(discipline: str, number):
    try:
        number = float(number)
    except (TypeError, ValueError):
        return None
    if not 200 <= number <= 1000:  # 0 means the climb has no grade
        return None
    return min(_scale(discipline), key=lambda x: abs(x[0] - number))[1]


@dataclass
class Preview:
    sessions: list = field(default_factory=list)
    climbs: list = field(default_factory=list)
    unmatched: Counter = field(default_factory=Counter)  # reason -> number of climbs


def convert(data: dict) -> Preview:
    """Turn TopLogger's answer into our rows. Anything unclear is counted, not guessed."""
    out = Preview()
    try:
        for day in data["climbDays"]:
            when = date.fromisoformat(day["statsAtDate"][:10])
            gym = ((day.get("gym") or {}).get("name") or "").strip()
            sid, rows = new_id("s"), []
            for disc, key in (("boulder", "boulders"), ("route", "routes")):
                for t in day.get(key) or []:
                    climb = t.get("climb") or {}
                    grade, tick = to_grade(disc, climb.get("grade")), t.get("tickType")
                    if grade is None:
                        out.unmatched["climb has no usable grade"] += 1
                        continue
                    if tick not in (None, 0, 1, 2, 3):
                        out.unmatched[f"unknown result type {tick}"] += 1
                        continue
                    result = {1: "send", 2: "flash", 3: "flash"}.get(tick, "attempt")  # 3 = onsight
                    if t.get("wasRepeat") and result != "attempt":
                        result = "repeat"
                    colour = (climb.get("holdColor") or {}).get("nameLoc")
                    rows.append({
                        "climb_id": new_id("c") + f"-{len(out.climbs) + len(rows)}", "session_id": sid, "date": when,
                        "discipline": disc, "grade": grade, "gym": gym,
                        "colour": colour if isinstance(colour, str) else "", "result": result,
                        "count": 1, "attempts": None, "source": SOURCE, "source_id": str(t["id"])})
            if rows:
                kinds = {r["discipline"] for r in rows}
                out.sessions.append({
                    "session_id": sid, "date": when, "status": "done",
                    "session_type": kinds.pop() if len(kinds) == 1 else "mixed",
                    "pain": {}, "comment": "", "source": SOURCE, "source_id": str(day["id"])})
                out.climbs.extend(rows)
    except (KeyError, TypeError, ValueError, AttributeError):
        raise TopLoggerError("TopLogger's data has a different shape than expected, so nothing was imported.") from None
    return out


def fetch(pasted_token: str, post=_post) -> Preview:
    token = extract_token(pasted_token)
    me = (post(token, "query Me { userMe { id } }", {}).get("userMe") or {}).get("id")
    if not me:
        raise TopLoggerError("TopLogger did not say which account this is. Log in there again and retry.")
    return convert(post(token, HISTORY, {"userId": me}))
