"""Run the common acceptance suite against actual production-image containers.

Only containers with this isolated test-project label may be controlled/removed.
The Docker socket is mounted only in the transient integration runner.
"""
import http.client
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import time
import urllib.parse
import uuid

from conftest import ROOT, System, wait_for

LABEL = 'can-mqtt.test-project'


class UnixConnection(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__('localhost',timeout=15)
        self.path=path
    def connect(self):
        self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


class Engine:
    def __init__(self, project, namespace):
        assert re.fullmatch(r'cmq[a-z0-9_-]+',project), project
        self.project=project; self.namespace=namespace
        self.socket=os.environ.get('DOCKER_SOCKET','/var/run/docker.sock')
        self.version=''
        self.version='/v'+self.request('GET','/version')['ApiVersion']
        bus=self.request('GET',f'/containers/{namespace}/json')
        labels=bus['Config'].get('Labels',{})
        assert labels.get('com.docker.compose.project')==project
        assert labels.get('com.docker.compose.service')=='can-bus'
    def request(self, method, path, data=None, raw=False):
        connection=UnixConnection(self.socket)
        body=None if data is None else json.dumps(data).encode()
        try:
            connection.request(method,self.version+path,body=body,
                               headers={'Content-Type':'application/json'})
            response=connection.getresponse(); payload=response.read()
            if response.status>=400:
                raise RuntimeError(f'Docker {method} {path}: {response.status}: {payload.decode()}')
            return payload if raw else json.loads(payload) if payload else None
        finally:
            connection.close()
    def inspect(self, identifier):
        data=self.request('GET',f'/containers/{identifier}/json')
        assert data['Config'].get('Labels',{}).get(LABEL)==self.project, 'refusing unrelated container'
        return data
    def create(self,image,environment,command=None,user='10001:10001',binds=None,limits=None):
        assert re.fullmatch(r'sha256:[0-9a-f]{64}',image), image
        host=dict(NetworkMode='container:'+self.namespace,CapDrop=['ALL'],
                  SecurityOpt=['no-new-privileges:true'],ReadonlyRootfs=True)
        if binds: host['Binds']=binds
        if limits: host.update(limits)
        config=dict(Image=image,User=user,Env=[k+'='+str(v) for k,v in environment.items()],
                    Labels={LABEL:self.project},HostConfig=host)
        if command is not None: config['Cmd']=command
        name=self.project+'-'+uuid.uuid4().hex[:12]
        identifier=self.request('POST','/containers/create?'+urllib.parse.urlencode({'name':name}),config)['Id']
        self.request('POST',f'/containers/{identifier}/start')
        return identifier
    def logs(self,identifier,stderr=False):
        self.inspect(identifier)
        raw=self.request('GET',f'/containers/{identifier}/logs?stdout={int(not stderr)}&stderr={int(stderr)}',raw=True)
        result=[]; position=0
        while position+8<=len(raw):
            size=int.from_bytes(raw[position+4:position+8],'big')
            result.append(raw[position+8:position+8+size]); position+=8+size
        return b''.join(result).decode(errors='replace')
    def remove(self,identifier):
        self.inspect(identifier)
        self.request('DELETE',f'/containers/{identifier}?force=true&v=true')


class ContainerProcess:
    def __init__(self, engine, identifier, stdout, stderr=None):
        self.engine=engine; self.id=identifier; self.stdout=stdout; self.stderr=stderr
    def poll(self):
        state=self.engine.inspect(self.id)['State']
        return None if state['Running'] else state['ExitCode']
    def sync_logs(self):
        out=self.engine.logs(self.id)
        err=self.engine.logs(self.id,stderr=True)
        self.stdout.write_text(out if self.stderr else out+err)
        if self.stderr: self.stderr.write_text(err)
    def wait(self,timeout=None):
        deadline=time.monotonic()+(timeout or 30)
        while time.monotonic()<deadline:
            code=self.poll()
            if code is not None: self.sync_logs(); return code
            time.sleep(.02)
        raise subprocess.TimeoutExpired(['container',self.id],timeout)
    def send_signal(self,number):
        if self.poll() is not None: return
        self.engine.request('POST',f'/containers/{self.id}/kill?'+urllib.parse.urlencode({'signal':signal.Signals(number).name}))
    def terminate(self): self.send_signal(signal.SIGTERM)
    def kill(self): self.send_signal(signal.SIGKILL)


class DockerSystem(System):
    def __init__(self,directory):
        self.engine=Engine(os.environ['TEST_PROJECT'],os.environ['CAN_BUS_CONTAINER'])
        self.containers=[]
        self.limits={}
        super().__init__(directory)
    def start_broker(self):
        relative=self.config.relative_to(ROOT/'.artifacts')
        host=(Path(os.environ['ARTIFACT_HOST_DIR'])/relative).resolve()
        artifact_root=Path(os.environ['ARTIFACT_HOST_DIR']).resolve()
        assert host.is_relative_to(artifact_root)
        identifier=self.engine.create(os.environ['BROKER_TEST_IMAGE'],{},
            ['mosquitto','-c','/mosquitto/config/test.conf'],user='mosquitto',
            binds=[str(host)+':/mosquitto/config/test.conf:ro'])
        self.broker=ContainerProcess(self.engine,identifier,self.directory/'broker.log')
        self.containers.append(self.broker)
        def ready():
            assert self.broker.poll() is None, 'broker exited'
            try:
                with socket.create_connection(('127.0.0.1',self.port),timeout=.1): return True
            except OSError: return False
        wait_for(ready,description='container broker listener')
    def start_gateway(self,**settings):
        environment=dict(CAN_INTERFACE=self.interface,MQTT_HOST='127.0.0.1',MQTT_PORT=self.port,
            MQTT_CLIENT_ID=self.client_id,MQTT_KEEPALIVE=5,METRICS_BIND='127.0.0.1',METRICS_PORT=self.metrics_port)
        environment.update(settings)
        identifier=self.engine.create(os.environ['GATEWAY_TEST_IMAGE'],environment,limits=self.limits)
        self.gateway=ContainerProcess(self.engine,identifier,self.gateway_log,self.directory/'gateway.stderr')
        self.containers.append(self.gateway)
    def metrics(self,final=False):
        if self.gateway: self.gateway.sync_logs()
        return super().metrics(final)
    def close(self):
        try:
            super().close()
        finally:
            for container in self.containers:
                try:
                    container.sync_logs()
                    copy=self.directory/(container.stdout.stem+'-'+container.id[:12]+'.log')
                    copy.write_text(container.stdout.read_text())
                finally:
                    self.engine.remove(container.id)
