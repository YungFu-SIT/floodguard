import json
import os
import logging
import socket
import math
from pathlib import Path
from prediction_service import FloodPredictor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from managers.ai_manager import AIManager, FakeCameraFeed
from managers.data_manager import DataManager
from managers.historical_data_manager import HistoricalDataManager
from managers.logic_manager import LogicManager
from managers.input_output_manager import InputOutputManager
from route_service import RouteService
from services.warning_service import WarningService, IncidentReviewService
from services.camera_simulation_service import CameraSimulationService
from incident_matching import IncidentMatcher
from services.access_service import AdminAccessService, LoginRateLimitError

ROOT = Path(__file__).parent


def allowed_hosts():
    # Loopback always; plus the public host name on a cloud host (Render sets RENDER_EXTERNAL_HOSTNAME).
    hosts = {'127.0.0.1', 'localhost', '::1'}
    for name in [os.getenv('RENDER_EXTERNAL_HOSTNAME', '')] + os.getenv('FLOODWATCH_ALLOWED_HOSTS', '').split(','):
        if name.strip():
            hosts.add(name.strip().lower())
    return hosts


def create_app(storage_directory, map_api_key='', official_fetcher=None):
    storage_directory = Path(storage_directory)
    storage_directory.mkdir(parents=True, exist_ok=True)
    data_manager = DataManager(storage_directory / 'internal.sqlite3')
    historical_data_manager = HistoricalDataManager(storage_directory / 'official.sqlite3', official_fetcher)
    ai_manager = AIManager()
    flood_predictor = FloodPredictor(os.getenv('FLOOD_TRAINING_CSV'))
    review_service = IncidentReviewService(data_manager)
    logic_manager = LogicManager(ai_manager, data_manager, historical_data_manager, flood_predictor,
                                 review_service=review_service, incident_matcher=IncidentMatcher())
    camera_feed = FakeCameraFeed()
    simulation_service = CameraSimulationService(camera_feed, logic_manager)
    return InputOutputManager(logic_manager, camera_feed, map_api_key,
                              route_service=RouteService(), warning_service=WarningService(data_manager),
                              simulation_service=simulation_service)


