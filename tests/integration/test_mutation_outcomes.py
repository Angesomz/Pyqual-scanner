import pytest

from pyqualescan.testing.mutation_engine import MutationTestingEngine


def test_known_kills_and_survivor():
    result = MutationTestingEngine().run_mutation_testing(
        "def add(a,b): return a+b", "def test_add(): assert add(2,2) == 4"
    )
    assert result.status == "complete"
    assert (result.total_mutants, result.killed_mutants, result.survived_mutants) == (3, 2, 1)
    assert result.mutation_score == pytest.approx(200 / 3)


@pytest.mark.parametrize("tests, outcome", [
    ("def test_wrong(): assert False", "failed"),
    ("# no tests", "no_tests"),
    ("import pytest\n@pytest.mark.skip\ndef test_skip(): pass", "no_tests"),
    ("def test_missing(missing_fixture): pass", "test_error"),
])
def test_rejects_unsuitable_baselines(tests, outcome):
    result = MutationTestingEngine().run_mutation_testing("x = 1", tests)
    assert result.status == "baseline_failed"
    assert result.baseline["outcome"] == outcome
    assert result.mutation_score is None
    assert not result.detailed_results


def test_timeout_has_no_score():
    result = MutationTestingEngine(timeout=0.1).run_mutation_testing(
        "def f(): pass", "def test_wait():\n import time\n time.sleep(2)"
    )
    assert result.baseline["outcome"] == "timeout"
    assert result.mutation_score is None


def test_incomplete_trial_retains_details_and_has_no_score():
    tests = """import pytest
from subject import add
@pytest.fixture
def value():
    assert add(1, 1) == 2
    return 1
def test_value(value):
    assert value == 1
"""
    result = MutationTestingEngine().run_mutation_testing("def add(a,b): return a+b", tests, 1)
    assert result.status == "incomplete"
    assert result.mutation_score is None
    assert [trial["outcome"] for trial in result.detailed_results] == ["test_error"]
    assert result.killed_mutants == result.survived_mutants == 0


def test_no_mutants_is_distinct_from_zero_score():
    result = MutationTestingEngine().run_mutation_testing("pass", "def test_ok(): assert True")
    assert result.status == "no_mutants"
    assert result.mutation_score is None
