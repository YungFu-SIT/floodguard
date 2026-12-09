import pytest
from managers.ai_manager import AIManager, FakeCameraFeed
from models import LOCATIONS, Frame

@pytest.mark.parametrize('location', LOCATIONS)
@pytest.mark.parametrize('scenario,expected_detection', [('dry',False),('rain',False),('reflection',False),('possible',True),('flood',True),('clear',False),('night_rain',False),('severe',True)])
def test_fake_camera_feed(location, scenario, expected_detection):
    detection = AIManager().analyse(location, FakeCameraFeed().frame(scenario,location))
    assert detection.detected is expected_detection
    assert 0 <= detection.confidence <= 1


def test_persistence_is_per_location_and_resets():
    ai_manager, camera_feed = AIManager(), FakeCameraFeed()
    assert not ai_manager.analyse('bukit',camera_feed.frame('flood')).persistent
    assert not ai_manager.analyse('orchard',camera_feed.frame('flood')).persistent
    assert ai_manager.analyse('bukit',camera_feed.frame('flood')).persistent
    assert not ai_manager.analyse('bukit',camera_feed.frame('clear')).persistent
    assert not ai_manager.analyse('bukit',camera_feed.frame('flood')).persistent


def test_bad_frame():
    with pytest.raises(ValueError):
        AIManager().analyse('bukit',Frame(2,2,()))


def test_injected_model():
    class Model:
        def predict(self, frame): return .9,.99
    assert AIManager(Model()).analyse('bedok',FakeCameraFeed().frame('dry')).detected


@pytest.mark.parametrize('location', LOCATIONS)
def test_random_live_camera(location, random_camera_scenarios, camera_seed):
    scenario = random_camera_scenarios[location]
    camera_feed, ai_manager = FakeCameraFeed(), AIManager()
    # Test labels are independent of the classifier; inspect actual moving pixel frames.
    expected_detection = scenario in ('possible', 'flood', 'severe')
    first_frame, second_frame = camera_feed.frame(scenario, location), camera_feed.frame(scenario, location)
    assert first_frame.pixels != second_frame.pixels
    for frame in (first_frame, second_frame):
        detection = ai_manager.analyse(location, frame)
        assert detection.detected is expected_detection, f'{camera_seed=} {location=} {scenario=}'
    assert detection.persistent is (scenario in ('flood', 'severe'))
