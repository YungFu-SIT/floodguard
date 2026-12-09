import pytest
from app import create_app
from models import LOCATIONS


def test_ui_workflow(tmp_path):
    application=create_app(tmp_path)
    for _ in range(2): state=application.dispatch('simulate',{'location':'bukit','scenario':'flood','rainfall':30,'forecast':True})
    assert state['latest']['bukit']['priority']=='P1'
    assert len(state['incidents'])==1
    state=application.dispatch('review',{'location':'bukit','status':'verified','reviewer':'tester'})
    assert state['incidents'][0]['status']=='verified'
    camera_location=LOCATIONS['bukit']; crossing_route=[[camera_location.lat,camera_location.lng-.01],[camera_location.lat,camera_location.lng+.01]]; alternate_route=[[camera_location.lat+.01,camera_location.lng-.01],[camera_location.lat+.01,camera_location.lng+.01]]
    assert application.dispatch('screen',{'paths':[crossing_route,alternate_route]})['accepted']==[False,True]
    application.dispatch('review',{'location':'bukit','status':'cleared','reviewer':'tester'})
    assert application.dispatch('screen',{'paths':[crossing_route]})['accepted']==[True]


def test_invalid_input(tmp_path):
    application=create_app(tmp_path)
    with pytest.raises(ValueError): application.dispatch('simulate',{'location':'bedok','scenario':'rain','rainfall':-1})
    with pytest.raises(ValueError): application.dispatch('review',{'location':'bedok','status':'verified','reviewer':''})


def test_persistence_across_restarts(tmp_path):
    application=create_app(tmp_path)
    application.dispatch('simulate',{'location':'punggol','scenario':'flood'})
    application.dispatch('review',{'location':'punggol','status':'verified','reviewer':'tester'})
    assert create_app(tmp_path).state()['incidents'][0]['status']=='verified'


def test_islandwide_random_feed(tmp_path, random_camera_scenarios, camera_seed):
    application = create_app(tmp_path)
    state = application.dispatch('randomise', {'seed':camera_seed})
    assert len(state['locations']) == len(state['frames']) == 9
    assert state['scenarios'] == random_camera_scenarios
    state = application.dispatch('simulate_all', {})
    for location, scenario in random_camera_scenarios.items():
        detection = state['latest'][location]['detection']
        assert detection['detected'] is (scenario in ('possible','flood','severe'))
        assert detection['persistent'] is (scenario in ('flood','severe'))
        assert state['frames'][location]['scenario'] == scenario
    assert len(application.logic_manager.data_manager.observations()) == 18
    assert not any(incident['status']=='verified' for incident in state['incidents'])
    assert application.camera_feed.random_scenarios(camera_seed) == random_camera_scenarios
