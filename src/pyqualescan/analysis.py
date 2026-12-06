"""Shared non-executing scan entry points."""
import io
import tokenize
from dataclasses import dataclass
from pathlib import Path

from .ai.code_reviewer import CodeReviewer, CodeReviewReport
from .core.ast_parser import AdvancedASTParser, CodeStructure, parse_source
from .core.metrics_calculator import AdvancedMetricsCalculator, QualityMetrics


@dataclass(frozen=True)
class Diagnostic:
    message: str
    line: int | None = None
    column: int | None = None


@dataclass
class AnalysisReport:
    path: str
    status: str
    diagnostic: Diagnostic | None = None
    structure: CodeStructure | None = None
    metrics: QualityMetrics | None = None
    review: CodeReviewReport | None = None
    schema_version: int = 1


def analyze_source(source: str, path: str = "<input>") -> AnalysisReport:
    try:
        tree = parse_source(source, path)
        structure = AdvancedASTParser().analyze_tree(tree)
        metrics = AdvancedMetricsCalculator().measure(tree, source, structure)
        review = CodeReviewer().review_tree(tree, structure, source)
    except SyntaxError as exc:
        return AnalysisReport(path, "error", Diagnostic(exc.msg, exc.lineno, exc.offset))
    except (ValueError, RecursionError, UnicodeError, tokenize.TokenError) as exc:
        return AnalysisReport(path, "error", Diagnostic(str(exc)))
    return AnalysisReport(path, "complete", structure=structure, metrics=metrics, review=review)


def analyze_bytes(data: bytes, path: str) -> AnalysisReport:
    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
        source = data.decode(encoding)
    except (SyntaxError, UnicodeError, LookupError) as exc:
        return AnalysisReport(path, "error", Diagnostic(str(exc)))
    return analyze_source(source, path)


def analyze_file(path: Path) -> AnalysisReport:
    try:
        data = path.read_bytes()
    except OSError as exc:
        return AnalysisReport(str(path), "error", Diagnostic(str(exc)))
    return analyze_bytes(data, str(path))
