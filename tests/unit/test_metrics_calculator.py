"""
Unit tests for AdvancedMetricsCalculator
"""
import pytest
import ast
from pyqualescan.core.metrics_calculator import AdvancedMetricsCalculator, QualityMetrics
from pyqualescan.core.ast_parser import AdvancedASTParser


class TestAdvancedMetricsCalculator:
    """Test suite for AdvancedMetricsCalculator"""

    @pytest.fixture
    def calculator(self):
        return AdvancedMetricsCalculator()

    @pytest.fixture
    def ast_parser(self):
        return AdvancedASTParser()

    @pytest.fixture
    def sample_code(self):
        return '''
def calculate_sum(a, b):
    """Simple function to calculate sum"""
    return a + b

class Calculator:
    """A simple calculator class"""

    def __init__(self):
        self.result = 0

    def add(self, x, y):
        """Add two numbers"""
        if x > 0 and y > 0:
            self.result = x + y
        else:
            self.result = 0
        return self.result

    def multiply(self, x, y):
        """Multiply two numbers"""
        result = 1
        for i in range(y):
            result *= x
        return result
'''

    def test_calculate_comprehensive_metrics(self, calculator, ast_parser, sample_code):
        """Test comprehensive metrics calculation"""
        metrics = calculator.calculate_comprehensive_metrics(ast_parser, sample_code)

        assert isinstance(metrics, QualityMetrics)
        assert 0 <= metrics.maintainability_index <= 100
        assert isinstance(metrics.cyclomatic_complexity, dict)
        assert isinstance(metrics.halstead_metrics, dict)
        from radon.metrics import mi_visit
        assert metrics.maintainability_index == pytest.approx(mi_visit(sample_code, multi=True))
        assert metrics.source_lines > 0

    def test_cyclomatic_complexity(self, calculator, ast_parser, sample_code):
        """Test cyclomatic complexity calculation"""
        metrics = calculator.calculate_comprehensive_metrics(ast_parser, sample_code)

        # Should have complexities for all functions
        assert 'calculate_sum' in metrics.cyclomatic_complexity
        assert 'Calculator.add' in metrics.cyclomatic_complexity
        assert 'Calculator.multiply' in metrics.cyclomatic_complexity

        # calculate_sum should have complexity 1 (simple return)
        assert metrics.cyclomatic_complexity['calculate_sum'] == 1

        # add should have complexity > 1 due to if/else
        assert metrics.cyclomatic_complexity['Calculator.add'] > 1

    def test_maintainability_index(self, calculator, ast_parser, sample_code):
        """Test maintainability index calculation"""
        metrics = calculator.calculate_comprehensive_metrics(ast_parser, sample_code)

        # Maintainability index should be reasonable for simple code
        assert 50 <= metrics.maintainability_index <= 100

    def test_halstead_metrics(self, calculator, ast_parser, sample_code):
        """Test Halstead metrics calculation"""
        metrics = calculator.calculate_comprehensive_metrics(ast_parser, sample_code)

        halstead = metrics.halstead_metrics
        assert 'vocabulary' in halstead
        assert 'volume' in halstead
        assert 'difficulty' in halstead
        assert 'effort' in halstead
        assert 'length' in halstead

        # Basic sanity checks
        assert halstead['vocabulary'] > 0
        assert halstead['volume'] >= 0


class TestAICodeReviewer:
    """Test suite for AICodeReviewer"""

    @pytest.fixture
    def reviewer(self):
        from pyqualescan.ai.code_reviewer import AICodeReviewer
        return AICodeReviewer()

    def test_review_simple_code(self, reviewer):
        """Test code review on simple, clean code"""
        clean_code = '''
def hello_world():
    """Simple hello world function"""
    return "Hello, World!"

class Greeter:
    def greet(self, name):
        return f"Hello, {name}"
'''

        report = reviewer.review_code(clean_code)

        assert report.findings == []
        assert report.summary["total_findings"] == 0
        assert isinstance(report.summary, dict)

    def test_review_code_with_issues(self, reviewer):
        """Test code review on code with known issues"""
        problematic_code = '''
def very_long_function(x, y, z, a, b, c, d, e, f, g, h, i, j, k):
    # This function has too many parameters
    result = 0
    if x > 0:
        if y > 0:
            if z > 0:
                if a > 0:
                    if b > 0:
                        result = x + y + z + a + b + c + d + e + f + g + h + i + j + k
    return result

def uses_print():
    print("This should use logging")
    return 42
'''

        report = reviewer.review_code(problematic_code)

        # Should find at least some issues
        assert len(report.findings) > 0

        # Check that specific issues are detected
        finding_messages = [f.message for f in report.findings]
        assert any("too many parameters" in msg.lower() for msg in finding_messages)
        assert any("print() statement" in msg for msg in finding_messages)

    def test_review_syntax_error(self, reviewer):
        """Test code review handles syntax errors gracefully"""
        broken_code = '''
def broken_function(
    return 42  # Missing colon and bad syntax
'''

        report = reviewer.review_code(broken_code)

        # Should have at least one finding about syntax error
        assert len(report.findings) > 0
        assert any(f.category == "SYNTAX" for f in report.findings)
        assert report.summary["severity_breakdown"]["CRITICAL"] == 1
