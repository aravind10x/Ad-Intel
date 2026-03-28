"""
Smoke test to verify basic package imports work.
"""
import sys
from pathlib import Path

# Add src to path for imports
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))


def test_import_main_package():
    """Test that the main package can be imported."""
    import lumiad_adintel
    assert hasattr(lumiad_adintel, "__version__")
    assert lumiad_adintel.__version__ == "0.1.0"


def test_import_models():
    """Test that models module can be imported."""
    from lumiad_adintel import models
    assert models is not None


def test_import_config():
    """Test that config module can be imported."""
    from lumiad_adintel import config
    assert config is not None


def test_import_utils():
    """Test that utils module can be imported."""
    from lumiad_adintel import utils
    assert utils is not None

