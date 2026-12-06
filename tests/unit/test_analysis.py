import ast
from pathlib import Path

import pytest

from pyqualescan.analysis import analyze_bytes, analyze_source
from pyqualescan.cli import main
from pyqualescan.core.ast_parser import AdvancedASTParser
from pyqualescan.testing.mutant_generator import AdvancedMutantGenerator


def test_results_belong_to_one_input():
    parser = AdvancedASTParser()
    previous = parser.analyze_tree(ast.parse("def a(): pass"))
    current = parser.analyze_tree(ast.parse("def b(): pass"))
    assert list(previous.complexity) == ["a"]
    assert list(current.complexity) == ["b"]


def test_sarif_marks_partial_scans_and_preserves_locations(tmp_path, monkeypatch, capsys):
    import json

    monkeypatch.chdir(tmp_path)
    Path("good file.py").write_text("def f(a=[]): pass\ndef g(b=[]): pass")
    Path("bad.py").write_text("def broken(:")
    assert main(["scan", ".", "--sarif"]) == 2
    run = json.loads(capsys.readouterr().out)["runs"][0]
    assert [r["id"] for r in run["tool"]["driver"]["rules"]] == ["BUG001"]
    assert [r["level"] for r in run["results"]] == ["error", "error"]
    loc = run["results"][1]["locations"][0]["physicalLocation"]
    assert loc == {"artifactLocation": {"uri": "good%20file.py"}, "region": {"startLine": 2}}
    invocation = run["invocations"][0]
    assert not invocation["executionSuccessful"]
    assert len(invocation["toolExecutionNotifications"]) == 1


def test_file_decoding_and_invalid_inputs():
    assert analyze_bytes(b"# coding: latin-1\ns = '\xe9'", "example.py").status == "complete"
    assert analyze_bytes(b"\xff", "example.py").status == "error"
    result = analyze_source("return 1")
    assert result.diagnostic.line == 1
    assert result.metrics is None


def test_static_analysis_never_runs_source(tmp_path):
    marker = tmp_path / "marker"
    source = f"from pathlib import Path\nPath({str(marker)!r}).touch()\n"
    assert analyze_source(source).status == "complete"
    assert not marker.exists()


def test_evidence_based_rules():
    source = "# annotation\n" * 110 + "import json\njson.loads('{}')\ns = 'print(123)'"
    assert analyze_source(source).review.findings == []
    result = analyze_source("def f(x=[]):\n    return {1: x, True: x}")
    assert [(f.rule_id, f.line_number) for f in result.review.findings] == [("BUG001", 1), ("BUG002", 2)]


def test_same_named_methods_and_closures():
    source = "class A:\n def go(self): pass\nclass B:\n def go(self):\n  def run(x): return x"
    assert list(analyze_source(source).structure.complexity) == ["A.go", "B.go", "B.go.run"]


def test_comments_strings_and_broad_handlers_have_distinct_rules():
    source = 'try:\r    value = "TODO"\rexcept Exception:\r    pass  # FIXME'
    result = analyze_source(source)
    assert [(f.rule_id, f.line_number) for f in result.review.findings] == [
        ("EXC002", 3), ("TODO001", 4)
    ]


def test_cli_processes_good_and_bad_files(tmp_path, capsys):
    import json
    (tmp_path / "good.py").write_text("def f(a=[]): pass")
    assert main(["scan", str(tmp_path), "--fail-on", "HIGH"]) == 1
    capsys.readouterr()
    (tmp_path / "bad.py").write_text("if:")
    assert main(["scan", str(tmp_path), "--json"]) == 2
    reports = json.loads(capsys.readouterr().out)
    assert [r["status"] for r in reports] == ["error", "complete"]


def test_mutants_change_one_site_and_are_repeatable():
    src = "def f(a,b):\n return a+b+b"
    generator = AdvancedMutantGenerator()
    mutants = generator.generate_mutants(src)
    signatures = {ast.dump(ast.parse(m.mutated_code)) for m in mutants}
    assert len(mutants) == len(signatures) == 5
    assert ast.dump(ast.parse(src)) not in signatures
    assert generator.generate_mutants(src, 2) == mutants[:2]
    assert {ast.unparse(ast.parse(m.mutated_code).body[0].body[0]) for m in mutants} == {
        "return a - b + b", "return a + b - b", "return a * b + b", "return (a + b) * b", "pass"
    }
