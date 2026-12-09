from models import LOCATIONS
from managers.historical_data_manager import HistoricalDataManager
from services.historical_evidence_service import HistoricalEvidenceService
import pytest


def test_history_and_works_change_outlook(tmp_path):
    def fetch_alerts(url):
        return {'data': {'records': [{'datetime': '2026-09-01T10:00:00+08:00', 'item': {'identifier': 'old', 'info': [{'headline': 'Flash flood at Bedok'}]}}, {'datetime': '2026-11-01T10:00:00+08:00', 'item': {'identifier': 'new', 'info': [{'headline': 'Flash flood at Bedok'}]}}]}}
    manager = HistoricalDataManager(tmp_path/'official.db', fetch_alerts)
    manager.import_day('PUB', '2026-09-01')
    service = HistoricalEvidenceService(manager)
    camera_location = LOCATIONS['bedok']
    cutoff = '2026-10-25T00:00:00+08:00'
    assert 'Possible recurring' in service.assess(camera_location, cutoff)['outlook']
    manager.save_drainage_work({'id':'test-work','location':'bedok','name':'Test project','scope':'Test camera catchment','completed_at':'2026-10-01T00:00:00+08:00','published_at':'2026-10-02T00:00:00+08:00','site_scope_verified':True,'source_url':'https://www.pub.gov.sg/test'})
    before = service.assess(camera_location, cutoff)
    assert before['before_count']==1 and before['after_count']==0
    assert 'reassessment' in before['outlook']
    after = service.assess(camera_location, '2026-12-01T00:00:00+08:00', 30, True)
    assert after['after_count']==1 and 'Residual' in after['outlook']
    assert 'urgently' in after['recommendation']


def test_unverified_work_and_no_future_work(tmp_path):
    manager=HistoricalDataManager(tmp_path/'official.db')
    service=HistoricalEvidenceService(manager)
    assert not service.assess(LOCATIONS['bukit'],'2026-10-01T00:00:00+08:00')['works']
    evidence=service.assess(LOCATIONS['bukit'],'2026-12-01T00:00:00+08:00')
    assert evidence['works'] and not evidence['applicable_work']
    assert 'unverified' in evidence['outlook']


def test_rainfall_comparison_uses_complete_pre_alert_window(tmp_path):
    from datetime import datetime, timedelta
    alert_time = datetime.fromisoformat('2026-11-01T10:00:00+08:00')
    camera_location = LOCATIONS['bedok']
    def fetch_records(url):
        if 'flood-alerts' in url:
            return {'data': {'records': [{'datetime': alert_time.isoformat(), 'item': {'identifier': 'alert', 'info': [{'headline': 'Flash flood at Bedok'}]}}]}}
        return {'data': {'readingUnit':'mm','stations':[{'id':'S01','labelLocation':{'latitude':camera_location.lat,'longitude':camera_location.lng}}], 'readings':[{'timestamp':(alert_time-timedelta(minutes=5*index)).isoformat(),'data':[{'stationId':'S01','value':4 if index>=0 else 99}]} for index in range(-1,12)]}}
    manager = HistoricalDataManager(tmp_path/'official.db',fetch_records)
    manager.import_day('PUB','2026-11-01')
    manager.import_day('NEA','2026-11-01')
    evidence = HistoricalEvidenceService(manager).assess(camera_location,'2026-12-01T00:00:00+08:00',30)
    assert evidence['rainfall']['rain30']==24 and evidence['rainfall']['rain60']==48
    assert 'at or above' in evidence['comparison']
