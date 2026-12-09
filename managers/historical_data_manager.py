import sqlite3
import json
import math
from time import monotonic
from datetime import date, datetime, timezone, timedelta
from urllib.request import urlopen
from urllib.parse import urlencode


class HistoricalDataManager:
    """Official data only. No camera observations enter this store."""
    BASE = 'https://api-open.data.gov.sg/v2/real-time/api/'
    PATHS = {'NEA': 'rainfall', 'PUB': 'weather/flood-alerts'}

    def __init__(self, path, fetch=None):
        self.database = sqlite3.connect(path, check_same_thread=False)
        self.database.execute('CREATE TABLE IF NOT EXISTS external_records(id TEXT PRIMARY KEY, source TEXT, payload TEXT)')
        self.database.execute('CREATE TABLE IF NOT EXISTS drainage_works(id TEXT PRIMARY KEY, payload TEXT)')
        self.database.execute("""CREATE INDEX IF NOT EXISTS external_source_time
            ON external_records(source, json_extract(payload, '$.timestamp'))""")
        self.fetch = fetch or self._fetch
        self._seed_documented_works()

    def _seed_documented_works(self):
        # Official regional reference, not confirmation of the exact demo camera catchment.
        project = {'id': 'PUB:upper-bukit-timah-2026', 'location': 'bukit',
                   'name': 'Upper Bukit Timah Canal upgrade', 'completed_at': '2026-10-23T00:00:00+00:00',
                   'published_at': '2026-10-23T16:00:00+00:00', 'site_scope_verified': False,
                   'scope': 'Upper canal, Beauty World to Maple Avenue; exact camera catchment not verified',
                   'source_url': 'https://www.pub.gov.sg/Resources/News-Room/PressReleases/2026/10/PUB-completes-upgrading-of-Upper-Bukit-Timah-Canal-to-strengthen-flood-resilience'}
        with self.database:
            self.database.execute('INSERT OR IGNORE INTO drainage_works VALUES (?,?)', (project['id'], json.dumps(project)))

    def save_drainage_work(self, project):
        """Import a reviewed official project record. Scope verification is an explicit staff decision."""
        from models import LOCATIONS
        from urllib.parse import urlparse
        for field in ('location', 'source_url', 'completed_at', 'published_at', 'scope', 'name', 'id'):
            if not isinstance(project.get(field), str) or not project[field].strip() or len(project[field]) > 2000:
                raise ValueError('Project fields must contain text of at most 2,000 characters')
        if project['location'] not in LOCATIONS or urlparse(project['source_url']).hostname != 'www.pub.gov.sg' or urlparse(project['source_url']).scheme != 'https':
            raise ValueError('A monitored location and official PUB HTTPS source are required')
        project = {**project, 'completed_at': self.timestamp(project['completed_at']), 'published_at': self.timestamp(project['published_at'])}
        if project['completed_at'] > project['published_at'] or project['published_at'] > datetime.now(timezone.utc).isoformat():
            raise ValueError('Only past, published, completed projects may be imported')
        if type(project['site_scope_verified']) is not bool or not project['scope'].strip() or not project['name'].strip() or not project['id'].strip():
            raise ValueError('Project ID, name, scope and explicit scope verification required')
        with self.database:
            self.database.execute('INSERT INTO drainage_works VALUES (?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload', (project['id'], json.dumps(project)))

    def drainage_works(self, location_id, as_of=None):
        cutoff = self.timestamp(as_of) if as_of else datetime.now(timezone.utc).isoformat()
        projects = [json.loads(row[0]) for row in self.database.execute('SELECT payload FROM drainage_works')]
        return sorted((project for project in projects if project['location'] == location_id and project['completed_at'] <= cutoff and project['published_at'] <= cutoff), key=lambda project: project['completed_at'], reverse=True)

    @staticmethod
    def _fetch(url):
        with urlopen(url, timeout=15) as response:
            return json.load(response)

    @staticmethod
    def timestamp(timestamp_text):
        if not isinstance(timestamp_text, str):
            raise ValueError('Timestamp must be text with a timezone')
        parsed_timestamp = datetime.fromisoformat(timestamp_text.replace('Z', '+00:00'))
        if parsed_timestamp.tzinfo is None:
            raise ValueError('Timestamp needs timezone')
        return parsed_timestamp.astimezone(timezone.utc).isoformat()

    def normalise(self, source, source_data):
        if source == 'NEA':
            if source_data['readingUnit'] != 'mm':
                raise ValueError('Unexpected rainfall unit')
            stations = {station['id']: station for station in source_data.get('stations', [])}
            for group in source_data['readings']:
                reading_timestamp = self.timestamp(group['timestamp'])
                for reading in group['data']:
                    station_id = reading['stationId']
                    station = stations.get(station_id, {})
                    value = reading['value']
                    if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
                        raise ValueError('Invalid official rainfall value')
                    coordinates = station.get('labelLocation')
                    if coordinates is not None:
                        if not isinstance(coordinates, dict) or not all(
                            type(coordinates.get(key)) in (float, int)
                            and math.isfinite(coordinates[key]) and -bound <= coordinates[key] <= bound
                            for key, bound in (('latitude', 90), ('longitude', 180))
                        ):
                            raise ValueError('Invalid official station coordinates')
                    yield {'id': f'NEA:{station_id}:{reading_timestamp}', 'source': source, 'timestamp': reading_timestamp,
                           'station': station_id, 'name': station.get('name', station_id), 'location': station.get('labelLocation'), 'rainfall_mm': reading['value']}
        elif source == 'PUB':
            for record in source_data['records']:
                item = record['item']
                if not isinstance(item, dict) or not isinstance(item.get('identifier'), str) or not item['identifier']:
                    raise ValueError('Invalid PUB alert identifier')
                details = item.get('info', [])
                if isinstance(details, dict):
                    details = [details]
                if not isinstance(details, list) or not all(isinstance(detail, dict) for detail in details):
                    raise ValueError('Invalid PUB alert details')
                yield {'id': 'PUB:' + item['identifier'], 'source': source, 'timestamp': self.timestamp(record['datetime']), 'message': item}
        else:
            raise ValueError('Unsupported source')

    def import_day(self, source, day):
        if date.fromisoformat(day) > datetime.now(timezone(timedelta(hours=8))).date():
            raise ValueError('Historical import cannot request a future date')
        cutoff = datetime.now(timezone.utc).isoformat()
        if source not in self.PATHS:
            raise ValueError('Unsupported source')
        pending_records, seen_tokens, pagination_token = {}, set(), None
        started = monotonic()
        while True:
            if monotonic() - started > 45:
                raise ValueError('Official import timed out. No records were saved; try a smaller or different date.')
            query_parameters = {'date': day}
            if pagination_token:
                query_parameters['paginationToken'] = pagination_token
            api_response = self.fetch(self.BASE + self.PATHS[source] + '?' + urlencode(query_parameters))
            if api_response.get('errorMsg') or not isinstance(api_response.get('data'), dict):
                raise ValueError('Unexpected API response')
            page_data = api_response['data']
            for row in self.normalise(source, page_data):
                if row['timestamp'] <= cutoff:
                    pending_records[row['id']] = row
            pagination_token = page_data.get('paginationToken')
            if not pagination_token:
                break
            if pagination_token in seen_tokens or len(seen_tokens) >= 100:
                raise ValueError('Pagination limit or repeated token')
            seen_tokens.add(pagination_token)
        existing_count = 0
        with self.database:
            for record_id, record in pending_records.items():
                existing_count += bool(self.database.execute('SELECT 1 FROM external_records WHERE id=?', (record_id,)).fetchone())
                self.database.execute('INSERT INTO external_records VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload', (record_id, source, json.dumps(record)))
        return {'added': len(pending_records)-existing_count, 'updated': existing_count, 'total': len(pending_records)}

    def records(self, source=None, as_of=None, since=None):
        if source is None:
            rows = self.database.execute('SELECT payload FROM external_records')
        else:
            rows = self.database.execute('SELECT payload FROM external_records WHERE source=?', (source,))
        cutoff = self.timestamp(as_of) if as_of else datetime.now(timezone.utc).isoformat()
        if since is not None:
            rows = self.database.execute('''SELECT payload FROM external_records
                WHERE source=? AND json_extract(payload, '$.timestamp') BETWEEN ? AND ?''',
                (source, self.timestamp(since), cutoff))
        return [record for row in rows if (record := json.loads(row[0]))['timestamp'] <= cutoff
                and (since is None or record['timestamp'] >= self.timestamp(since))]

    def rainfall_window(self, location, timestamp):
        """Nearest station with a complete 12-reading pre-cutoff window."""
        from datetime import timedelta
        from math import hypot, isfinite
        window_end = datetime.fromisoformat(self.timestamp(timestamp))
        if window_end > datetime.now(timezone.utc):
            raise ValueError('Historical window cannot end in the future')
        window_end = window_end.replace(minute=window_end.minute//5*5, second=0, microsecond=0)
        required_timestamps = {window_end-timedelta(minutes=5*reading_index) for reading_index in range(12)}
        stations = {}
        for record in self.records('NEA', window_end.isoformat(), min(required_timestamps).isoformat()):
            reading_timestamp = datetime.fromisoformat(record['timestamp'])
            station_coordinates = record.get('location') or {}
            reading_value = record.get('rainfall_mm')
            if reading_timestamp not in required_timestamps or not isinstance(reading_value,(int,float)) or not isfinite(reading_value) or reading_value<0:
                continue
            if not all(coordinate_name in station_coordinates for coordinate_name in ('latitude','longitude')):
                continue
            distance_km = 111*hypot(station_coordinates['latitude']-location.lat,station_coordinates['longitude']-location.lng)
            if distance_km > 5: continue
            station = stations.setdefault(record['station'], {'distance_km':distance_km,'values':{}})
            station['values'][reading_timestamp] = reading_value
        candidates = [(station,station_readings) for station,station_readings in stations.items() if set(station_readings['values'])==required_timestamps]
        if not candidates: raise ValueError('No complete nearby NEA 60-minute rainfall window. Import the relevant dates first.')
        station, selected_station_readings = min(candidates,key=lambda pair:pair[1]['distance_km'])
        recent_readings = [selected_station_readings['values'][window_end-timedelta(minutes=5*reading_index)] for reading_index in range(6)]
        return {'station':station,'distance_km':round(selected_station_readings['distance_km'],2),'timestamp':window_end.isoformat(),
                'rain30':round(sum(recent_readings),2),'rain60':round(sum(selected_station_readings['values'].values()),2),'source':'NEA historical readings'}
