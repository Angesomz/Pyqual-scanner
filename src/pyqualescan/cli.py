"""Command line entry point."""
import argparse
import json
import os
from dataclasses import asdict
from pathlib import Path

from .analysis import AnalysisReport, Diagnostic, analyze_file
from .reporting import sarif_report


def scan_path(path):
    if not path.is_dir():
        yield analyze_file(path)
        return
    errors = []
    for root, dirs, files in os.walk(path, onerror=errors.append):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and
                         d not in {"__pycache__", "node_modules", "build", "dist"} and
                         not (Path(root) / d / "pyvenv.cfg").exists())
        for name in sorted(files):
            if name.endswith(".py"):
                yield analyze_file(Path(root) / name)
    for exc in errors:
        yield AnalysisReport(str(exc.filename), "error", Diagnostic(str(exc)))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pyqualescan")
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("scan", help="Analyze a Python file or directory")
    scan.add_argument("path", type=Path)
    output = scan.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Include metrics, structure, and diagnostics")
    output.add_argument("--sarif", action="store_true", help="Export findings for code-scanning tools")
    scan.add_argument("--fail-on", choices=["LOW", "MEDIUM", "HIGH"])
    mutate = commands.add_parser("mutate", help="Execute trusted local code and tests")
    mutate.add_argument("source", type=Path)
    mutate.add_argument("tests", type=Path)
    mutate.add_argument("--max-mutants", type=int, default=20)
    args = parser.parse_args(argv)
    if args.command == "mutate":
        import tokenize
        from .testing.mutation_engine import MutationTestingEngine

        if args.max_mutants < 1:
            parser.error("--max-mutants must be positive")
        try:
            with tokenize.open(args.source) as source, tokenize.open(args.tests) as tests:
                result = MutationTestingEngine().run_mutation_testing(source.read(), tests.read(), args.max_mutants)
        except (SyntaxError, UnicodeError, OSError) as exc:
            parser.exit(2, f"{exc}\n")
        print(json.dumps(asdict(result), indent=2))
        return 0 if result.status == "complete" else 2

    reports = list(scan_path(args.path))
    if not reports:
        reports.append(AnalysisReport(str(args.path), "error", Diagnostic("No Python files found")))
    if args.sarif:
        print(json.dumps(sarif_report(reports), indent=2))
    elif args.json:
        print(json.dumps([asdict(r) for r in reports], indent=2))
    else:
        for report in reports:
            if report.diagnostic:
                print(f"{report.path}:{report.diagnostic.line or '-'}  {report.diagnostic.message}")
            else:
                print(f"{report.path}  {report.metrics.source_lines} source lines, "
                      f"{len(report.review.findings)} findings")
                for finding in report.review.findings:
                    print(f"  {finding.line_number}  {finding.severity}  {finding.rule_id}  {finding.message}")
    if any(r.status != "complete" for r in reports):
        return 2
    severity = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}
    if args.fail_on and any(severity[f.severity] >= severity[args.fail_on]
                            for report in reports for f in report.review.findings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
