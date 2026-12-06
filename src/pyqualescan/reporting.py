"""Export static scan reports in SARIF 2.1.0 format."""
from pathlib import Path
from urllib.parse import quote

from .analysis import AnalysisReport


def _location(path: str, line: int | None) -> dict:
    absolute = Path(path).absolute()
    if absolute.is_relative_to(Path.cwd()):
        uri = quote(absolute.relative_to(Path.cwd()).as_posix())
    else:
        uri = absolute.as_uri()
    physical = {"artifactLocation": {"uri": uri}}
    if line:
        physical["region"] = {"startLine": line}
    return {"physicalLocation": physical}


def sarif_report(reports: list[AnalysisReport]) -> dict:
    levels = {"LOW": "note", "MEDIUM": "warning", "HIGH": "error", "CRITICAL": "error"}
    rules = {}
    results = []
    notifications = []
    for report in reports:
        if report.diagnostic:
            diagnostic = report.diagnostic
            notifications.append({
                "level": "error",
                "message": {"text": diagnostic.message},
                "locations": [_location(report.path, diagnostic.line)],
            })
            continue
        for finding in report.review.findings:
            rules.setdefault(finding.rule_id, {
                "id": finding.rule_id,
                "shortDescription": {"text": finding.suggestion},
                "properties": {"tags": [finding.category.lower()]},
            })
            results.append({
                "ruleId": finding.rule_id,
                "level": levels[finding.severity],
                "message": {"text": finding.message},
                "locations": [_location(report.path, finding.line_number)],
            })
    return {
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {"name": "PyQualScan", "rules": list(rules.values())}},
            "results": results,
            "invocations": [{"executionSuccessful": not notifications,
                             "toolExecutionNotifications": notifications}],
        }],
    }
