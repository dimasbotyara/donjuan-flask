"""Checks for repository metadata that the README relies on."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_github_actions_workflow_runs_full_suite():
    workflow = ROOT / ".github" / "workflows" / "tests.yml"
    text = workflow.read_text(encoding="utf-8")
    assert "name: Tests" in text
    assert "pytest tests/ --runslow" in text
    assert "QT_QPA_PLATFORM: offscreen" in text
    assert "python-version" in text


def test_readme_references_the_workflow_badge():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "actions/workflows/tests.yml/badge.svg" in readme
