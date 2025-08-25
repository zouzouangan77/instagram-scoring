class ScorePipeline:
    def __init__(self, registry):
        self.registry = registry

    def run(self, scorer_names, data):
        results = {}
        for name in scorer_names:
            scorer_cls = self.registry.get_scorer(name)
            if scorer_cls:
                scorer = scorer_cls({})
                score = scorer.calculate(data)
                results[name] = score
        return results