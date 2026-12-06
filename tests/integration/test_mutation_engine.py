"""
Integration tests for Mutation Testing Engine
"""
import pytest
import tempfile
from pathlib import Path
from pyqualescan.testing.mutation_engine import MutationTestingEngine
from pyqualescan.testing.mutant_generator import AdvancedMutantGenerator


class TestMutationTestingEngine:
    """Integration tests for mutation testing"""

    @pytest.fixture
    def mutation_engine(self):
        return MutationTestingEngine()

    @pytest.fixture
    def sample_code_with_tests(self):
        """Sample code with corresponding tests"""
        source_code = '''
def add_numbers(a, b):
    """Add two numbers"""
    return a + b

def multiply_numbers(x, y):
    """Multiply two numbers"""
    result = 1
    for i in range(y):
        result *= x
    return result
'''
        test_code = '''
def test_add_numbers():
    assert add_numbers(2, 3) == 5
    assert add_numbers(0, 0) == 0
    assert add_numbers(-1, 1) == 0

def test_multiply_numbers():
    assert multiply_numbers(2, 3) == 8
    assert multiply_numbers(5, 0) == 1
    assert multiply_numbers(3, 1) == 3
'''
        return source_code, test_code

    def test_mutation_testing_integration(self, mutation_engine, sample_code_with_tests):
        """Test complete mutation testing workflow"""
        source_code, test_code = sample_code_with_tests

        results = mutation_engine.run_mutation_testing(
            source_code, test_code, max_mutants=5
        )

        assert results.total_mutants > 0
        assert 0 <= results.mutation_score <= 100
        assert results.killed_mutants <= results.total_mutants
        assert isinstance(results.mutants_by_type, dict)

    def test_mutant_generation(self):
        """Test mutant generation"""
        generator = AdvancedMutantGenerator()

        source_code = '''
def example(x, y):
    if x > y:
        return x + y
    else:
        return x - y
'''
        mutants = generator.generate_mutants(source_code, max_mutants=10)

        assert len(mutants) > 0
        for mutant in mutants:
            assert mutant.id.startswith("mutant_")
            assert mutant.original_code == source_code
            assert mutant.mutated_code != source_code
            assert mutant.line_number > 0
