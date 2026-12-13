"""Reading and writing the data folder for the dashboard.

The dashboard may only write files it owns (see schema.SPECS). Claude owns the rest.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import tempfile
import threading
import unicodedata
import uuid
from datetime import date
from pathlib import Path

from . import schema
from .metrics import result_id
from .schema import DASHBOARD, SPECS, Data, Issue

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates"
_LOCK = threading.RLock()


class DataFileError(Exception):
    """A file could not be safely changed. The message is meant for the user."""


def new_id(prefix: str) -> str:
    return f"{prefix}-{date.today():%Y%m%d}-{uuid.uuid4().hex[:6]}"


class Store:
    def __init__(self, root: Path | None = None):
        self.root = Path(root or os.environ.get("CLIMBING_COACH_DATA") or ROOT / "data")
        self._cache: dict = {}  # path -> (mtime, size, rows, issues)
        self._good: dict = {}  # path -> last rows that had no errors

    def ensure(self) -> None:
        """Create the data folder from the templates. Never overwrites anything."""
        shared = self.root / "shared"
        shared.mkdir(parents=True, exist_ok=True)
        (self.root / "climbers").mkdir(exist_ok=True)
        for name in ("exercises.csv", "benchmark_tests.csv"):
            if not (shared / name).exists():
                shutil.copyfile(TEMPLATES / name, shared / name)
        if not (shared / "gyms.csv").exists():
            self._write_text(shared / "gyms.csv", schema.to_csv(SPECS["gyms"], []))

    # ---------- reading ----------

    def signature(self) -> str:
        """Changes whenever any data file changes."""
        h = hashlib.sha1()
        for p in sorted(self.root.rglob("*")):
            if p.suffix in (".csv", ".md") and not p.name.startswith("."):
                try:
                    st = p.stat()
                except FileNotFoundError:
                    continue
                h.update(f"{p}|{st.st_mtime_ns}|{st.st_size}\n".encode())
        return h.hexdigest()

    def _read(self, spec, path: Path, label: str):
        st = path.stat()
        hit = self._cache.get(path)
        if hit and hit[:2] == (st.st_mtime_ns, st.st_size):
            return hit[2], hit[3]
        try:
            rows, issues = schema.parse_csv(spec, path.read_text(encoding="utf-8"), label)
        except UnicodeDecodeError:
            rows, issues = [], [Issue("error", label, "is not saved as UTF-8 text")]
        if not any(i.level == "error" for i in issues):
            self._good[path] = rows
        elif path in self._good:
            rows = self._good[path]
            issues = issues + [Issue("warning", label, "showing the last valid version until this is fixed")]
        self._cache[path] = (st.st_mtime_ns, st.st_size, rows, issues)
        return rows, issues

    def load(self) -> Data:
        with _LOCK:
            return schema.load(self.root, self._read)

    # ---------- writing ----------

    @staticmethod
    def _write_text(path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                f.write(text)
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def _prepare(self, key: str, change, c: str = "") -> tuple:
        """Read the file as it is now, apply `change(rows) -> rows` and check it. Nothing is written."""
        spec = SPECS[key]
        if spec.owner != DASHBOARD:
            raise DataFileError(f"{spec.path} belongs to the coach; the dashboard does not edit it.")
        rel = spec.path.format(c=c)
        path = self.root / rel
        rows = []
        if path.exists():
            rows, issues = schema.parse_csv(spec, path.read_text(encoding="utf-8"), rel)
            if any(i.level == "error" for i in issues):
                raise DataFileError(f"Not saved, because {rel} has an error that must be fixed first. {issues[0]}")
        text = schema.to_csv(spec, change(list(rows)))
        _, issues = schema.parse_csv(spec, text, rel)
        if issues:
            raise DataFileError("Not saved. " + issues[0].message[0].upper() + issues[0].message[1:] + ".")
        return path, text

    def update_many(self, changes: list, c: str = "") -> None:
        """[(key, change)], or (key, change, climber) to write for several people.
        All are checked before any file is written."""
        with _LOCK:
            for path, text in [self._prepare(key, change, *(who or [c])) for key, change, *who in changes]:
                self._write_text(path, text)

    def update(self, key: str, change, c: str = "") -> None:
        self.update_many([(key, change)], c)

    def append(self, key: str, new: list, c: str = "") -> None:
        if new:
            self.update(key, lambda rows: rows + new, c)

    @staticmethod
    def _upserter(key: str, row: dict):
        idc = SPECS[key].id_col

        def change(rows):
            if any(r[idc] == row[idc] for r in rows):
                return [row if r[idc] == row[idc] else r for r in rows]
            return rows + [row]

        return change

    def upsert(self, key: str, row: dict, c: str = "") -> None:
        self.update(key, self._upserter(key, row), c)

    def remove(self, key: str, match, c: str = "") -> None:
        if (self.root / SPECS[key].path.format(c=c)).exists():
            self.update(key, lambda rows: [r for r in rows if not match(r)], c)

    def create_climber(self, name: str, profile: dict) -> str:
        plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
        base = re.sub(r"[^a-z0-9]+", "-", plain).strip("-") or "climber"
        with _LOCK:
            cid, n = base, 2
            while (self.root / "climbers" / cid).exists():
                cid, n = f"{base}-{n}", n + 1
            self.update("profile", lambda _: [dict(profile, name=name)], cid)
        return cid

    def profile_text(self, c: str) -> str:
        p = self.root / "climbers" / c / "profile.md"
        return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""

    def save_profile_text(self, c: str, text: str) -> None:
        self._write_text(self.root / "climbers" / c / "profile.md", text.strip() + "\n")

    def reviews(self, c: str) -> list:
        """[(name, text)], newest first."""
        folder = self.root / "climbers" / c / "reviews"
        files = sorted(folder.glob("*.md"), reverse=True) if folder.is_dir() else []
        return [(p.stem, p.read_text(encoding="utf-8", errors="replace")) for p in files]

    # ---------- sessions ----------

    def save_session(self, c: str, session: dict, exercises: list, climbs: list, results: dict | None = None) -> None:
        """Add or replace one session with its exercises, climbs and test results (test_id -> value)."""
        sid = session["session_id"]

        def replace(new):
            return lambda old: [r for r in old if r["session_id"] != sid] + new

        changes = [("sessions", self._upserter("sessions", session)),
                   ("exercise_log", replace(exercises)), ("climbs", replace(climbs))]
        if results or self._has_results(c):
            new = [dict(benchmark_id=result_id(sid, t), date=session["date"], test_id=t, value=v, comment="") for t, v in (results or {}).items()]
            changes.append(("benchmarks", lambda old: self._without_results(old, sid) + new))
        self.update_many(changes, c)

    def _has_results(self, c: str) -> bool:
        return (self.root / SPECS["benchmarks"].path.format(c=c)).exists()

    @staticmethod
    def _without_results(rows: list, sid: str) -> list:
        return [r for r in rows if r["benchmark_id"] != result_id(sid, r["test_id"])]

    def delete_session(self, c: str, sid: str) -> None:
        changes = [(k, lambda rows: [r for r in rows if r["session_id"] != sid]) for k in ("exercise_log", "climbs", "sessions")]
        if self._has_results(c):
            changes.append(("benchmarks", lambda rows: self._without_results(rows, sid)))
        self.update_many(changes, c)

    # ---------- project photos ----------

    def save_photo(self, c: str, project_id: str, filename: str, content: bytes) -> str:
        ext = Path(filename).suffix.lower()
        if ext not in (".jpg", ".jpeg", ".png", ".webp"):
            raise DataFileError("Photos must be JPG, PNG or WebP.")
        name = f"{project_id}-{uuid.uuid4().hex[:6]}{ext}"
        folder = self.photo_dir(c)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(content)
        return name

    def photo_dir(self, c: str) -> Path:
        return self.root / "climbers" / c / "photos"
