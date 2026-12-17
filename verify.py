"""Real LB-side HTTPS, balancing and MySQL verification; no credentials printed."""
from pathlib import Path
from collections import Counter
import json
import ssl
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parent
CONTEXT = ssl.create_default_context(cafile=str(ROOT/'ansible/files/lab-ca.crt'))
def request(path):
    with urllib.request.urlopen('https://192.168.204.86'+path, context=CONTEXT, timeout=5) as response:
        return response.status, response.read().decode(), response.headers['X-App-Node']

counts=Counter()
for _ in range(10):
    status, body, node=request('/')
    assert status==200 and body=='Welcome!'
    counts[node]+=1
print('Ten real HTTPS requests:',dict(counts))
assert counts=={'ubuntu-app1-tseplyaevam':5,'ubuntu-app2-tseplyaevam':5},counts
status, body, node=request('/how-are-you')
assert status==200 and body=='I am good, how about you?'
print('Unchanged upstream routes: PASS')
database_nodes=set()
for _ in range(4):
    status, body, node=request('/db-health')
    data=json.loads(body)
    assert status==200 and data['status']=='ok'
    assert data['database_marker']=='KT6-local-MySQL8' and data['mysql_version'].startswith('8.')
    database_nodes.add(node)
    print('Separate DB health extension:',json.dumps(data,sort_keys=True))
assert database_nodes=={'ubuntu-app1-tseplyaevam','ubuntu-app2-tseplyaevam'}
print('TLS with CA verification, round robin and MySQL8 connectivity: PASS')

