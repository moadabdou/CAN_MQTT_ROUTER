"""Measure all nine requested CPU/RAM limits on production-image containers."""
import json
from pathlib import Path
import sys
import time
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests/integration'))
from container_backend import DockerSystem
from conftest import wait_for


def main():
    rows=[]
    for cpu in [1,.5,.25]:
        for memory in [128,64,32]:
            directory=ROOT/'.artifacts'/f'profile-{cpu}-{memory}-{uuid.uuid4().hex[:8]}'
            directory.mkdir(parents=True)
            system=DockerSystem(directory)
            system.limits=dict(NanoCpus=int(cpu*1e9),Memory=memory*1024*1024,MemorySwap=memory*1024*1024)
            try:
                system.start_broker(); system.subscribe(); system.start_gateway()
                wait_for(lambda:system.status('online'),description='profile online')
                configuration=system.engine.inspect(system.gateway.id)['HostConfig']
                assert configuration['NanoCpus']==int(cpu*1e9)
                assert configuration['Memory']==memory*1024*1024
                start=time.monotonic()
                for i in range(10000):
                    system.send((0x010,0x100,0x700)[i%3],i.to_bytes(4,'big'))
                    delay=start+(i+1)/1000-time.monotonic()
                    if delay>0:time.sleep(delay)
                stats=system.engine.request('GET',f'/containers/{system.gateway.id}/stats?stream=false&one-shot=true')
                result,shutdown=system.stop_gateway()
                row=dict(cpu=cpu,memory_mib=memory,injected=10000,elapsed_seconds=time.monotonic()-start,
                         shutdown_seconds=shutdown,observed_memory_bytes=stats.get('memory_stats',{}).get('usage'),
                         throttling=stats.get('cpu_stats',{}).get('throttling_data',{}),
                         image_id=system.engine.inspect(system.gateway.id)['Image'],
                         applied_limits={k:configuration[k] for k in ['NanoCpus','Memory','MemorySwap']},**result)
                row['pre_rx_loss']=10000-result['received']
                assert 0<=result['received']<=10000 and result['invariant']
                assert result['max_inflight']<=32
                assert not system.engine.inspect(system.gateway.id)['State']['OOMKilled']
                rows.append(row)
                (ROOT/'.artifacts/resource-profiles.json').write_text(json.dumps(rows,indent=2)+'\n')
                print(json.dumps(row),flush=True)
            finally:system.close()
    lines=['# Measured production gateway resource profiles','',
           '| CPU quota | RAM MiB | RX | Completed | Gateway drops | Pre-RX loss | QoS mean ms (0/1/2) |',
           '| --- | --- | --- | --- | --- | --- | --- |']
    for r in rows:
        lines.append(f"| {r['cpu']} | {r['memory_mib']} | {r['received']} | {r['completed']} | {r['dropped']} | {r['pre_rx_loss']} | {' / '.join(f'{v:.3f}' for v in r['latency_mean_ms'])} |")
    lines += ['', 'Each run injects 10,000 frames at 1,000/s. Limits apply to the actual gateway',
              'container, not the broker or test runner. Docker CPU quota is not an embedded',
              'clock-frequency model. Degraded performance is measured, not silently skipped.']
    (ROOT/'.artifacts/resource-profiles.md').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':main()
