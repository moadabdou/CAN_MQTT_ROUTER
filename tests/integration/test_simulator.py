import json
import subprocess
import sys

from conftest import ROOT, wait_for
from test_gateway import boot


def test_simulator_load_and_replay(system):
    s = system
    boot(s)
    result = subprocess.run([sys.executable, "-m", "simulator.simulator", "load",
                             "--count", "60", "--rate", "200"], cwd=ROOT,
                            capture_output=True, text=True, timeout=5, check=True)
    assert json.loads(result.stdout)["sent"] == 60
    wait_for(lambda: len(s.data()) == 60)
    assert len({json.loads(m[1])["data"] for m in s.data()}) == 60
    subprocess.run([sys.executable, "-m", "simulator.simulator", "replay",
                    "--trace", "simulator/traces/demo.jsonl"], cwd=ROOT,
                   capture_output=True, timeout=5, check=True)
    wait_for(lambda: len(s.data()) == 65)
    s.stop_gateway()
