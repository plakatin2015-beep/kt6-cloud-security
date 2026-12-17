"""Stop one app, observe HAProxy routing, then restore it even after a failure."""
from pathlib import Path
import json
import csv
import io
import ssl
import subprocess
import time
import urllib.request
ROOT=Path(__file__).resolve().parent
SSH=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-i',str(Path.home()/'.ssh/kt6_ansible'),'ubuntu@192.168.204.87']
context=ssl.create_default_context(cafile=str(ROOT/'ansible/files/lab-ca.crt'))
def command(action):subprocess.run(SSH+['sudo systemctl '+action+' kt6-webapp'],check=True)
def wait_state(expected):
    for _ in range(45):
        value=subprocess.run(['sudo','socat','-','/run/haproxy/admin.sock'],input='show stat\n',
                             capture_output=True,text=True,check=True).stdout
        for row in csv.reader(io.StringIO(value)):
            if len(row)>17 and row[0]=='flask_nodes' and row[1]=='app1' and row[17]==expected:
                print('HAProxy app1 health state:',expected)
                return
        time.sleep(1)
    raise TimeoutError('HAProxy did not reach '+expected)
def nodes(count):
    result=[]
    for _ in range(count):
        with urllib.request.urlopen('https://192.168.204.86/',context=context,timeout=5) as response:
            assert response.read()==b'Welcome!'
            result.append(response.headers['X-App-Node'])
    return result
try:
    command('stop');wait_state('DOWN')
    degraded=nodes(8)
    print('app1 stopped; eight successful HTTPS requests:',degraded)
    assert set(degraded)=={'ubuntu-app2-tseplyaevam'}
finally:
    command('start')
wait_state('UP')
restored=nodes(8)
print('app1 restored; eight successful HTTPS requests:',restored)
assert set(restored)=={'ubuntu-app1-tseplyaevam','ubuntu-app2-tseplyaevam'}
print('Single application-node failure and recovery: PASS')
print('LB and MySQL remain single points of failure in this local lab.')

