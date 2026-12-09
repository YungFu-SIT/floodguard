import re
from datetime import datetime
from models import LOCATIONS


class IncidentMatcher:
    """Read-only candidate links; simulation can never corroborate official events."""
    ALIASES={'bukit':('bukit timah','bt timah'),'orchard':('orchard road','orchard rd'), 'bedok':('bedok',), 'jurong':('jurong east',), 'punggol':('punggol',), 'woodlands':('woodlands',), 'yishun':('yishun',), 'changi':('changi',), 'harbourfront':('harbourfront','harbour front')}

    @classmethod
    def matching_reports(cls, location, official_records):
        """Conservative area-name matching; never counts reports as unique floods."""
        for record in official_records:
            if record.get('source') != 'PUB':
                continue
            alert_details = record.get('message', {}).get('info', [])
            if isinstance(alert_details, dict):
                alert_details = [alert_details]
            if not isinstance(alert_details, list):
                continue
            for alert_detail in alert_details:
                if not isinstance(alert_detail, dict):
                    continue
                alert_text = ' '.join(str(alert_detail.get(field_name, '')) for field_name in ('description', 'headline', 'event')).lower()
                if not re.search(r'\bflash flood\b', alert_text) or re.search(r'\b(risk|warning|possible|receded|subsided|cleared|no flood)\b', alert_text):
                    continue
                if any(re.search(r'\b' + re.escape(alias) + r'\b', alert_text) for alias in cls.ALIASES[location.id]):
                    yield record
                    break

    def candidates(self, incident, official_records):
        camera_location = LOCATIONS[incident['location']]
        matching_candidates = []
        if incident['status'] not in ('verified', 'cleared'):
            return matching_candidates
        for record in self.matching_reports(camera_location, official_records):
            try:
                minutes_apart = abs((datetime.fromisoformat(incident['created']) - datetime.fromisoformat(record['timestamp'])).total_seconds()) / 60
            except (ValueError, KeyError, TypeError):
                continue
            if minutes_apart <= 30:
                matching_candidates.append({'internal_id': incident['id'], 'official_id': record['id'], 'minutes_apart': round(minutes_apart, 1), 'status': 'candidate only; simulation cannot verify official event'})
        return matching_candidates
