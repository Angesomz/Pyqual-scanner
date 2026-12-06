# PyQualScan

[![Quality checks](https://github.com/Angesomz/Pyqual-scanner/actions/workflows/ci.yml/badge.svg)](https://github.com/Angesomz/Pyqual-scanner/actions/workflows/ci.yml)

Scan Python code for correctness issues, inspect complexity by function, and see the source line behind each finding. Use the browser for a single snippet or the CLI for an entire repository.

[Quick start](#quick-start) · [Try a finding](#try-a-finding) · [CLI and reports](#cli-and-reports) · [Mutation testing](#mutation-testing) · [Project guide](#project-guide)

## Quick start

Clone the repository and use Python 3.10 or later. Expand the setup for your shell.

```sh
git clone https://github.com/Angesomz/Pyqual-scanner.git
cd Pyqual-scanner
```

<details open>
<summary><strong>Windows · PowerShell</strong></summary>

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dashboard,mutation]"
.\.venv\Scripts\python -m streamlit run run_dashboard.py --server.address 127.0.0.1
```

If this checkout already has its configured `.venv`, run just the last command. Open the local URL printed by Streamlit. Press **Ctrl+C** in that terminal to stop it.

</details>

<details>
<summary><strong>Linux or macOS · shell</strong></summary>

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dashboard,mutation]"
python -m streamlit run run_dashboard.py --server.address 127.0.0.1
```

</details>

For a CLI-only installation, use `python -m pip install -e .` inside your environment. On Windows, the CLI below is available as `.\.venv\Scripts\pyqualescan.exe` without activating the environment.

## Try a finding

Select **Try example** in the dashboard, then **Analyze**. The editor opens with the function below. Predict what happens when two callers omit the second argument.

```python
def add_tag(tag, tags=[]):
    tags.append(tag)
    return tags
```

<details>
<summary><strong>Reveal the finding and a fix</strong></summary>

**HIGH · BUG001 · line 1.** Python creates the default list when the function is defined. Both callers append to the same list. Create a new list when the caller omits the argument.

```python
def add_tag(tag, tags=None):
    if tags is None:
        tags = []
    tags.append(tag)
    return tags
```

Replace the example in the editor and select **Analyze** again. The mutable-default finding disappears. For larger scans, filter the **Review findings** tab by severity, inspect **Structure and metrics**, or download the complete JSON report.

</details>

## CLI and reports

Run these commands in your activated environment.

| Task | Command |
| --- | --- |
| Scan a repository | `pyqualescan scan .` |
| Review one file | `pyqualescan scan examples/basic_analysis.py` |
| Fail CI on high-severity findings | `pyqualescan scan src --fail-on HIGH` |
| Export structure, metrics, findings, and diagnostics | `pyqualescan scan src --json` |
| Export locations and findings for code-scanning tools | `pyqualescan scan src --sarif` |

To save a SARIF file in PowerShell, use `pyqualescan scan src --sarif | Set-Content -Encoding utf8 scan.sarif`. In Bash, use `pyqualescan scan src --sarif > scan.sarif`. Run from the repository root to produce repository-relative source locations. Export is local.

<details>
<summary><strong>How should I interpret a scan?</strong></summary>

- **Exit 0** means all files were analyzed and no configured threshold was reached. Without a threshold a successful scan can contain findings.
- **Exit 1** means a finding met the selected severity threshold.
- **Exit 2** means at least one input could not be analyzed. Inspect the diagnostic before treating a scan as clean.
- Structural counts include async functions, methods, and nested functions. Radon supplies cyclomatic complexity, Halstead metrics, and the maintainability index.
- Review rules flag patterns including repeated literal keys, mutable defaults, broad exception handlers, complex functions, and direct calls named `eval` or `exec`. Findings identify the rule, severity, line, evidence, and suggested review action. These checks are deterministic.

</details>

## Mutation testing

```sh
pyqualescan mutate calculator.py test_calculator.py --max-mutants 20
```

This command **executes trusted local source and pytest tests under your account**. In the test file, import the source module as `subject`. The dashboard performs static analysis only.

<details>
<summary><strong>What does the mutation score mean?</strong></summary>

The runner first checks that the unmodified program executes at least one passing test. It then runs single-site mutations in fresh temporary directories. A killed mutant causes a test failure. A survivor passes the same tests. A completed score is the percentage of generated mutants killed. Timeouts, changed test sets, runner errors, and missing mutants leave the score unavailable. A surviving edit can be behaviorally equivalent.

</details>

## Project guide

| Component | Responsibility |
| --- | --- |
| [Scan API](src/pyqualescan/analysis.py) | Shared entry point for text, bytes, and file scans |
| [Parser and metrics](src/pyqualescan/core/) | Qualified symbols, source spans, and complexity measurements |
| [Review rules](src/pyqualescan/ai/code_reviewer.py) | Rule IDs, evidence, severity, and remediation guidance |
| [Reporting](src/pyqualescan/reporting.py) | SARIF export from the same findings used by the dashboard |
| [Mutation testing](src/pyqualescan/testing/) | Mutant generation, baseline verification, and trial outcomes |
| [CLI](src/pyqualescan/cli.py) and [dashboard](src/pyqualescan/visualization/dashboard.py) | Command-line and browser interfaces |

Use the [Python API example](examples/basic_analysis.py) to embed a scan. To run the [test suite](tests/) and the example in a development environment:

```sh
python -m pip install -e ".[dev]"
python -m pytest -q
python examples/basic_analysis.py
```

[CI configuration](.github/workflows/ci.yml) · [Back to top](#pyqualscan)
