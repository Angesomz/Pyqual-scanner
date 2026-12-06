"""
Unit tests for Advanced AST Parser
"""
import pytest
from pathlib import Path
from pyqualescan.core.ast_parser import AdvancedASTParser, CodeStructure


class TestAdvancedASTParser:
    """Test suite for AdvancedASTParser"""

    @pytest.fixture
    def parser(self):
        return AdvancedASTParser()

    @pytest.fixture
    def sample_code_file(self, tmp_path):
        """Create a sample Python file for testing"""
        code = '''
"""Sample module for testing"""
import os
from typing import List, Dict

class SampleClass:
    """A sample class for testing"""

    def __init__(self, name: str):
        self.name = name

    def greet(self) -> str:
        return f"Hello, {self.name}"

def sample_function(param1: int, param2: str) -> bool:
    """A sample function"""
    if param1 > 10:
        return len(param2) > 5
    else:
        return False
'''
        file_path = tmp_path / "sample.py"
        file_path.write_text(code)
        return file_path

    def test_analyze_file_structure(self, parser, sample_code_file):
        """Test basic file structure analysis"""
        result = parser.analyze_file(sample_code_file)

        assert isinstance(result, CodeStructure)
        assert len(result.classes) == 1
        assert {f["qualified_name"] for f in result.functions} == {
            "SampleClass.__init__", "SampleClass.greet", "sample_function"
        }
        assert len(result.imports) == 2

    def test_class_analysis(self, parser, sample_code_file):
        """Test class analysis functionality"""
        result = parser.analyze_file(sample_code_file)
        sample_class = result.classes[0]

        assert sample_class['name'] == 'SampleClass'
        assert sample_class['methods'] == 2  # __init__ and greet
        assert 'docstring' in sample_class

    def test_function_analysis(self, parser, sample_code_file):
        """Test function analysis functionality"""
        result = parser.analyze_file(sample_code_file)
        functions = [f for f in result.functions if f['name'] == 'sample_function']

        assert len(functions) == 1
        func = functions[0]
        assert func['parameters'] == ['param1', 'param2']
        assert func['returns'] is True
        assert func['complexity'] > 0


class TestComplexityCalculation:
    """Test complexity calculation algorithms"""

    @pytest.fixture
    def parser(self):
        return AdvancedASTParser()

    def test_simple_function_complexity(self, parser):
        """Test complexity calculation for simple function"""
        import ast
        tree = ast.parse("async def choose(a, b):\n    return a and b")
        symbol = parser.analyze_tree(tree).functions[0]
        assert (symbol["complexity"], symbol["length"], symbol["is_async"]) == (2, 2, True)
