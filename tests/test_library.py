import re

import pytest

from coach import metrics, schema
from coach.store import ROOT, TEMPLATES


def rows(key, name):
    out, issues = schema.parse_csv(schema.SPECS[key], (TEMPLATES / name).read_text(encoding="utf-8"), name)
    assert not issues, issues
    return out


EXERCISES = {e["exercise_id"]: e for e in rows("exercises", "exercises.csv")}
TESTS = {t["test_id"]: t for t in rows("benchmark_tests", "benchmark_tests.csv")}
GUIDE = (ROOT / "docs" / "TRAINING_GUIDE.md").read_text(encoding="utf-8")


def test_guide_only_names_existing_exercises():
    named = {n for n in re.findall(r"`([a-z0-9-]+)`", GUIDE)}
    assert len(named) > 50
    assert named <= set(EXERCISES), named - set(EXERCISES)


def test_every_test_has_an_exercise_and_the_reverse():
    covered = [t for e in EXERCISES for t in metrics.tests_in(e, TESTS)]
    assert sorted(covered) == sorted(TESTS)
    for e in EXERCISES.values():
        assert (e["category"] == "test") == bool(metrics.tests_in(e["exercise_id"], TESTS)), e["exercise_id"]


def test_a_test_exercise_shows_the_protocol_of_its_test():
    for e in EXERCISES.values():
        for t in metrics.tests_in(e["exercise_id"], TESTS):
            assert e["instructions"] == TESTS[t]["protocol"], t


@pytest.mark.parametrize("key", ["warmup", "long", "strength", "max", "repeaters", "endurance"])
def test_weights_and_tindeq_pickups_have_the_same_dose(key):
    a, b = EXERCISES["pickup-" + key], EXERCISES["tindeq-pickup" if key == "strength" else "tindeq-" + key]
    dose = lambda e: re.findall(r"\d+(?:-\d+)?(?:/10|%| mm| seconds| sets| minutes?)?", e["instructions"])
    assert dose(a) and sorted(dose(a)) == sorted(dose(b))
    assert [a[k] for k in ("category", "finger_load", "stresses")] == [b[k] for k in ("category", "finger_load", "stresses")]
    assert a["equipment"] == ["pickup_edge", "weights"] and b["equipment"] == ["pickup_edge", "tindeq"]


def test_maximal_finger_tests_say_who_should_not_do_them():
    for t in TESTS.values():
        if EXERCISES.get("test-" + re.sub("-(left|right)$", "", t["test_id"]), {}).get("finger_load") == "high" and t["test_id"] != "max-hang-20mm":
            assert "Not under 18" in t["protocol"], t["test_id"]
