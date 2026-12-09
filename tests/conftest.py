from secrets import randbits
import pytest
from camera_feed import FakeCameraFeed


def pytest_addoption(parser):
    parser.addoption('--camera-seed', type=int, default=None, help='Replay the randomized nine-camera scenarios')


@pytest.fixture(scope='session')
def camera_seed(pytestconfig):
    configured_seed = pytestconfig.getoption('--camera-seed')
    return randbits(32) if configured_seed is None else configured_seed


@pytest.fixture(scope='session')
def random_camera_scenarios(camera_seed, pytestconfig):
    scenarios = FakeCameraFeed().random_scenarios(camera_seed)
    reporter = pytestconfig.pluginmanager.getplugin('terminalreporter')
    if reporter:
        reporter.write_line(f'Camera seed: {camera_seed} | ' + ', '.join(f'{location_id}={scenario}' for location_id,scenario in scenarios.items()))
    return scenarios
