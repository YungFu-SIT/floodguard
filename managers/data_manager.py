import sqlite3
import json
from uuid import uuid4
from models import now
from datetime import datetime, timezone


class DataManager:
    """Owns internal observations and incidents only."""
    def __init__(self, path):
        self.database = sqlite3.connect(path, check_same_thread=False)
        self.database.row_factory = sqlite3.Row
        self.database.executescript('''
            CREATE TABLE IF NOT EXISTS observations(id TEXT PRIMARY KEY, location TEXT, payload TEXT);
            CREATE TABLE IF NOT EXISTS incidents(id TEXT PRIMARY KEY, location TEXT, status TEXT, created TEXT);
        ''')
        if 'verified_at' not in {row[1] for row in self.database.execute('PRAGMA table_info(incidents)')}:
            self.database.execute('ALTER TABLE incidents ADD COLUMN verified_at TEXT')
            self.database.commit()
        self.database.execute('CREATE INDEX IF NOT EXISTS incidents_location_status ON incidents(location, status)')

    def save_observation(self, location, payload):
        if payload.get('source') != 'simulation':
            raise ValueError('Internal simulation records only')
        with self.database:
            self.database.execute('INSERT INTO observations VALUES (?,?,?)', (str(uuid4()), location, json.dumps(payload)))

    def observations(self):
        return [dict(location=database_row['location'], **json.loads(database_row['payload'])) for database_row in self.database.execute('SELECT * FROM observations ORDER BY rowid DESC')]

    def active(self, location):
        row = self.database.execute("SELECT * FROM incidents WHERE location=? AND status IN ('pending','verified') ORDER BY rowid DESC LIMIT 1", (location,)).fetchone()
        return dict(row) if row else None

    def open_incident(self, location):
        existing_incident = self.active(location)
        if existing_incident:
            return existing_incident
        with self.database:
            self.database.execute('INSERT INTO incidents(id,location,status,created) VALUES (?,?,?,?)', (str(uuid4()), location, 'pending', now()))
        return self.active(location)

    def transition(self, location, status, *, reviewer=None, reason="", incident_id=None):
        incident = self.active(location)
        if incident_id is not None and (not incident or incident['id'] != incident_id):
            raise ValueError('Incident changed; reload and review the current evidence')
        allowed_transitions = {'pending': {'verified','dismissed'}, 'verified': {'cleared'}}
        if not incident or status not in allowed_transitions[incident['status']]:
            raise ValueError('Invalid incident transition')
        with self.database:
            verified_at = now() if status == 'verified' else incident['verified_at']
            self.database.execute('UPDATE incidents SET status=?, verified_at=? WHERE id=?', (status, verified_at, incident['id']))
            if reviewer is not None:
                audit_record = {'source': 'simulation', 'time': now(), 'incident_id': incident['id'],
                                'status': status, 'reviewer': reviewer, 'reason': reason}
                self.database.execute('INSERT INTO observations VALUES (?,?,?)',
                                      (str(uuid4()), location, json.dumps(audit_record)))
        return {**incident, 'status': status, 'verified_at': verified_at}

    def incidents(self, status=None):
        query = 'SELECT * FROM incidents'
        parameters = ()
        if status is not None:
            query += ' WHERE status=?'
            parameters = (status,)
        return [dict(row) for row in self.database.execute(query + ' ORDER BY rowid DESC', parameters)]

    def verified_count(self, location, as_of=None):
        cutoff = datetime.fromisoformat(as_of or now())
        if cutoff.tzinfo is None:
            raise ValueError('Cutoff needs timezone')
        cutoff = cutoff.astimezone(timezone.utc).isoformat()
        # Legacy rows without a verification timestamp cannot safely inform a past prediction.
        return self.database.execute("SELECT COUNT(*) FROM incidents WHERE location=? AND verified_at IS NOT NULL AND verified_at<=? AND created<=?", (location, cutoff, cutoff)).fetchone()[0]
