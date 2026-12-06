"""Quality measurements using Radon's metric definitions."""
from dataclasses import dataclass

from radon.metrics import h_visit_ast, mi_compute
from radon.raw import analyze
from radon.visitors import ComplexityVisitor

from .ast_parser import AdvancedASTParser, parse_source


@dataclass
class QualityMetrics:
    maintainability_index: float
    cyclomatic_complexity: dict
    halstead_metrics: dict
    source_lines: int
    logical_lines: int


class AdvancedMetricsCalculator:
    def measure(self, tree, source, structure):
        raw = analyze(source)
        halstead = h_visit_ast(tree).total
        total_complexity = ComplexityVisitor.from_ast(tree).total_complexity
        comments = 100 * (raw.comments + raw.multi) / raw.sloc if raw.sloc else 0
        return QualityMetrics(
            mi_compute(halstead.volume, total_complexity, raw.lloc, comments),
            dict(structure.complexity),
            {key: getattr(halstead, key) for key in ("vocabulary", "length", "volume", "difficulty", "effort")},
            raw.sloc, raw.lloc,
        )

    def calculate_comprehensive_metrics(self, ast_parser, source_code):
        tree = parse_source(source_code)
        structure = (ast_parser or AdvancedASTParser()).analyze_tree(tree)
        return self.measure(tree, source_code, structure)
