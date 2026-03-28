from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def test_public_repo_assets_exist():
    assert (ROOT / "LICENSE").exists()
    assert (ROOT / "docs" / "ARCHITECTURE.md").exists()
    assert (ROOT / "examples" / "demo" / "brands_sample.csv").exists()


def test_console_script_is_declared():
    pyproject = (ROOT / "pyproject.toml").read_text()
    assert 'adintel = "lumiad_adintel.cli:main"' in pyproject


def test_readme_documents_demo_and_live_modes():
    readme = (ROOT / "README.md").read_text()
    assert "adintel demo" in readme
    assert "Live mode" in readme


def test_gitignore_allows_versioned_demo_assets():
    gitignore = (ROOT / ".gitignore").read_text()
    assert "*.csv" not in gitignore
    assert "examples/demo/outputs/" not in gitignore


def test_demo_assets_are_versioned():
    assert (ROOT / "examples" / "demo" / "inputs" / "brand_summaries.json").exists()
    assert (ROOT / "examples" / "demo" / "inputs" / "brand_insights.json").exists()
    assert (ROOT / "examples" / "demo" / "inputs" / "tagged_ads.json").exists()


def test_ci_and_evaluation_docs_exist():
    assert (ROOT / ".github" / "workflows" / "ci.yml").exists()
    assert (ROOT / "docs" / "EVALUATION.md").exists()


def test_demo_outputs_are_committed():
    outputs_dir = ROOT / "examples" / "demo" / "outputs"
    assert (outputs_dir / "brand_summaries.json").exists()
    assert (outputs_dir / "brand_insights.json").exists()
    assert (outputs_dir / "outreach.csv").exists()
    assert (outputs_dir / "report.html").exists()
    assert (outputs_dir / "inspect_northstar_fitness.html").exists()
    assert (outputs_dir / "inspect_harbor_pine.html").exists()


def test_internal_planning_docs_are_absent_from_public_tree():
    assert not (ROOT / "PRD.md").exists()
    assert not (ROOT / "IMPLEMENTATION_PLAN.md").exists()
    assert not (ROOT / "TESTING.md").exists()
    superpowers_dir = ROOT / "docs" / "superpowers"
    assert not any(path.is_file() for path in superpowers_dir.rglob("*"))
