import pytest
from managers.historical_data_manager import HistoricalDataManager
from managers.data_manager import DataManager


def rainfall(value=4, token=None):
    return {'data':{'readingUnit':'mm','stations':[{'id':'S01','name':'Demo station'}], 'readings':[{'timestamp':'2026-12-01T12:00:00+08:00','data':[{'stationId':'S01','value':value}]}], 'paginationToken':token}}


def test_nea_upsert(tmp_path):
    historical_manager=HistoricalDataManager(tmp_path/'official.db',lambda url:rainfall())
    assert historical_manager.import_day('NEA','2026-12-01')['added']==1
    historical_manager.fetch=lambda url:rainfall(6)
    assert historical_manager.import_day('NEA','2026-12-01')['updated']==1
    assert len(historical_manager.records())==1 and historical_manager.records()[0]['rainfall_mm']==6


def test_pub_and_internal_isolation(tmp_path):
    data=DataManager(tmp_path/'internal.db')
    data.save_observation('bukit',{'source':'simulation'})
    pub_response={'data':{'records':[{'datetime':'2026-12-01T12:00:00+08:00','item':{'identifier':'mock-alert','msgType':'Alert'}}]}}
    historical_manager=HistoricalDataManager(tmp_path/'official.db',lambda url:pub_response)
    assert historical_manager.import_day('PUB','2026-12-01')['added']==1
    assert historical_manager.import_day('PUB','2026-12-01')['updated']==1
    assert len(data.observations())==1 and len(historical_manager.records())==1
    assert historical_manager.records()[0]['source']=='PUB'


def test_pagination_and_atomic_failure(tmp_path):
    historical_manager=HistoricalDataManager(tmp_path/'o.db',lambda url:rainfall(token='next'))
    with pytest.raises(ValueError): historical_manager.import_day('NEA','2026-12-01')
    assert not historical_manager.records()
    historical_manager.fetch=lambda url: rainfall(7) if 'paginationToken' in url else rainfall(token='next')
    assert historical_manager.import_day('NEA','2026-12-01')['total']==1
    assert historical_manager.records()[0]['rainfall_mm']==7


def test_reject_unknown_source(tmp_path):
    historical_manager=HistoricalDataManager(tmp_path/'o.db',lambda url:rainfall())
    with pytest.raises(ValueError):historical_manager.import_day('simulation','2026-12-01')


def test_future_historical_import_and_window_are_rejected(tmp_path):
    from models import LOCATIONS
    historical_manager=HistoricalDataManager(tmp_path/'o.db',lambda url:rainfall())
    with pytest.raises(ValueError,match='future'): historical_manager.import_day('NEA','2999-01-01')
    with pytest.raises(ValueError,match='future'): historical_manager.rainfall_window(LOCATIONS['bukit'],'2999-01-01T12:00:00+08:00')
    assert not historical_manager.records()