def create_handler(io_manager, access_service, ui_directory=ROOT / 'ui'):
    ui_directory = Path(ui_directory)
    assets = {
        '/assets/shared.css': ('shared.css', 'text/css; charset=utf-8'),
        '/assets/operator.css': ('operator.css', 'text/css; charset=utf-8'),
        '/assets/public.css': ('public.css', 'text/css; charset=utf-8'),
        '/assets/login.css': ('login.css', 'text/css; charset=utf-8'),
        '/assets/common.js': ('common.js', 'text/javascript; charset=utf-8'),
        '/assets/routes.js': ('routes.js', 'text/javascript; charset=utf-8'),
        '/assets/operator.js': ('operator.js', 'text/javascript; charset=utf-8'),
        '/assets/public.js': ('public.js', 'text/javascript; charset=utf-8'),
        '/assets/login.js': ('login.js', 'text/javascript; charset=utf-8'),
    }

    permitted_hosts = allowed_hosts()

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def send(self, response_value, status=200, content_type='application/json', headers=None):
            response_bytes = json.dumps(response_value, allow_nan=False).encode() if content_type == 'application/json' else response_value
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(response_bytes)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Referrer-Policy', 'strict-origin-when-cross-origin')
            for header_name, header_value in (headers or {}).items():
                self.send_header(header_name, header_value)
            self.end_headers()
            try:
                self.wfile.write(response_bytes)
            except (BrokenPipeError, ConnectionResetError, socket.timeout):
                pass

        def page(self, filename):
            self.send((ui_directory / filename).read_bytes(), content_type='text/html; charset=utf-8')

        def is_admin(self):
            return access_service.authenticated(self.headers.get('Cookie'))

        def valid_host(self):
            # Only loopback and configured public host names; rejects DNS rebinding hosts.
            try:
                host = urlsplit('http://' + self.headers.get('Host', '')).hostname
            except ValueError:
                return False
            return host in permitted_hosts

        def cookie_flags(self):
            secure = '; Secure' if self.headers.get('X-Forwarded-Proto', '').lower() == 'https' else ''
            return f'Path=/; HttpOnly; SameSite=Strict{secure}'

        def do_GET(self):
            try:
                if not self.valid_host():
                    return self.send({'error': 'Local host required'}, 403)
                with io_manager.lock:
                    self.get_response()
            except Exception:
                logging.exception('GET request failed')
                self.send({'error': 'Unable to load data. Please retry.'}, 500)

        def get_response(self):
            self.path = urlsplit(self.path).path
            if self.path == '/healthz':
                return self.send({'ok': True})
            if self.path in assets:
                filename, content_type = assets[self.path]
                return self.send((ui_directory / filename).read_bytes(), content_type=content_type)
            if self.path == '/':
                return self.page('public.html')
            if self.path == '/admin':
                return self.page('index.html' if self.is_admin() else 'login.html')
            if self.path == '/api/public':
                return self.send({'warnings': io_manager.public_warnings(), 'map_key': io_manager.google_maps_key})
            if self.path == '/api/warnings':
                return self.send(io_manager.public_warnings())
            if self.path in ('/api/state', '/api/internal', '/api/external'):
                if not self.is_admin():
                    return self.send({'error': 'Admin authentication required'}, 401)
                readers = {'/api/state': io_manager.state, '/api/internal': io_manager.internal_records,
                           '/api/external': io_manager.official_records}
                return self.send(readers[self.path]())
            self.send({'error': 'Not found'}, 404)

        def do_POST(self):
            if not self.valid_host():
                return self.send({'error': 'Local host required'}, 403)
            self.path = urlsplit(self.path).path
            public_actions = ('/api/login', '/api/screen')
            admin_actions = ('/api/logout', '/api/simulate', '/api/simulate_scenario', '/api/randomise',
                             '/api/simulate_all', '/api/decide', '/api/import', '/api/replay', '/api/rainfall_window', '/api/save_drainage_work')
            if self.path not in public_actions + admin_actions:
                return self.send({'error': 'Not found'}, 404)
            if self.path in admin_actions and not self.is_admin():
                return self.send({'error': 'Admin authentication required'}, 401)
            # A cross-site form cannot set this JSON content type; no CORS is enabled.
            if self.headers.get_content_type() != 'application/json':
                return self.send({'error': 'JSON required'}, 415)
            if self.headers.get('Origin') and self.headers['Origin'] not in ('http://' + self.headers.get('Host', ''), 'https://' + self.headers.get('Host', '')):
                return self.send({'error': 'Cross-origin request rejected'}, 403)
            try:
                if self.headers.get('Transfer-Encoding'):
                    raise ValueError('Transfer encoding is not supported')
                if len(self.headers.get_all('Content-Length', [])) != 1:
                    raise ValueError('One content length is required')
                body_size = int(self.headers.get('Content-Length', 0))
                if not 0 < body_size <= 2_000_000:
                    raise ValueError('Invalid body size')
                raw_body = self.rfile.read(body_size)
                if len(raw_body) != body_size:
                    raise ValueError('Incomplete request body')
                def reject_constant(value):
                    raise ValueError('JSON numbers must be finite')
                def finite_float(value):
                    number = float(value)
                    if not math.isfinite(number):
                        raise ValueError('JSON numbers must be finite')
                    return number
                request_body = json.loads(raw_body, parse_constant=reject_constant, parse_float=finite_float)
                if not isinstance(request_body, dict):
                    raise ValueError('JSON object required')
                with io_manager.lock:
                    # Recheck after reading the body: logout or expiry may have occurred.
                    if self.path in admin_actions and not self.is_admin():
                        return self.send({'error': 'Admin authentication required'}, 401)
                    self.perform_action(request_body)
            except LoginRateLimitError as error:
                self.send({'error': str(error)}, 429, headers={'Retry-After': '60'})
            except socket.timeout:
                self.send({'error': 'Request timed out'}, 408)
            except KeyError as error:
                self.send({'error': 'Missing or unknown request field: ' + str(error)}, 400)
            except (ValueError, TypeError, UnicodeError, OverflowError) as error:
                self.send({'error': str(error) or 'Invalid request'}, 400)
            except Exception:
                logging.exception('POST request failed')
                self.send({'error': 'Request could not be completed. Please retry.'}, 500)

        def perform_action(self, request_body):
            if self.path == '/api/login':
                session_token = access_service.login(request_body.get('username'), request_body.get('password'))
                if not session_token:
                    return self.send({'error': 'Invalid credentials or admin access not configured'}, 401)
                return self.send({'ok': True}, headers={'Set-Cookie': f'floodwatch_session={session_token}; {self.cookie_flags()}; Max-Age={access_service.session_seconds}'})
            if self.path == '/api/logout':
                access_service.logout(self.headers.get('Cookie'))
                return self.send({'ok': True}, headers={'Set-Cookie': f'floodwatch_session=; {self.cookie_flags()}; Max-Age=0'})
            if self.path == '/api/decide':
                request_body['reviewer'] = access_service.admin_username
            self.send(io_manager.dispatch(self.path[5:], request_body))
    return Handler


def run():
    io_manager = create_app(ROOT / 'storage', os.getenv('GOOGLE_MAPS_API_KEY', ''))
    access_service = AdminAccessService(os.getenv('FLOODWATCH_ADMIN_PASSWORD', ''), os.getenv('FLOODWATCH_ADMIN_USERNAME', 'operator'))
    io_manager.dispatch('randomise', {'seed': 2026})
    io_manager.dispatch('simulate_all', {})
    port = int(os.getenv('PORT', '8000'))
    # Private on a laptop; open on a cloud host such as Render, which sets RENDER and PORT.
    host = os.getenv('HOST') or ('0.0.0.0' if os.getenv('RENDER') else '127.0.0.1')
    print(f'Public: http://127.0.0.1:{port} | Admin: http://127.0.0.1:{port}/admin', flush=True)
    if not access_service.admin_password:
        print('Admin sign-in disabled: set FLOODWATCH_ADMIN_PASSWORD.', flush=True)
    with ThreadingHTTPServer((host, port), create_handler(io_manager, access_service)) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print('\nFloodWatch stopped.', flush=True)
        finally:
            io_manager.logic_manager.data_manager.database.close()
            io_manager.logic_manager.historical_data_manager.database.close()


if __name__ == '__main__':
    run()
