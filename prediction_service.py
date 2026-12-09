import csv
import math
from random import Random


class FloodPredictor:
    """Small logistic regression model; demo training is explicitly synthetic."""
    FEATURES = ('rain30', 'rain60', 'forecast', 'prior_events', 'coverage')
    def __init__(self, csv_path=None):
        self.weights = [0.] * 6
        if csv_path:
            with open(csv_path, newline='') as training_file:
                training_examples = [(self.vector(*(float(training_row[feature_name]) for feature_name in self.FEATURES)), int(training_row['flood_next30'])) for training_row in csv.DictReader(training_file)]
            self.source = 'user-labelled CSV (unvalidated)'
        else:
            random_generator = Random(14)
            training_examples=[]
            for _ in range(600):
                rainfall_30min=random_generator.uniform(0,65); rainfall_60min=rainfall_30min+random_generator.uniform(0,40)
                forecast=random_generator.randint(0,1); prior_event_count=random_generator.randint(0,4); coverage=random_generator.uniform(0,.7)
                feature_vector=self.vector(rainfall_30min,rainfall_60min,forecast,prior_event_count,coverage)
                logit=-5+2*feature_vector[1]+1.4*feature_vector[2]+.65*feature_vector[3]+.7*feature_vector[4]+2*feature_vector[5]
                training_examples.append((feature_vector,int(random_generator.random()<self.sigmoid(logit))))
            self.source='synthetic training data'
        if len(training_examples)<20 or {flood_label for _,flood_label in training_examples}!={0,1}:
            raise ValueError('Training needs at least 20 labelled rows and both outcome classes')
        for _ in range(240):
            gradient=[0.]*6
            for feature_vector,flood_label in training_examples:
                error=self.sigmoid(sum(weight*feature_value for weight,feature_value in zip(self.weights,feature_vector)))-flood_label
                for feature_index,feature_value in enumerate(feature_vector): gradient[feature_index]+=error*feature_value
            for feature_index,gradient_value in enumerate(gradient): self.weights[feature_index]-=.45*gradient_value/len(training_examples)

    @staticmethod
    def sigmoid(logit): return 1/(1+math.exp(-max(-60,min(60,logit))))

    @staticmethod
    def vector(rain30,rain60,forecast,prior_events,coverage):
        values = (rain30, rain60, forecast, prior_events, coverage)
        if not all(isinstance(value, (int, float)) and math.isfinite(value) for value in values):
            raise ValueError('Prediction features must be finite numbers')
        if not (0 <= rain30 <= rain60 <= 500 and forecast in (0, 1)
                and prior_events >= 0 and prior_events == int(prior_events) and 0 <= coverage <= 1):
            raise ValueError('Invalid rainfall, forecast, event count or coverage in prediction data')
        return [1, min(rain30,100)/30, min(rain60,150)/60, forecast, min(prior_events,4)/2, coverage]

    def predict(self, rain30, rain60, forecast, prior_events, coverage):
        feature_vector=self.vector(rain30,rain60,forecast,prior_events,coverage)
        score=self.sigmoid(sum(weight*feature_value for weight,feature_value in zip(self.weights,feature_vector)))
        return {'score':round(score,3),'level':'High' if score>=.65 else 'Elevated' if score>=.35 else 'Low',
                'horizon_minutes':30,'training_source':self.source,'rain30':rain30,'rain60':rain60,'prior_events':prior_events}
