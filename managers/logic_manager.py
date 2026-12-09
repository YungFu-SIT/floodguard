from dataclasses import asdict
from models import now
from prediction_service import FloodPredictor
from incident_matching import IncidentMatcher
from services.warning_service import IncidentReviewService
from services.historical_evidence_service import HistoricalEvidenceService


class LogicManager:
    def __init__(self, ai_manager, data_manager, historical_data_manager, flood_predictor=None, *, review_service=None, incident_matcher=None, historical_evidence_service=None):
        self.ai_manager, self.data_manager, self.historical_data_manager = ai_manager, data_manager, historical_data_manager
        self.flood_predictor = flood_predictor or FloodPredictor()
        self.incident_matcher = incident_matcher or IncidentMatcher()
        self.review_service = review_service or IncidentReviewService(data_manager)
        self.historical_evidence_service = historical_evidence_service or HistoricalEvidenceService(historical_data_manager)

    def reset_detection_streak(self, location_id):
        self.ai_manager.reset_streak(location_id)

    def reset_all_detection_streaks(self):
        self.ai_manager.reset_all_streaks()

    def assess(self, location, frame, weather):
        as_of = now()
        detection = self.ai_manager.analyse(location.id, frame)
        incident = self.data_manager.active(location.id)
        prior_verified_count = self.data_manager.verified_count(location.id, as_of)
        known_flood_risk = location.hotspot or prior_verified_count > 0
        if detection.detected and not incident:
            incident = self.data_manager.open_incident(location.id)
        if incident and incident['status'] == 'verified':
            priority = 'P1'
        elif detection.persistent:
            priority = 'P1'
        elif detection.detected or (known_flood_risk and weather.rainfall >= 20):
            priority = 'P2'
        elif weather.rainfall > 0 or (known_flood_risk and weather.forecast):
            priority = 'P3'
        else:
            priority = 'Normal'
        prediction = self.flood_predictor.predict(weather.rainfall, weather.rainfall60 if weather.rainfall60 is not None else weather.rainfall, int(weather.forecast), prior_verified_count, detection.coverage)
        prediction['as_of'] = as_of
        prediction['rain60_estimated'] = weather.rainfall60 is None
        assessment = {'prediction':prediction, 'source': 'simulation', 'time': as_of, 'weather': asdict(weather), 'detection': asdict(detection), 'priority': priority,
                  'incident_id': incident['id'] if incident else None, 'status': incident['status'] if incident else 'none'}
        self.data_manager.save_observation(location.id, assessment)
        return assessment

    def replay(self, location, timestamp):
        # Read-only historical replay. No simulated cameras, forecasts or incident history.
        rainfall_window = self.historical_data_manager.rainfall_window(location, timestamp)
        prediction = self.flood_predictor.predict(rainfall_window['rain30'], rainfall_window['rain60'], 0, 0, 0)
        return {'window': rainfall_window, 'prediction': {**prediction, 'as_of': rainfall_window['timestamp']},
                'assumptions': 'Forecast, camera coverage and prior verified events unavailable; zero placeholders. Historical replay only.'}

    def review(self, location, status, reviewer, reason='', incident_id=None):
        return self.review_service.decide(location, status, reviewer, reason, incident_id)

    def historical_evidence(self, location, assessment=None):
        return self.historical_evidence_service.assess(location, assessment['time'] if assessment else now(),
            assessment['weather']['rainfall'] if assessment else None,
            assessment['detection']['detected'] if assessment else False)

    def historical_summary(self):
        # Official records are not copied to internal storage.
        return {source: len(self.historical_data_manager.records(source)) for source in ('NEA','PUB')}

    def matches(self):
        official_records = self.historical_data_manager.records("PUB")
        return [link for incident in self.data_manager.incidents() for link in self.incident_matcher.candidates(incident, official_records)]
