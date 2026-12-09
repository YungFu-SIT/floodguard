import pytest
from app import create_app
from models import LOCATIONS


def open_pending(application, location='woodlands'):
    state = application.dispatch('simulate', {'location': location, 'scenario': 'severe'})
    return next(incident for incident in state['incidents'] if incident['location'] == location and incident['status'] == 'pending')


def decide(application, incident, status, reason='Reviewed the camera evidence.'):
    return application.dispatch('decide', {'location': incident['location'], 'incident_id': incident['id'],
                                          'status': status, 'reviewer': 'Test operator', 'reason': reason})


def test_pending_is_not_public_and_does_not_block_routes(tmp_path):
    application = create_app(tmp_path)
    open_pending(application)
    location = LOCATIONS['woodlands']
    path = [[location.lat, location.lng-.01], [location.lat, location.lng+.01]]
    assert application.public_warnings() == []
    assert application.dispatch('screen', {'paths': [path]})['accepted'] == [True]


def test_approve_publishes_once_and_persists_decision(tmp_path):
    application = create_app(tmp_path)
    incident = open_pending(application)
    state = decide(application, incident, 'verified')
    assert len(state['warnings']) == 1
    assert state['warnings'][0]['incident_id'] == incident['id']
    with pytest.raises(ValueError):
        decide(application, incident, 'verified')
    audit = application.internal_records()[0]
    assert audit['reviewer'] == 'Test operator' and audit['reason'] == 'Reviewed the camera evidence.'
    assert audit['status'] == 'verified' and audit['incident_id'] == incident['id']
    assert create_app(tmp_path).public_warnings() == state['warnings']


def test_decline_preserves_evidence_and_no_public_warning(tmp_path):
    application = create_app(tmp_path)
    incident = open_pending(application)
    state = decide(application, incident, 'dismissed', 'Reflection mistaken for flooding')
    assert state['warnings'] == []
    assert state['latest']['woodlands']['status'] == 'dismissed'
    assert state['frames']['woodlands']['jpeg']
    assert application.internal_records()[0]['reason'] == 'Reflection mistaken for flooding'


def test_clearance_withdraws_warning_and_route_zone(tmp_path):
    application = create_app(tmp_path)
    incident = open_pending(application)
    decide(application, incident, 'verified')
    location = LOCATIONS['woodlands']
    path = [[location.lat, location.lng-.01], [location.lat, location.lng+.01]]
    assert application.dispatch('screen', {'paths': [path]})['accepted'] == [False]
    application.dispatch('simulate', {'location': 'woodlands', 'scenario': 'clear'})
    assert application.public_warnings()
    decide(application, incident, 'cleared', 'Water has receded; road visually clear.')
    assert application.public_warnings() == []
    assert application.dispatch('screen', {'paths': [path]})['accepted'] == [True]


def test_reason_and_incident_id_required(tmp_path):
    application = create_app(tmp_path)
    incident = open_pending(application)
    with pytest.raises(ValueError, match='reason'):
        decide(application, incident, 'verified', ' ')
    with pytest.raises(ValueError, match='Incident ID'):
        application.dispatch('decide', {'location': 'woodlands', 'status': 'verified', 'reviewer': 'Tester', 'reason': 'Test'})
    assert not application.public_warnings()


def test_stale_decision_cannot_publish_new_incident(tmp_path):
    application = create_app(tmp_path)
    previous = open_pending(application)
    decide(application, previous, 'dismissed')
    current = open_pending(application)
    assert current['id'] != previous['id']
    with pytest.raises(ValueError, match='Incident changed'):
        decide(application, previous, 'verified')
    assert not application.public_warnings()
