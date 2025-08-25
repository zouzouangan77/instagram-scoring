class ScoreRegistry:
    def __init__(self):
        self._scorers = {}
        self._metadata = {}

    def register(self, name, scorer_cls, metadata=None, dependencies=None):
        self._scorers[name] = {
            'class': scorer_cls,
            'dependencies': dependencies or [],
        }
        self._metadata[name] = metadata or {}

    def get_scorer(self, name):
        return self._scorers.get(name, {}).get('class')

    def get_metadata(self, name):
        return self._metadata.get(name, {})

    def get_dependencies(self, name):
        return self._scorers.get(name, {}).get('dependencies', [])