from route_service import RouteService


def test_segment_not_just_vertices():
    route_service=RouteService(); center=(1.33,103.8)
    assert not route_service.screen([(1.33,103.79),(1.33,103.81)],[center])
    assert route_service.screen([(1.34,103.79),(1.34,103.81)],[center])
    assert not route_service.screen([], [center])


def test_reject_outside_map_extent_and_invalid_coordinates():
    route_service = RouteService()
    assert not route_service.screen([(1.33, 103.8), (2.0, 103.8)], [])
    assert not route_service.screen([(1.33, 103.8), (float('nan'), 103.8)], [])
    assert not route_service.screen([(1.33, 103.8), ('1.34', 103.8)], [])
    assert route_service.screen([(1.33, 103.8), (1.34, 103.81)], [])
