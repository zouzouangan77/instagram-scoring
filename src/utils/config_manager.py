import yaml
import os

class ConfigManager:
    def __init__(self, config_dir="configs"):
        self.config_dir = config_dir

    def load(self, filename):
        path = os.path.join(self.config_dir, filename)
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)