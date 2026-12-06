"""Explainable static review rules for Python."""
import ast
import io
import re
import tokenize
from dataclasses import dataclass, replace

from ..core.ast_parser import AdvancedASTParser, parse_source


@dataclass(frozen=True)
class CodeReviewFinding:
    rule_id: str
    category: str
    severity: str
    line_number: int
    message: str
    suggestion: str
    evidence: str = ""


@dataclass
class CodeReviewReport:
    findings: list[CodeReviewFinding]
    summary: dict


def _function_findings(function):
    name = function["qualified_name"]
    line = function["line_number"]
    length = function["length"]
    parameters = len(function["parameters"])
    complexity = function["complexity"]
    if length > 50:
        yield CodeReviewFinding("DES001", "FUNCTION_DESIGN", "MEDIUM", line,
                                f"{name} spans {length} lines", "Check for independent responsibilities.")
    if parameters > 5:
        yield CodeReviewFinding("DES002", "FUNCTION_DESIGN", "MEDIUM", line,
                                f"{name} has too many parameters ({parameters})",
                                "Check whether related inputs form a single object.")
    if complexity > 10:
        yield CodeReviewFinding("CC001", "COMPLEXITY", "MEDIUM", line,
                                f"{name} has cyclomatic complexity {complexity}",
                                "Review its branches and the tests covering them.")


def _node_findings(node):
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        mutable = (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)
        for default in [*node.args.defaults, *node.args.kw_defaults]:
            if isinstance(default, mutable):
                yield CodeReviewFinding("BUG001", "CORRECTNESS", "HIGH", default.lineno,
                                        f"Mutable default value in {node.name}",
                                        "Use a sentinel and create a fresh value inside the function.")
    elif isinstance(node, ast.Dict):
        seen = set()
        for key in node.keys:
            if isinstance(key, ast.Constant):
                if key.value in seen:
                    yield CodeReviewFinding("BUG002", "CORRECTNESS", "HIGH", key.lineno,
                                            f"Repeated dictionary key {key.value!r}",
                                            "Check which value should be retained.")
                seen.add(key.value)
    elif isinstance(node, ast.ExceptHandler):
        if node.type is None:
            yield CodeReviewFinding("EXC001", "ERROR_HANDLING", "MEDIUM", node.lineno,
                                    "Bare except clause", "Catch the expected exception types.")
        elif isinstance(node.type, ast.Name) and node.type.id in {"Exception", "BaseException"}:
            if not any(isinstance(statement, ast.Raise) for statement in node.body):
                yield CodeReviewFinding("EXC002", "ERROR_HANDLING", "MEDIUM", node.lineno,
                                        f"Handler catches {node.type.id}",
                                        "Check which exceptions this handler can recover from.")
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id in {"eval", "exec"}:
            yield CodeReviewFinding("SEC001", "SECURITY", "HIGH", node.lineno,
                                    f"Direct call named {node.func.id}",
                                    "Verify the binding and origin of the input.")
        elif node.func.id == "print":
            yield CodeReviewFinding("LOG001", "OUTPUT", "LOW", node.lineno,
                                    "print() statement detected", "Confirm that console output is intended.")


def _line_findings(lines):
    for number, line in enumerate(lines, 1):
        if len(line) > 100:
            yield CodeReviewFinding("STYLE001", "STYLE", "LOW", number,
                                    f"Line spans {len(line)} characters",
                                    "Consider wrapping the line for readability.")
    for token in tokenize.generate_tokens(io.StringIO("\n".join(lines)).readline):
        if token.type == tokenize.COMMENT and re.search(r"\b(?:TODO|FIXME)\b", token.string, re.I):
            yield CodeReviewFinding("TODO001", "MAINTAINABILITY", "LOW", token.start[0],
                                    "Unresolved TODO or FIXME comment", "Check whether this work is tracked.")


def _report(findings):
    counts = dict.fromkeys(("CRITICAL", "HIGH", "MEDIUM", "LOW"), 0)
    rank = {severity: index for index, severity in enumerate(counts)}
    findings.sort(key=lambda f: (rank[f.severity], f.line_number, f.rule_id))
    for finding in findings:
        counts[finding.severity] += 1
    return CodeReviewReport(findings, {"total_findings": len(findings), "severity_breakdown": counts})


class CodeReviewer:
    def review_code(self, source_code, file_path="<input>"):
        try:
            tree = parse_source(source_code, file_path)
        except (SyntaxError, ValueError, RecursionError) as exc:
            category = "SYNTAX" if isinstance(exc, SyntaxError) else "PARSE"
            return _report([CodeReviewFinding("PY001", category, "CRITICAL",
                                              getattr(exc, "lineno", None) or 1,
                                              str(exc), "Check the input and scan again.")])
        return self.review_tree(tree, AdvancedASTParser().analyze_tree(tree), source_code)

    def review_tree(self, tree, structure, source):
        findings = []
        for function in structure.functions:
            findings.extend(_function_findings(function))
        for node in ast.walk(tree):
            findings.extend(_node_findings(node))
        lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        findings.extend(_line_findings(lines))
        return _report([replace(f, evidence=lines[f.line_number - 1].rstrip()[:240]) for f in findings])


# Existing integrations use this name.
AICodeReviewer = CodeReviewer
