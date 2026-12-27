import pytest


@pytest.fixture
def studio_settings(tmp_path, monkeypatch):
    """Keep GUI preferences out of the user's registry and workspace."""
    monkeypatch.setenv("SU2AUTOFOIL_SETTINGS_INI", str(tmp_path / "studio.ini"))
    monkeypatch.setenv("SU2AUTOFOIL_DATA_DIR", str(tmp_path / "studio"))
