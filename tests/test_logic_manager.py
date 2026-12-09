from app import create_app
from models import LOCATIONS, Weather


def test_flood_escalation_and_clearance(tmp_path):
    application=create_app(tmp_path); camera_location=LOCATIONS['bukit']; camera_feed=application.camera_feed; logic_manager=application.logic_manager
    assert logic_manager.assess(camera_location,camera_feed.frame('flood'),Weather(30,True))['priority']=='P2'
    assert logic_manager.assess(camera_location,camera_feed.frame('flood'),Weather(30,True))['priority']=='P1'
    logic_manager.review(camera_location,'verified','tester')
    assert logic_manager.assess(camera_location,camera_feed.frame('clear'),Weather())['priority']=='P1'
    logic_manager.review(camera_location,'cleared','tester')
    assert logic_manager.assess(camera_location,camera_feed.frame('dry'),Weather())['priority']=='Normal'
    assert logic_manager.assess(camera_location,camera_feed.frame('dry'),Weather(0,True))['priority']=='P3'


def test_weather_and_location_priority(tmp_path):
    application=create_app(tmp_path)
    assert application.logic_manager.assess(LOCATIONS['bukit'],application.camera_feed.frame('dry'),Weather(25,True))['priority']=='P2'
    assert application.logic_manager.assess(LOCATIONS['bedok'],application.camera_feed.frame('dry'),Weather(25,True))['priority']=='P3'
    assert not application.logic_manager.data_manager.incidents()


def test_false_positive_can_be_dismissed(tmp_path):
    application=create_app(tmp_path); camera_location=LOCATIONS['orchard']
    application.logic_manager.assess(camera_location,application.camera_feed.frame('possible'),Weather())
    application.logic_manager.review(camera_location,'dismissed','tester')
    assert application.logic_manager.data_manager.verified_count(camera_location.id)==0
