from collections import defaultdict
from models import Frame, Detection


from camera_feed import FakeCameraFeed


class DemoFloodModel:
    def predict(self, frame):
        if frame.width < 8 or frame.height < 8 or len(frame.pixels) != frame.width * frame.height:
            raise ValueError('Invalid camera frame')
        road_pixels = [frame.pixels[pixel_y * frame.width + pixel_x] for pixel_y in range(frame.height // 2, frame.height)
               for pixel_x in range(frame.width // 4, frame.width * 3 // 4)]
        water_pixel_count = sum(blue > red + 35 and green > red + 25 for red, green, blue in road_pixels)
        coverage = water_pixel_count / len(road_pixels)
        return coverage, min(1, coverage * 1.45)


class AIManager:
    def __init__(self, model=None):
        self.model = model or DemoFloodModel()
        self.detection_streaks = defaultdict(int)

    def reset_streak(self, location_id):
        self.detection_streaks.pop(location_id, None)

    def reset_all_streaks(self):
        self.detection_streaks.clear()

    def analyse(self, location_id, frame):
        coverage, detection_score = self.model.predict(frame)
        detected = detection_score >= .30
        self.detection_streaks[location_id] = self.detection_streaks[location_id] + 1 if detection_score >= .85 else 0
        return Detection(detected, round(detection_score, 3), self.detection_streaks[location_id] >= 2, round(coverage, 3))
