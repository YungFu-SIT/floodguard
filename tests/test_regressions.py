"""Regression and real HTTP tests; run with unittest or pytest."""
import csv
import http.client
import json
import io
import os
from pathlib import Path
import tempfile
import threading
import unittest
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from app import create_app, create_handler
from models import LOCATIONS
from prediction_service import FloodPredictor
from services.access_service import AdminAccessService, LoginRateLimitError


class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.application = create_app(self.directory.name)
        self.access = AdminAccessService('local-test-password')
        handler = create_handler(self.application, self.access)
        handler.log_message = lambda *_: None
        self.handler = handler
        self.in_memory = os.getenv('FLOODWATCH_TEST_TRANSPORT') == 'memory'
        if self.in_memory:
            self.server = SimpleNamespace(server_port=0)
        else:
            self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
            self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
            self.thread.start()
        self.cookie = None

    def tearDown(self):
        if not self.in_memory:
            self.server.shutdown()
            self.server.server_close()
            self.thread.join()
        self.application.logic_manager.data_manager.database.close()
        self.application.logic_manager.historical_data_manager.database.close()
        self.directory.cleanup()

    def request(self, path, body=None, method=None, headers=None, raw=False):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=10)
        request_headers = {'Content-Type': 'application/json'}
        if self.cookie:
            request_headers['Cookie'] = self.cookie
        request_headers.update(headers or {})
        payload = body if raw else json.dumps(body) if body is not None else None
        if self.in_memory:
            # Exercise BaseHTTPRequestHandler parsing and our real handler without a socket.
            request_headers.setdefault('Host', '127.0.0.1')
            payload = (payload or '').encode()
            if body is not None:
                request_headers.setdefault('Content-Length', str(len(payload)))
            verb = method or ('POST' if body is not None else 'GET')
            raw_request = (f'{verb} {path} HTTP/1.1\r\n' + ''.join(f'{key}: {value}\r\n' for key, value in request_headers.items()) + '\r\n').encode() + payload
            class MemorySocket:
                def __init__(self, data):
                    self.input = io.BytesIO(data)
                    self.output = io.BytesIO()
                def makefile(self, *_): return self.input
                def sendall(self, data): self.output.write(data)
                def settimeout(self, _): pass
            transport = MemorySocket(raw_request)
            self.handler(transport, ('127.0.0.1', 12345), self.server)
            response = http.client.HTTPResponse(MemorySocket(transport.output.getvalue()))
            response.begin()
            data = response.read()
            return (response.status, json.loads(data) if 'application/json' in response.getheader('Content-Type', '') else data,
                    dict(response.getheaders()))
        connection.request(method or ('POST' if body is not None else 'GET'), path, payload, request_headers)
        response = connection.getresponse()
        data = response.read()
        result = (response.status, json.loads(data) if 'application/json' in response.getheader('Content-Type', '') else data,
                  dict(response.getheaders()))
        connection.close()
        return result

    def login(self):
        status, _, headers = self.request('/api/login', {'username': 'operator', 'password': 'local-test-password'})
        self.assertEqual(status, 200)
        self.cookie = headers['Set-Cookie'].split(';')[0]
        return headers

    def pending(self):
        state = self.application.dispatch('simulate_scenario', {'location': 'bedok', 'scenario': 'flood'})
        return next(item for item in state['incidents'] if item['status'] == 'pending')

    def decision(self, incident):
        return {'location': incident['location'], 'incident_id': incident['id'], 'status': 'verified',
                'reason': 'Reviewed camera evidence', 'reviewer': 'forged-client-name'}

    def test_protected_endpoints_and_public_read(self):
        for path in ['/api/state', '/api/internal', '/api/external']:
            self.assertEqual(self.request(path)[0], 401)
        for path in ['/api/decide', '/api/simulate', '/api/import', '/api/save_drainage_work']:
            self.assertEqual(self.request(path, {})[0], 401)
        self.assertEqual(self.request('/api/public')[0], 200)
        self.assertEqual(self.request('/api/warnings')[1], [])
        self.assertIn(b'Staff sign-in', self.request('/admin')[1])

    def test_login_logout_and_cookie_flags(self):
        headers = self.login()
        for flag in ['HttpOnly', 'SameSite=Strict', 'Max-Age=3600']:
            self.assertIn(flag, headers['Set-Cookie'])
        self.assertEqual(self.request('/api/state')[0], 200)
        self.assertEqual(self.request('/api/logout', {})[0], 200)
        self.assertEqual(self.request('/api/state')[0], 401)

    def test_assets_are_allowlisted(self):
        for name in ['shared.css', 'operator.css', 'public.css', 'login.css', 'common.js', 'routes.js', 'operator.js', 'public.js', 'login.js']:
            status, content, _ = self.request('/assets/' + name)
            self.assertEqual(status, 200, name)
            self.assertGreater(len(content), 30)
        for path in ['/assets/../app.py', '/storage/internal.sqlite3', '/.git/config']:
            self.assertEqual(self.request(path)[0], 404)

    def test_reject_malformed_and_nonfinite_json(self):
        for value in ['{', '[]', 'null', '{"paths": NaN}', '{"paths": 1e999}']:
            self.assertEqual(self.request('/api/screen', value, raw=True)[0], 400, value)
        self.assertEqual(self.request('/api/screen', {}, headers={'Content-Type': 'text/plain'})[0], 415)
        self.assertEqual(self.request('/api/screen', {}, headers={'Content-Length': '2000001'})[0], 400)

    def test_reject_origin_and_rebinding_host(self):
        self.assertEqual(self.request('/api/screen', {}, headers={'Origin': 'https://untrusted.example'})[0], 403)
        self.assertEqual(self.request('/api/public', headers={'Host': 'untrusted.example'})[0], 403)
        self.assertEqual(self.request('/api/public', headers={'Host': '['})[0], 403)

    def test_single_camera_scenario_survives_next_frame(self):
        app = self.application
        app.dispatch('randomise', {'seed': 2026})
        app.dispatch('simulate_scenario', {'location': 'bedok', 'scenario': 'clear'})
        state = app.dispatch('simulate_all', {})
        self.assertEqual(state['scenarios']['bedok'], 'clear')
        self.assertEqual(state['frames']['bedok']['scenario'], 'clear')
        self.assertFalse(state['latest']['bedok']['detection']['detected'])

    def test_forecast_and_rainfall_validation(self):
        self.login()
        for extra in [{'forecast': 'false'}, {'rainfall': -1}, {'rainfall': 30, 'rainfall60': 20}]:
            status, _, _ = self.request('/api/simulate', {'location': 'bedok', 'scenario': 'rain', **extra})
            self.assertEqual(status, 400)
        self.assertFalse(self.application.internal_records())

    def test_stale_frame_cannot_be_approved(self):
        self.login()
        incident = self.pending()
        evidence_time = self.application.state()['latest']['bedok']['time']
        self.application.dispatch('simulate_scenario', {'location': 'bedok', 'scenario': 'clear'})
        result = self.request('/api/decide', {**self.decision(incident), 'evidence_time': evidence_time})
        self.assertEqual(result[0], 400)
        self.assertIn('evidence changed', result[1]['error'])
        self.assertFalse(self.application.public_warnings())

    def test_approval_audit_uses_authenticated_identity(self):
        self.login()
        incident = self.pending()
        self.assertEqual(self.request('/api/decide', self.decision(incident))[0], 200)
        self.assertEqual(self.application.internal_records()[0]['reviewer'], 'operator')
        self.assertEqual(len(self.request('/api/warnings')[1]), 1)

    def test_duplicate_concurrent_approval_is_atomic(self):
        self.login()
        incident = self.pending()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.request('/api/decide', self.decision(incident))[0], range(2)))
        self.assertEqual(sorted(results), [200, 400])
        self.assertEqual(len(self.application.public_warnings()), 1)

    def test_server_enforces_reason_limit(self):
        self.login()
        incident = self.pending()
        for reason in ['', 'x' * 501]:
            self.assertEqual(self.request('/api/decide', {**self.decision(incident), 'reason': reason})[0], 400)
        self.assertFalse(self.application.public_warnings())

    def test_screen_validation_and_warning_version(self):
        for paths in [None, {}, 'route', [[]] * 11, [[[1.3, 103.8]] * 20001]]:
            self.assertEqual(self.request('/api/screen', {'paths': paths})[0], 400)
        result = self.request('/api/screen', {'paths': [[], [[1.3, 103.8], [1.31, 103.81]]]})
        self.assertEqual(result[1], {'accepted': [False, True], 'warning_ids': []})

    def test_login_throttle_and_recovery(self):
        with patch('services.access_service.time.monotonic', return_value=100):
            for _ in range(5):
                self.assertIsNone(self.access.login('operator', 'incorrect'))
            self.assertEqual(self.request('/api/login', {'username': 'operator', 'password': 'incorrect'})[0], 429)
        with patch('services.access_service.time.monotonic', return_value=161):
            self.assertIsNotNone(self.access.login('operator', 'local-test-password'))

    def test_invalid_model_features(self):
        for values in [(float('nan'), 30, 1, 0, .5), (20, 10, 1, 0, .5), (20, 30, 2, 0, .5), (20, 30, 1, -1, .5), (20, 30, 1, 0, 2)]:
            with self.assertRaises(ValueError):
                FloodPredictor.vector(*values)

    def test_bad_csv_rejected_before_training(self):
        path = Path(self.directory.name) / 'bad.csv'
        with path.open('w', newline='') as output:
            writer = csv.writer(output)
            writer.writerow([*FloodPredictor.FEATURES, 'flood_next30'])
            for index in range(20):
                writer.writerow(['nan', 20, 1, 0, .5, index % 2])
        with self.assertRaises(ValueError):
            FloodPredictor(path)

    def test_malformed_import_rolls_back(self):
        manager = self.application.logic_manager.historical_data_manager
        manager.fetch = lambda _: {'data': {'records': [
            {'datetime': '2026-01-01T00:00:00Z', 'item': {'identifier': 'ok', 'info': []}},
            {'datetime': '2026-01-01T00:00:00Z', 'item': {'identifier': 'bad', 'info': 'bad'}}]}}
        with self.assertRaises(ValueError):
            manager.import_day('PUB', '2026-01-01')
        self.assertFalse(manager.records())

    def test_bad_official_rainfall_rejected(self):
        manager = self.application.logic_manager.historical_data_manager
        for value in [-1, True, float('nan'), '10']:
            data = {'readingUnit': 'mm', 'stations': [], 'readings': [
                {'timestamp': '2026-01-01T00:00:00Z', 'data': [{'stationId': 'S1', 'value': value}]}]}
            with self.assertRaises(ValueError):
                list(manager.normalise('NEA', data))

    def test_unexpected_get_failure_is_json_500(self):
        self.login()
        with self.assertLogs(level='ERROR'), patch.object(self.application, 'state', side_effect=RuntimeError('private server details')):
            status, body, _ = self.request('/api/state')
        self.assertEqual(status, 500)
        self.assertNotIn('private', body['error'])

    def test_slow_body_does_not_block_public_get(self):
        if self.in_memory:
            self.skipTest('Slow-client test requires real localhost sockets')
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        connection.connect()
        connection.sock.sendall(b'POST /api/screen HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: 100\r\n\r\n{')
        self.assertEqual(self.request('/api/public')[0], 200)
        connection.close()

    def test_same_day_drainage_project_is_accepted(self):
        from datetime import datetime, timezone, timedelta
        day = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
        self.login()
        project = {'id': 'review-test', 'location': 'bedok', 'name': 'Test project', 'scope': 'Test catchment',
                   'completed_at': day + 'T00:00:00+08:00', 'published_at': day + 'T00:00:00+08:00',
                   'site_scope_verified': False, 'source_url': 'https://www.pub.gov.sg/test'}
        self.assertEqual(self.request('/api/save_drainage_work', project)[0], 200)


if __name__ == '__main__':
    unittest.main()
