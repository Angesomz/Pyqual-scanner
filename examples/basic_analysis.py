"""Run after installing the local package."""
from pyqualescan.analysis import analyze_source


def analyze_sample_code():
    report = analyze_source("def larger(a, b):\n    return a if a > b else b\n", "sample.py")
    print(report.path, report.status)
    print("Cyclomatic complexity", report.metrics.cyclomatic_complexity)
    print("Review findings", report.review.summary["total_findings"])


if __name__ == "__main__":
    analyze_sample_code()
