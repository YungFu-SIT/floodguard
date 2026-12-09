import json
import os
from pathlib import Path
from prediction_service import FloodPredictor
from http.server import BaseHTTPRequestHandler, HTTPServer
from managers.ai_manager import AIManager, FakeCameraFeed
from managers.data_manager import DataManager
from managers.historical_data_manager import HistoricalDataManager
from managers.logic_manager import LogicManager
from managers.input_output_manager import InputOutputManager
from route_service import RouteService
from services.warning_service import WarningService, IncidentReviewService
from services.camera_simulation_service import CameraSimulationService
from incident_matching import IncidentMatcher
from services.access_service import AdminAccessService

ROOT = Path(__file__).parent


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
    class Handler(BaseHTTPRequestHandler):
        def send(self, response_value, status=200, content_type='application/json', headers=None):
            response_bytes = json.dumps(response_value).encode() if content_type == 'application/json' else response_value
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(response_bytes)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            for header_name, header_value in (headers or {}).items():
                self.send_header(header_name, header_value)
            self.end_headers()
            self.wfile.write(response_bytes)

        def page(self, filename):
            self.send((ui_directory / filename).read_bytes(), content_type='text/html; charset=utf-8')

        def is_admin(self):
            return access_service.authenticated(self.headers.get('Cookie'))

        def do_GET(self):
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
            if self.headers.get('Origin') and self.headers['Origin'] != 'http://' + self.headers.get('Host', ''):
                return self.send({'error': 'Cross-origin request rejected'}, 403)
            try:
                body_size = int(self.headers.get('Content-Length', 0))
                if not 0 < body_size <= 2_000_000:
                    raise ValueError('Invalid body size')
                request_body = json.loads(self.rfile.read(body_size))
                if not isinstance(request_body, dict):
                    raise ValueError('JSON object required')
                if self.path == '/api/login':
                    session_token = access_service.login(request_body.get('username'), request_body.get('password'))
                    if not session_token:
                        return self.send({'error': 'Invalid credentials or admin access not configured'}, 401)
                    return self.send({'ok': True}, headers={'Set-Cookie': f'floodwatch_session={session_token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={access_service.session_seconds}'})
                if self.path == '/api/logout':
                    access_service.logout(self.headers.get('Cookie'))
                    return self.send({'ok': True}, headers={'Set-Cookie': 'floodwatch_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'})
                if self.path == '/api/decide':
                    request_body['reviewer'] = access_service.admin_username
                self.send(io_manager.dispatch(self.path[5:], request_body))
            except Exception as request_error:
                self.send({'error': str(request_error) if self.is_admin() else 'Invalid request'}, 400)
    return Handler


def run():
    io_manager = create_app(ROOT / 'storage', os.getenv('GOOGLE_MAPS_API_KEY', ''))
    access_service = AdminAccessService(os.getenv('FLOODWATCH_ADMIN_PASSWORD', ''), os.getenv('FLOODWATCH_ADMIN_USERNAME', 'operator'))
    io_manager.dispatch('randomise', {'seed': 2026})
    io_manager.dispatch('simulate_all', {})
    port = int(os.getenv('PORT', '8000'))
    print(f'Public: http://127.0.0.1:{port} | Admin: http://127.0.0.1:{port}/admin', flush=True)
    if not access_service.admin_password:
        print('Admin sign-in disabled: set FLOODWATCH_ADMIN_PASSWORD.', flush=True)
    HTTPServer(('127.0.0.1', port), create_handler(io_manager, access_service)).serve_forever()


if __name__ == '__main__':
    run()
