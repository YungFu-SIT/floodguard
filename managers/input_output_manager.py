from dataclasses import asdict
from models import LOCATIONS
from route_service import RouteService
from services.warning_service import WarningService
from services.camera_simulation_service import CameraSimulationService
from threading import RLock


class InputOutputManager:
    """Application facade: dispatch requests and assemble views, not business rules."""

    def __init__(self, logic_manager, camera_feed, google_maps_key='', *, route_service=None, warning_service=None, simulation_service=None):
        self.logic_manager = logic_manager
        # HTTP requests share SQLite connections and in-memory camera state.
        self.lock = RLock()
        self.camera_feed = camera_feed
        self.google_maps_key = google_maps_key
        self.route_service = route_service or RouteService()
        self.warning_service = warning_service or WarningService(logic_manager.data_manager)
        self.simulation_service = simulation_service or CameraSimulationService(camera_feed, logic_manager)

    def state(self):
        simulation = self.simulation_service
        return {'locations': [asdict(location) for location in LOCATIONS.values()],
                'latest': simulation.latest_assessments, 'incidents': self.logic_manager.data_manager.incidents(),
                'history': self.logic_manager.historical_summary(), 'map_key': self.google_maps_key,
                'warnings': self.public_warnings(), 'frames': simulation.camera_frames,
                'matches': self.logic_manager.matches(), 'scenarios': simulation.camera_scenarios,
                'seed': simulation.scenario_seed,
                'historical_evidence': {location.id: self.logic_manager.historical_evidence(location, simulation.latest_assessments.get(location.id)) for location in LOCATIONS.values()}}

    def dispatch(self, action, request_body):
        if not isinstance(request_body, dict):
            raise ValueError('JSON object required')
        simulation = self.simulation_service
        if action == 'simulate':
            simulation.simulate(request_body)
        elif action == 'simulate_scenario':
            simulation.simulate_scenario(request_body['location'], request_body['scenario'])
        elif action == 'randomise':
            simulation.randomise(request_body.get('seed'))
        elif action == 'simulate_all':
            simulation.simulate_all()
        elif action in ('review', 'decide'):
            # Legacy in-process review calls are retained for the existing tests; HTTP accepts decide only.
            if action == 'decide' and not request_body.get('incident_id'):
                raise ValueError('Incident ID required')
            location = LOCATIONS[request_body['location']]
            evidence_time = request_body.get('evidence_time')
            if evidence_time is not None and evidence_time != simulation.latest_assessments.get(location.id, {}).get('time'):
                raise ValueError('Camera evidence changed; reload and review the latest frame')
            incident = self.logic_manager.review(location, request_body['status'], request_body.get('reviewer', ''),
                                                 request_body.get('reason', ''), request_body.get('incident_id'))
            simulation.record_decision(location.id, incident)
        elif action == 'import':
            return self.logic_manager.historical_data_manager.import_day(request_body['source'], request_body['date'])
        elif action == 'save_drainage_work':
            self.logic_manager.historical_data_manager.save_drainage_work(request_body)
            return {'ok': True}
        elif action == 'replay':
            return self.logic_manager.replay(LOCATIONS[request_body['location']], request_body['timestamp'])
        elif action == 'rainfall_window':
            return self.logic_manager.historical_data_manager.rainfall_window(LOCATIONS[request_body['location']], request_body['timestamp'])
        elif action == 'screen':
            paths = request_body.get('paths')
            if not isinstance(paths, list) or len(paths) > 10:
                raise ValueError('Provide at most 10 candidate routes')
            if sum(len(path) for path in paths if isinstance(path, (list, tuple))) > 20000:
                raise ValueError('Candidate routes exceed the 20,000-point limit')
            active_zones = self.warning_service.active_zones()
            return {'accepted': [self.route_service.screen(path, active_zones) for path in paths],
                    'warning_ids': sorted(warning['incident_id'] for warning in self.public_warnings())}
        else:
            raise ValueError('Unknown action')
        return self.state()

    def public_warnings(self):
        return self.warning_service.active_warnings()

    def internal_records(self):
        return self.logic_manager.data_manager.observations()

    def official_records(self):
        return self.logic_manager.historical_data_manager.records()
