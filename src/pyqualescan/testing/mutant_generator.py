"""Generate deterministic single-site mutations for trusted local tests."""
import ast
from dataclasses import dataclass


@dataclass
class Mutant:
    id: str
    original_code: str
    mutated_code: str
    mutation_type: str
    line_number: int
    description: str
    killed: bool = False
    equivalent: bool = False


OPERATORS = {
    ast.Add: (ast.Sub, ast.Mult), ast.Sub: (ast.Add, ast.Mult),
    ast.Mult: (ast.Add, ast.Sub, ast.Div), ast.Div: (ast.Mult, ast.FloorDiv),
    ast.FloorDiv: (ast.Div, ast.Mult), ast.And: (ast.Or,), ast.Or: (ast.And,),
    ast.Eq: (ast.NotEq, ast.Lt, ast.Gt), ast.NotEq: (ast.Eq, ast.LtE, ast.GtE),
    ast.Lt: (ast.Gt, ast.LtE, ast.Eq), ast.Gt: (ast.Lt, ast.GtE, ast.Eq),
    ast.LtE: (ast.GtE, ast.Lt, ast.Eq), ast.GtE: (ast.LtE, ast.Gt, ast.Eq),
    ast.Is: (ast.IsNot, ast.Eq), ast.IsNot: (ast.Is, ast.NotEq),
    ast.In: (ast.NotIn,), ast.NotIn: (ast.In,),
}
ATTRIBUTES = {"append": "extend", "add": "update", "read": "readline", "write": "writelines",
              "length": "size", "width": "height", "x": "y"}


def _alternatives(owner, field, value):
    for replacement in OPERATORS.get(type(value), ()):
        if isinstance(owner, ast.Compare):
            kind = "Comparison Operator"
        elif isinstance(owner, ast.BoolOp):
            kind = "Logical Operator"
        else:
            kind = "Arithmetic Operator"
        yield replacement(), kind, owner.lineno
    if isinstance(value, (ast.Return, ast.Assign, ast.AugAssign)):
        yield ast.Pass(), "Statement Deletion", value.lineno
    if isinstance(owner, ast.If) and field == "test":
        for constant in (True, False):
            yield ast.Constant(constant), "Condition Mutation", owner.lineno
    if isinstance(owner, ast.Attribute) and field == "attr" and value in ATTRIBUTES:
        yield ATTRIBUTES[value], "Attribute Mutation", owner.lineno


class AdvancedMutantGenerator:
    def generate_mutants(self, source_code, max_mutants=50):
        if max_mutants < 0:
            raise ValueError("max_mutants must be nonnegative")
        tree = ast.parse(source_code)
        seen = {ast.dump(tree)}
        mutants = []
        for owner in ast.walk(tree):
            for field, value in ast.iter_fields(owner):
                items = value if isinstance(value, list) else [value]
                for index, original in enumerate(items):
                    for replacement, kind, line in _alternatives(owner, field, original):
                        if len(mutants) >= max_mutants:
                            return mutants
                        if isinstance(original, ast.AST):
                            ast.copy_location(replacement, original)
                        if isinstance(value, list):
                            value[index] = replacement
                        else:
                            setattr(owner, field, replacement)
                        try:
                            signature = ast.dump(tree)
                            if signature in seen:
                                continue
                            mutated = ast.unparse(tree)
                            try:
                                compile(mutated, "<mutant>", "exec", dont_inherit=True)
                            except SyntaxError:
                                # For example, deleting the only binding of a nonlocal.
                                continue
                            seen.add(signature)
                            mutants.append(Mutant(f"mutant_{len(mutants)+1}", source_code,
                                mutated, kind, line, f"{kind} on line {line}"))
                        finally:
                            if isinstance(value, list):
                                value[index] = original
                            else:
                                setattr(owner, field, original)
        return mutants
