from datetime import datetime, timedelta, timezone
import json
from app import create_app
from models import LOCATIONS
from prediction_service import FloodPredictor
from incident_matching import IncidentMatcher
from camera_feed import FakeCameraFeed
from managers.ai_manager import AIManager


def test_prediction_increases_with_rain_and_history():
    predictor=FloodPredictor()
    assert predictor.predict(5,10,0,0,0)['score'] < predictor.predict(45,75,1,3,.2)['score']
    assert predictor.predict(45,75,1,3,.2)['horizon_minutes']==30


def test_risk_does_not_close_road(tmp_path):
    application=create_app(tmp_path)
    state=application.dispatch('simulate',{'location':'bukit','scenario':'rain','rainfall':60,'rainfall60':100,'forecast':True})
    assert state['latest']['bukit']['prediction']['level']=='High'
    assert not state['incidents']


def test_candidates_are_not_duplicate_or_confirmed():
    internal_incident={'id':'internal1','location':'bukit','status':'verified','created':'2026-11-01T05:00:00+00:00'}
    official_record={'source':'PUB','id':'PUB:1','timestamp':'2026-11-01T05:10:00+00:00','message':{'info':[{'description':'Flash flood at Bt Timah Rd'}]}}
    matcher=IncidentMatcher(); links=matcher.candidates(internal_incident,[official_record]); assert len(links)==1
    assert links[0]['internal_id']=='internal1' and links[0]['official_id']=='PUB:1'
    assert 'candidate only' in links[0]['status']
    assert not matcher.candidates({**internal_incident,'status':'pending'},[official_record])
    assert not matcher.candidates(internal_incident,[{**official_record,'timestamp':'2026-11-01T07:00:00+00:00'}])
    assert not matcher.candidates(internal_incident,[{**official_record,'message':{'info':[{'description':'Flash flood risk at Bt Timah Rd'}]}}])


def test_complete_rainfall_window(tmp_path):
    application=create_app(tmp_path); historical_manager=application.logic_manager.historical_data_manager; camera_location=LOCATIONS['bukit']; window_end=datetime(2026,11,1,5,0,tzinfo=timezone.utc)
    for reading_index in range(12):
        rainfall_record={'source':'NEA','id':f'NEA:{reading_index}','timestamp':(window_end-timedelta(minutes=5*reading_index)).isoformat(),'station':'S1','location':{'latitude':camera_location.lat,'longitude':camera_location.lng},'rainfall_mm':2}
        historical_manager.database.execute('INSERT INTO external_records VALUES (?,?,?)',(rainfall_record['id'],'NEA',json.dumps(rainfall_record)))
    historical_manager.database.commit()
    assert historical_manager.rainfall_window(camera_location,window_end.isoformat())['rain60']==24
    assert historical_manager.rainfall_window(camera_location,window_end.isoformat())['rain30']==12
    assert not application.logic_manager.data_manager.observations()


def test_moving_frames_still_detect_flood():
    camera_feed=FakeCameraFeed(); ai_manager=AIManager()
    first_frame=camera_feed.frame('flood','jurong'); second_frame=camera_feed.frame('flood','jurong')
    assert first_frame.pixels!=second_frame.pixels
    assert ai_manager.analyse('jurong',first_frame).detected
    assert ai_manager.analyse('jurong',second_frame).persistent


def test_verification_after_cutoff_is_not_prior_history(tmp_path):
    application = create_app(tmp_path); data_manager = application.logic_manager.data_manager
    incident = data_manager.open_incident('bukit')
    cutoff = incident['created']
    verified = data_manager.transition('bukit','verified')
    assert data_manager.verified_count('bukit',cutoff)==0
    assert data_manager.verified_count('bukit',verified['verified_at'])==1
    data_manager.transition('bukit','cleared')
    assert data_manager.verified_count('bukit',cutoff)==0


def test_historical_replay_cannot_change_active_state_or_use_future_rain(tmp_path):
    application = create_app(tmp_path); historical_manager=application.logic_manager.historical_data_manager; camera_location=LOCATIONS['bukit']; window_end=datetime(2026,11,1,5,0,tzinfo=timezone.utc)
    for reading_index in range(-1,12):
        rainfall_record={'source':'NEA','id':f'NEA:{reading_index}','timestamp':(window_end-timedelta(minutes=5*reading_index)).isoformat(),'station':'S1','location':{'latitude':camera_location.lat,'longitude':camera_location.lng},'rainfall_mm': 999 if reading_index<0 else 2}
        historical_manager.database.execute('INSERT INTO external_records VALUES (?,?,?)',(rainfall_record['id'],'NEA',json.dumps(rainfall_record)))
    historical_manager.database.commit()
    application.dispatch('simulate',{'location':'bukit','scenario':'flood'})
    application.dispatch('review',{'location':'bukit','status':'verified','reviewer':'test'})
    state_before = json.dumps(application.state(),sort_keys=True); observations = application.logic_manager.data_manager.observations()
    replay_result=application.dispatch('replay',{'location':'bukit','timestamp':window_end.isoformat()})
    assert replay_result['window']['rain60']==24 and replay_result['window']['rain30']==12
    assert replay_result['prediction']['prior_events']==0
    assert replay_result['prediction']['as_of']==window_end.isoformat()
    assert json.dumps(application.state(),sort_keys=True)==state_before
    assert application.logic_manager.data_manager.observations()==observations
    assert len(historical_manager.records('NEA',window_end.isoformat()))==12
