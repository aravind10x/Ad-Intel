import sys
from pathlib import Path


src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))


from lumiad_adintel.cli import main


def test_demo_command_writes_expected_artifacts(tmp_path):
    exit_code = main(["demo", "--output-dir", str(tmp_path)])

    assert exit_code == 0
    assert (tmp_path / "brand_summaries.json").exists()
    assert (tmp_path / "brand_insights.json").exists()
    assert (tmp_path / "outreach.csv").exists()
    assert (tmp_path / "report.html").exists()
    assert (tmp_path / "inspect_northstar_fitness.html").exists()
    assert (tmp_path / "inspect_harbor_pine.html").exists()
