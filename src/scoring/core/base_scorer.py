class BaseScorer:
    def __init__(self, config):
        self.config = config
        self.weights = config.get('weights', {})
        self.min_score = config.get('min_score', 0)
        self.max_score = config.get('max_score', 1)

    def calculate(self, data):
        raise NotImplementedError

    def normalize(self, score):
        return (score - self.min_score) / (self.max_score - self.min_score)

    def validate(self, score):
        return 0.0 <= score <= 1.0