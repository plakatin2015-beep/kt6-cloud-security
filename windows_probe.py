"""Independent Windows-client TCP checks; run after backend DB health passes."""
import socket,json,datetime
from pathlib import Path
facts={'checked_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'target':'192.168.204.86'}
with socket.create_connection(('192.168.204.86',443),timeout=5) as s:
 facts['source_ip']=s.getsockname()[0]
 assert facts['source_ip']=='192.168.204.1',facts
 facts['https_tcp_443']='connected'
try:
 with socket.create_connection(('192.168.204.86',3306),timeout=3) as s:
  raise AssertionError('MySQL reachable from Windows; firewall restriction failed')
except (socket.timeout,TimeoutError):
 facts['mysql_tcp_3306']='blocked_timeout'
except ConnectionRefusedError:
 raise AssertionError('MySQL refused connection; verify it is active before claiming firewall blocked it')
facts['verified']=True
p=Path(__file__).parent/'run/windows-network-probe.json';p.parent.mkdir(exist_ok=True)
p.write_text(json.dumps(facts,indent=2),encoding='utf-8')
print(json.dumps(facts,indent=2))
