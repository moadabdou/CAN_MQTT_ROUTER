import json
import shutil
import subprocess
from conftest import ROOT, wait_for
from test_gateway import boot


def test_cangen_standard_incrementing_frames(system):
    s=system; boot(s)
    assert shutil.which('cangen'), 'Install pinned tools with scripts/install-can-tools.sh'
    subprocess.run(['cangen',s.interface,'-g','1','-n','100','-I','321','-L','8','-D','i'],
                   check=True,capture_output=True,timeout=5)
    wait_for(lambda: len(s.data()) >= 100)
    data=[json.loads(m[1]) for m in s.data()]
    assert all(d['id']=='321' and d['dlc']==8 and not d['extended'] for d in data)
    assert len({d['data'] for d in data})==100
    result,_=s.stop_gateway()
    assert result['completed']==100 and result['dropped']==0


def test_canplayer_versioned_standard_trace(system):
    s=system; boot(s)
    assert shutil.which('canplayer'), 'Install pinned tools with scripts/install-can-tools.sh'
    subprocess.run(['canplayer','-I',str(ROOT/'simulator/traces/demo.log'),'-t','-g','0',
                    f'{s.interface}=can0'],check=True,capture_output=True,timeout=5)
    wait_for(lambda: len(s.data())==5)
    actual={d['id']:d for d in (json.loads(m[1]) for m in s.data())}
    assert actual['100']['data']=='1388'
    assert actual['200']['data']=='09C4'
    assert actual['300']['data']=='30D4'
    assert actual['010']['data']=='01'
    assert actual['001ABCDE']['extended'] and actual['001ABCDE']['data']=='00010203040506FF'
    result,_=s.stop_gateway(); assert result['completed']==5 and result['dropped']==0
