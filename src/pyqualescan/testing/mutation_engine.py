"""Run pytest on explicitly trusted local snippets in fresh working directories."""
import io
import os
import subprocess
import sys
import tempfile
import time
import tokenize
from dataclasses import asdict, dataclass, field
from pathlib import Path
from xml.etree import ElementTree

from .mutant_generator import AdvancedMutantGenerator


@dataclass
class MutationTestResult:
    status: str = "not_run"
    total_mutants: int = 0
    killed_mutants: int = 0
    survived_mutants: int = 0
    mutation_score: float | None = None
    test_duration: float = 0
    mutants_by_type: dict = field(default_factory=dict)
    detailed_results: list = field(default_factory=list)
    baseline: dict = field(default_factory=dict)


def _write_python(path, source):
    encoding, _ = tokenize.detect_encoding(io.BytesIO(source.encode("utf-8")).readline)
    path.write_bytes(source.encode(encoding))


def _pytest_run(source, tests, timeout):
    try:
        return _run_in_directory(source, tests, timeout)
    except (OSError, SyntaxError, UnicodeError, LookupError) as exc:
        return {"outcome": "runner_error", "message": str(exc)}


def _run_in_directory(source, tests, timeout):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _write_python(root / "subject.py", source)
        _write_python(root / "checks.py", tests)
        # Load checks in their own module. Existing snippet tests can reference
        # source names directly, and new tests may explicitly import subject.
        (root / "test_subject.py").write_text(
            "import runpy as _runpy\n"
            "import subject as _subject\n"
            "_initial = {k: v for k, v in vars(_subject).items() if not k.startswith('__')}\n"
            "_checks = _runpy.run_path('checks.py', init_globals=_initial, run_name=__name__)\n"
            "globals().update({k: v for k, v in _checks.items() if not k.startswith('__') "
            "and (k not in _initial or _initial[k] is not v)})\n",
            encoding="utf-8",
        )
        env = os.environ.copy()
        env.pop("PYTEST_ADDOPTS", None)
        env.pop("PYTEST_PLUGINS", None)
        env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-m", "pytest", "--import-mode=prepend", "-q",
                 "-p", "no:cacheprovider", "--junitxml=result.xml", "test_subject.py"],
                cwd=root, env=env, capture_output=True, text=True, errors="replace", timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return {"outcome": "timeout", "message": f"Exceeded {timeout} seconds"}
        detail = {"return_code": proc.returncode, "message": (proc.stdout + proc.stderr)[-4000:]}
        if proc.returncode not in (0, 1):
            return dict(detail, outcome="no_tests" if proc.returncode == 5 else "runner_error")
        try:
            cases = ElementTree.parse(root / "result.xml").findall(".//testcase")
        except (OSError, ElementTree.ParseError) as exc:
            return dict(detail, outcome="runner_error", message=str(exc))
        executed = sorted((c.get("classname"), c.get("name")) for c in cases if c.find("skipped") is None)
        if any(c.find("error") is not None for c in cases):
            outcome = "test_error"
        elif not executed:
            outcome = "no_tests"
        elif proc.returncode == 1 and any(c.find("failure") is not None for c in cases):
            outcome = "failed"
        elif proc.returncode == 0 and all(c.find("failure") is None for c in cases):
            outcome = "passed"
        else:
            outcome = "runner_error"
        return dict(detail, outcome=outcome, cases=executed)


class MutationTestingEngine:
    def __init__(self, test_command="pytest", timeout=30):
        if test_command != "pytest" or timeout <= 0:
            raise ValueError("A positive timeout and the pytest runner are required")
        self.timeout = timeout
        self.results = MutationTestResult()

    def run_mutation_testing(self, source_code, test_code, max_mutants=20):
        start = time.monotonic()
        result = MutationTestResult()
        self.results = result
        try:
            baseline = _pytest_run(source_code, test_code, self.timeout)
            result.baseline = baseline
            if baseline["outcome"] != "passed":
                result.status = "baseline_failed"
                return result
            mutants = AdvancedMutantGenerator().generate_mutants(source_code, max_mutants)
            result.total_mutants = len(mutants)
            for mutant in mutants:
                trial = _pytest_run(mutant.mutated_code, test_code, self.timeout)
                outcome = trial["outcome"]
                if outcome in ("passed", "failed"):
                    if trial["cases"] != baseline["cases"]:
                        outcome = "suite_changed"
                    else:
                        outcome = "killed" if outcome == "failed" else "survived"
                trial.update(outcome=outcome, mutant_id=mutant.id, mutation_type=mutant.mutation_type,
                             line_number=mutant.line_number)
                result.detailed_results.append(trial)
                stats = result.mutants_by_type.setdefault(mutant.mutation_type, {"total": 0, "killed": 0})
                stats["total"] += 1
                stats["killed"] += outcome == "killed"
                result.killed_mutants += outcome == "killed"
                result.survived_mutants += outcome == "survived"
            result.status = "no_mutants"
            if mutants:
                result.status = "incomplete"
                if result.killed_mutants + result.survived_mutants == len(mutants):
                    result.status = "complete"
                    result.mutation_score = 100 * result.killed_mutants / len(mutants)
            return result
        finally:
            result.test_duration = time.monotonic() - start

    def generate_report(self):
        return asdict(self.results)
