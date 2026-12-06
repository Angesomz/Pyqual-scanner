"""Streamlit interface for static analysis."""
import json
from dataclasses import asdict

import streamlit as st

from pyqualescan.analysis import analyze_bytes, analyze_source


EXAMPLE = """def add_tag(tag, tags=[]):
    tags.append(tag)
    return tags
"""


def clear_scan():
    for key in ("report", "severity_filter", "finding_page"):
        st.session_state.pop(key, None)


def scan_input():
    mode = st.radio("Source", ["Paste code", "Upload file", "Try example"],
                    horizontal=True, on_change=clear_scan)
    with st.form("scan"):
        if mode == "Upload file":
            upload = st.file_uploader("Python file", type=["py"], help="Maximum size: 1 MB")
        else:
            source = st.text_area("Python source", value=EXAMPLE if mode == "Try example" else "",
                                  key=f"editor_{mode}", height=200,
                                  placeholder="Paste a function or module here")
        if not st.form_submit_button("Analyze", type="primary"):
            return
    clear_scan()
    if mode == "Upload file":
        if upload is None:
            st.info("Choose a .py file to analyze.")
            return
        if upload.size <= 1_000_000:
            st.session_state.report = analyze_bytes(upload.getvalue(), upload.name)
            return
    elif not source.strip():
        st.info("Enter Python source or select Try example.")
        return
    elif len(source.encode("utf-8")) <= 1_000_000:
        name = "Example source" if mode == "Try example" else "Pasted source"
        st.session_state.report = analyze_source(source, name)
        return
    st.error("This input exceeds 1 MB. Use the CLI to scan a larger file.")


def show_findings(review):
    if not review.findings:
        st.success("No findings from the configured rules.")
        return
    breakdown = review.summary["severity_breakdown"]
    levels = ["All", *(level for level, count in breakdown.items() if count)]
    level = st.radio("Severity", levels, horizontal=True, key="severity_filter",
                     format_func=lambda value: f"{value} ({breakdown.get(value, len(review.findings))})",
                     on_change=lambda: st.session_state.pop("finding_page", None))
    findings = [f for f in review.findings if level == "All" or f.severity == level]
    pages = (len(findings) + 19) // 20
    page = st.selectbox("Page", range(1, pages + 1), key="finding_page") if pages > 1 else 1
    for index, finding in enumerate(findings[(page - 1) * 20:page * 20]):
        with st.expander(f"{finding.severity} · {finding.rule_id} · Line {finding.line_number}",
                         expanded=index == 0):
            st.text(finding.message)
            st.code(finding.evidence, language="python")
            st.write(finding.suggestion)


def show_report(report):
    st.divider()
    st.subheader(f"Scan results · {report.path}")
    if report.diagnostic:
        issue = report.diagnostic
        location = f"Line {issue.line}" if issue.line else "Input"
        if issue.column:
            location += f", column {issue.column}"
        st.error(f"{location}: {issue.message}")
    else:
        lines, functions, classes, issues = st.columns(4)
        lines.metric("Source lines", report.metrics.source_lines)
        functions.metric("Functions and methods", len(report.structure.functions))
        classes.metric("Classes", len(report.structure.classes))
        issues.metric("Findings", len(report.review.findings))
        findings, metrics = st.tabs(["Review findings", "Structure and metrics"])
        with findings:
            show_findings(report.review)
        with metrics:
            st.metric("Maintainability index", f"{report.metrics.maintainability_index:.1f} / 100")
            if report.structure.functions:
                st.markdown("**Function complexity**")
                for fn in sorted(report.structure.functions, key=lambda f: -f["complexity"])[:20]:
                    st.text(f"{fn['qualified_name']}  ·  line {fn['line_number']}  ·  complexity {fn['complexity']}")
                if len(report.structure.functions) > 20:
                    st.caption("Showing the 20 most complex functions. The JSON report includes every function.")
            with st.expander("Inspect complete metrics and structure"):
                st.json(asdict(report.metrics))
                st.json(asdict(report.structure))
    st.download_button("Download full report (.json)", json.dumps(asdict(report), indent=2),
                       "pyqualescan-report.json", "application/json")


def main():
    st.set_page_config(page_title="PyQualScan", page_icon="🔎", layout="centered")
    st.title("PyQualScan")
    st.caption("Review Python source for correctness, maintainability, and complexity.")
    scan_input()
    if "report" in st.session_state:
        show_report(st.session_state.report)


if __name__ == "__main__":
    main()
