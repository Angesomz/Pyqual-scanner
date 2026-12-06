"""Scope-aware structural analysis of Python source."""
import ast
import tokenize
from dataclasses import dataclass, field
from pathlib import Path

from radon.visitors import ComplexityVisitor


def parse_source(source, filename="<input>"):
    tree = ast.parse(source, filename=filename)
    # Bound recursive compiler and visitor calls for deeply nested expressions.
    pending = [(tree, 0)]
    while pending:
        node, depth = pending.pop()
        if depth > 150:
            raise ValueError("AST nesting exceeds 150 levels")
        pending.extend((child, depth + 1) for child in ast.iter_child_nodes(node))
    # Validate compiler-only errors such as return outside a function.
    compile(tree, filename, "exec", dont_inherit=True)
    return tree


@dataclass
class CodeStructure:
    classes: list = field(default_factory=list)
    functions: list = field(default_factory=list)
    imports: list = field(default_factory=list)
    complexity: dict = field(default_factory=dict)


class _Symbols(ast.NodeVisitor):
    def __init__(self):
        self.result = CodeStructure()
        self.scope = []

    def _name(self, node):
        return ".".join([*self.scope, node.name])

    def _visit_scope(self, node):
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    def visit_ClassDef(self, node):
        methods = [item for item in node.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))]
        self.result.classes.append(dict(name=node.name, qualified_name=self._name(node),
            line_number=node.lineno, end_line=node.end_lineno, methods=len(methods),
            base_classes=[ast.unparse(base) for base in node.bases], docstring=ast.get_docstring(node)))
        self._visit_scope(node)

    def visit_FunctionDef(self, node):
        name = self._name(node)
        params = [*node.args.posonlyargs, *node.args.args]
        if node.args.vararg:
            params.append(node.args.vararg)
        params.extend(node.args.kwonlyargs)
        if node.args.kwarg:
            params.append(node.args.kwarg)
        complexity = ComplexityVisitor.from_ast(node).functions[0].complexity
        key = name if name not in self.result.complexity else f"{name}@{node.lineno}"
        self.result.complexity[key] = complexity
        self.result.functions.append(dict(name=node.name, qualified_name=name,
            line_number=node.lineno, end_line=node.end_lineno, length=node.end_lineno-node.lineno+1,
            parameters=[arg.arg for arg in params], returns=node.returns is not None,
            docstring=ast.get_docstring(node), complexity=complexity,
            is_async=isinstance(node, ast.AsyncFunctionDef)))
        self._visit_scope(node)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Import(self, node):
        self.result.imports.append(dict(type="import", modules=[a.name for a in node.names],
                                        line_number=node.lineno))

    def visit_ImportFrom(self, node):
        self.result.imports.append(dict(type="import_from", module=node.module, level=node.level,
                                        imports=[a.name for a in node.names], line_number=node.lineno))


class AdvancedASTParser:
    def analyze_tree(self, tree):
        symbols = _Symbols()
        symbols.visit(tree)
        return symbols.result

    def analyze_file(self, file_path: Path) -> CodeStructure:
        with tokenize.open(file_path) as source:
            return self.analyze_tree(parse_source(source.read(), str(file_path)))
