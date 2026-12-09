import pytest
from managers.data_manager import DataManager


def test_internal_storage(tmp_path):
    path=tmp_path/'internal.db'
    data_manager=DataManager(path)
    data_manager.save_observation('bedok',{'source':'simulation','value':1})
    assert DataManager(path).observations()[0]['location']=='bedok'
    with pytest.raises(ValueError): data_manager.save_observation('bedok',{'source':'NEA'})


def test_incident_lifecycle(tmp_path):
    data_manager=DataManager(tmp_path/'i.db')
    incident=data_manager.open_incident('bukit')
    assert data_manager.open_incident('bukit')['id']==incident['id']
    with pytest.raises(ValueError): data_manager.transition('bukit','cleared')
    data_manager.transition('bukit','verified')
    with pytest.raises(ValueError): data_manager.transition('bukit','dismissed')
    data_manager.transition('bukit','cleared')
    assert data_manager.active('bukit') is None
    assert data_manager.verified_count('bukit')==1
    assert data_manager.open_incident('bukit')['id']!=incident['id']
