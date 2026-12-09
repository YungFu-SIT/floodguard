import base64
from io import BytesIO
from secrets import randbits
from PIL import Image
from models import LOCATIONS, Weather


class CameraSimulationService:
    """Generate demo evidence and retain the latest assessment per camera."""

    def __init__(self, camera_feed, logic_manager):
        self.camera_feed = camera_feed
        self.logic_manager = logic_manager
        self.latest_assessments = {}
        self.camera_frames = {}
        self.camera_scenarios = {}
        self.scenario_seed = None

    def randomise(self, seed=None):
        self.scenario_seed = randbits(32) if seed in (None, '') else int(seed)
        self.camera_scenarios = self.camera_feed.random_scenarios(self.scenario_seed)
        self.logic_manager.reset_all_detection_streaks()
        self.simulate_all()

    def simulate(self, request_body):
        camera_location = LOCATIONS[request_body['location']]
        scenario = request_body['scenario']
        rainfall_30min = float(request_body.get('rainfall', 0))
        if not 0 <= rainfall_30min <= 500:
            raise ValueError('Rainfall must be 0–500 mm')
        rainfall_60min = float(request_body['rainfall60']) if request_body.get('rainfall60') not in (None, '') else None
        if rainfall_60min is not None and not rainfall_30min <= rainfall_60min <= 500:
            raise ValueError('60-minute rainfall must be at least 30-minute rainfall, and at most 500 mm')
        forecast = request_body.get('forecast', False)
        if type(forecast) is not bool:
            raise ValueError('Forecast must be true or false')
        weather = Weather(rainfall_30min, forecast, rainfall_60min)
        frame = self.camera_feed.frame(scenario, camera_location.id)
        self.latest_assessments[camera_location.id] = self.logic_manager.assess(camera_location, frame, weather)
        self.camera_frames[camera_location.id] = {'jpeg': self.encode_frame(frame), 'scenario': scenario}
        self.camera_scenarios[camera_location.id] = scenario

    @staticmethod
    def encode_frame(frame):
        image = Image.new('RGB', (frame.width, frame.height))
        image.putdata(frame.pixels)
        jpeg_buffer = BytesIO()
        image.save(jpeg_buffer, format='JPEG', quality=86)
        return base64.b64encode(jpeg_buffer.getvalue()).decode()

    def simulate_all(self):
        if not self.camera_scenarios:
            raise ValueError('Randomise cameras first')
        for location_id, scenario in self.camera_scenarios.items():
            self.simulate_scenario(location_id, scenario)

    def simulate_scenario(self, location_id, scenario):
        rainfall_30min, rainfall_60min, forecast = self.camera_feed.WEATHER[scenario]
        self.simulate({'location': location_id, 'scenario': scenario, 'rainfall': rainfall_30min,
                       'rainfall60': rainfall_60min, 'forecast': forecast})

    def record_decision(self, location_id, incident):
        if incident['status'] in ('cleared', 'dismissed'):
            self.logic_manager.reset_detection_streak(location_id)
        assessment = self.latest_assessments.get(location_id)
        if assessment:
            assessment['status'] = incident['status']
            # Preserve the reviewed frame and its measurements; clear the stale alert priority.
            if incident['status'] in ('cleared', 'dismissed'):
                assessment['priority'] = 'P3' if assessment['weather']['rainfall'] else 'Normal'
