import shutil
import tempfile
from pathlib import Path

from ams_assistant.config import ConfigError, load_config
from helpers import ROOT, raises


def test_example_config_is_valid():
    cfg = load_config(ROOT / "config.example.toml")
    assert cfg.send_enabled is False          # sending must be OFF by default
    assert cfg.daily_limit <= 10
    assert len(cfg.profiles) >= 1


def test_missing_config_gives_a_helpful_error():
    with raises(ConfigError):
        load_config(Path(tempfile.mkdtemp()) / "nope.toml")


def test_broken_config_is_reported():
    folder = Path(tempfile.mkdtemp())
    text = (ROOT / "config.example.toml").read_text(encoding="utf-8").replace("[me]", "[mee]")
    (folder / "config.toml").write_text(text, encoding="utf-8")
    with raises(ConfigError):
        load_config(folder / "config.toml")
