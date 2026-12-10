import json
import select
import subprocess
import sys

from conftest import ROOT
from test_gateway import boot


def test_dbc_simulator_gateway_consumer_roundtrip(system):
    s=system; boot(s)
    consumer=subprocess.Popen([sys.executable,'-m','simulator.consumer','--host','127.0.0.1',
        '--port',str(s.port),'--count','4','--timeout','8'],cwd=ROOT,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
        assert select.select([consumer.stderr],[],[],5)[0], 'consumer readiness timeout'
        assert json.loads(consumer.stderr.readline())['event']=='subscribed'
        for args in [('normal','--duration','.01'),('emergency',)]:
            subprocess.run([sys.executable,'-m','simulator.simulator',*args,'--dbc',
                            'simulator/dbc/vehicle.dbc'],cwd=ROOT,check=True,
                           capture_output=True,timeout=5)
        output,errors=consumer.communicate(timeout=10)
        assert consumer.returncode==0, errors
        records={r['name']:r for r in map(json.loads,output.splitlines())}
        assert records['VehicleSpeed']['signals']=={'Speed':50.0}
        assert records['Temperature']['signals']=={'Temperature':25.0}
        assert records['Battery']['signals']=={'Voltage':12.5}
        assert records['Emergency']['signals']=={'Alarm':1}
        assert records['Emergency']['qos']==2
        result,_=s.stop_gateway(); assert result['completed']==4 and result['dropped']==0
    finally:
        if consumer.poll() is None: consumer.kill(); consumer.wait(timeout=3)
