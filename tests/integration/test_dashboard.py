from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_dashboard_reports_valid_source_and_recovers_after_syntax_errors():
    app_path = Path(__file__).resolve().parents[2] / "run_dashboard.py"
    app = AppTest.from_file(str(app_path), default_timeout=30).run()
    assert not app.exception
    for source in ["def broken(:", "async def choose(a,b):\n    return a and b"]:
        app.text_area[0].set_value(source)
        app.button[0].click().run()
        assert not app.exception
        if "broken" in source:
            assert "Line 1" in app.error[0].value
        else:
            assert not app.error
            assert app.metric[1].value == "1"
    assert not app.checkbox
    app.text_area[0].set_value("def f(items=[]): pass")
    app.button[0].click().run()
    assert not app.exception
    assert "BUG001" in app.expander[0].label
    assert app.code[0].value == "def f(items=[]): pass"


def test_example_editor_severity_filter_and_mode_switch():
    path = Path(__file__).resolve().parents[2] / "run_dashboard.py"
    app = AppTest.from_file(str(path), default_timeout=30).run()
    app.radio[0].set_value("Try example").run()
    assert "tags=[]" in app.text_area[0].value
    app.text_area[0].set_value(app.text_area[0].value + "\nprint(1)")
    app.button[0].click().run()
    app.radio[1].set_value("LOW").run()
    assert not app.exception
    assert "LOG001" in app.expander[0].label
    assert all("BUG001" not in box.label for box in app.expander)
    app.radio[0].set_value("Upload file").run()
    assert not app.exception
    assert not app.metric
