import json
import cantools
import pytest
from simulator.consumer import decode_payload
from simulator.simulator import normal_events

DBC='simulator/dbc/vehicle.dbc'


def test_sensor_roundtrip_units_and_signed_temperature():
    db=cantools.database.load_file(DBC)
    for name,signals in [('VehicleSpeed',{'Speed':123.45}),('Temperature',{'Temperature':-12.34}),
                         ('Battery',{'Voltage':12.5}),('Emergency',{'Alarm':1})]:
        message=db.get_message_by_name(name)
        raw=db.encode_message(name,signals)
        payload=json.dumps(dict(id=f'{message.frame_id:03X}',extended=False,dlc=len(raw),data=raw.hex().upper()))
        result=decode_payload(db,f'can/{message.frame_id:03X}/data',payload)
        assert result['signals'] == pytest.approx(signals)
        assert result['name'] == name
        if name == 'VehicleSpeed': assert result['units']['Speed'] == 'km/h'
    assert list(normal_events(.01,db)) == list(normal_events(.01))


def test_dbc_unknown_and_malformed_payloads():
    db=cantools.database.load_file(DBC)
    valid=dict(id='700',extended=False,dlc=0,data='')
    assert decode_payload(db,'can/700/data',json.dumps(valid)) is None
    for update in [dict(id='100',dlc=1,data='00'),dict(id='100',dlc=2,data='XX00'),
                   dict(id='100',dlc=2,data='0000',extended=True),dict(dlc=True,data='00')]:
        with pytest.raises((ValueError,KeyError)):
            decode_payload(db,'can/100/data',json.dumps(dict(valid,**update)))
