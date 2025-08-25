import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../src')))

from src.utils.config_manager import ConfigManager
from src.utils.cache_manager import SimpleCache

def test_config_manager(tmp_path):
    config_file = tmp_path / "test.yaml"
    config_file.write_text("a: 1\n")
    cm = ConfigManager(config_dir=str(tmp_path))
    config = cm.load("test.yaml")
    assert config["a"] == 1

def test_simple_cache():
    cache = SimpleCache()
    cache.set("x", 42)
    assert cache.get("x") == 42
    cache.clear()
    assert cache.get("x") is None