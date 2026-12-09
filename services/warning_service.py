from models import LOCATIONS


class WarningService:
    """Read published warnings from the single authoritative incident state."""

    def __init__(self, data_manager):
        self.data_manager = data_manager

    def active_warnings(self):
        return [self.warning_record(incident) for incident in self.data_manager.incidents('verified')]

    @staticmethod
    def warning_record(incident):
        location = LOCATIONS[incident['location']]
        return {'incident_id': incident['id'], 'location': location.id,
                'name': location.name, 'lat': location.lat, 'lng': location.lng,
                'published_at': incident['verified_at'], 'radius_m': 250,
                'message': 'Simulated verified flood. Avoid the demonstration zone.',
                'source': 'simulation'}

    def active_zones(self):
        return [(warning['lat'], warning['lng']) for warning in self.active_warnings()]


class IncidentReviewService:
    """Validate operator decisions before committing the incident and audit record."""

    def __init__(self, data_manager):
        self.data_manager = data_manager

    def decide(self, location, status, reviewer, reason='', incident_id=None):
        if not isinstance(reviewer, str) or not reviewer.strip():
            raise ValueError('Reviewer required')
        if not isinstance(reason, str):
            raise ValueError('Invalid decision reason')
        if len(reason) > 500:
            raise ValueError('Decision reason must be 500 characters or fewer')
        if incident_id is not None and not reason.strip():
            raise ValueError('A decision reason is required')
        return self.data_manager.transition(location.id, status, reviewer=reviewer.strip(),
                                            reason=reason.strip(), incident_id=incident_id)
