import os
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

def test_project_structure():
    expected_paths = [
        "src/scoring/core/base_scorer.py",
        "src/scoring/core/score_registry.py",
        "src/scoring/core/score_pipeline.py",
        "src/utils/config_manager.py",
        "src/utils/cache_manager.py",
        "src/utils/monitoring.py",
        "configs/scoring_config.yaml",

        
    ]
    for path in expected_paths:
        assert os.path.exists(path), f"Missing: {path}"