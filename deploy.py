"""Windows Terraform provisioner: configure the three owned VMs with Ansible.

Initial SSH host keys must already be verified from each VM console and added
to the specified known_hosts. No private Windows SSH key leaves the host.
"""
from pathlib import Path
import json
import os
import shlex
import subprocess
import tarfile
import time

ROOT=Path(__file__).resolve().parent
KEY=Path(os.environ['LAB_SSH_KEY'])
KNOWN=Path(os.environ['LAB_KNOWN_HOSTS'])
SSH=['ssh','-i',str(KEY),'-o','BatchMode=yes','-o','ConnectTimeout=12',
     '-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+str(KNOWN)]
SCP=['scp','-i',str(KEY),'-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
     '-o','UserKnownHostsFile='+str(KNOWN)]
LB='192.168.204.86'
APPS=('192.168.204.87','192.168.204.88')
def remote(ip, command, capture=False, input=None):
    value=subprocess.run(SSH+['ubuntu@'+ip,command],input=input,
                         capture_output=capture,text=True,encoding='utf-8',errors='replace')
    if value.returncode:raise RuntimeError('SSH command failed on '+ip+'\n'+(value.stdout or '')+(value.stderr or ''))
    return value.stdout.strip() if capture else None
def copy(path,remote_path):
    subprocess.run(SCP+[str(path),'ubuntu@'+LB+':'+remote_path],check=True)

for ip in (LB,*APPS):remote(ip,'sudo cloud-init status --wait || test $? -eq 2')
remote(LB,'sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ansible openssl python3-venv tmux ttyd socat')
remote(LB,'sudo systemctl disable --now ttyd 2>/dev/null || true')
remote(LB,'install -d -m 700 ~/.ssh; test -f ~/.ssh/kt6_ansible || ssh-keygen -q -t ed25519 -N "" -f ~/.ssh/kt6_ansible')
public=remote(LB,'cat ~/.ssh/kt6_ansible.pub',capture=True)
assert public.startswith('ssh-ed25519 ')
for ip in APPS:
    remote(ip,'install -d -m 700 ~/.ssh; touch ~/.ssh/authorized_keys; chmod 600 ~/.ssh/authorized_keys; '
              'grep -qF '+shlex.quote(public)+' ~/.ssh/authorized_keys || printf "%s\\n" '+shlex.quote(public)+' >> ~/.ssh/authorized_keys')
trusted=[]
for line in KNOWN.read_text(encoding='utf-8').splitlines():
    if line.split(' ',1)[0] in APPS:trusted.append(line)
assert len(trusted)>=2,'App host keys must first be verified from console on Windows.'
remote(LB,'cat > ~/.ssh/known_hosts && chmod 600 ~/.ssh/known_hosts',input='\n'.join(trusted)+'\n')
archive=ROOT/'run/deployment.tar.gz'
archive.parent.mkdir(exist_ok=True)
with tarfile.open(archive,'w:gz') as package:
    for path in sorted((ROOT/'ansible').rglob('*')):
        if path.is_file() and path.name not in ('vault.yml','lab-ca.crt'):
            package.add(path,arcname=str(path.relative_to(ROOT)).replace('\\','/'))
    for name in ('bootstrap_control.py','verify.py','failover.py','inspect.sh'):
        package.add(ROOT/name,arcname=name)
copy(archive,'deployment.tar.gz')
remote(LB,'mkdir -p ~/kt6; tar -xzf ~/deployment.tar.gz -C ~/kt6; chmod 700 ~/kt6; '
          'cd ~/kt6 && python3 bootstrap_control.py && chmod 755 inspect.sh')
remote(LB,'cd ~/kt6/ansible && ansible-playbook --syntax-check site.yml --vault-password-file ~/kt6-private/vault-password')
remote(LB,'set -o pipefail; cd ~/kt6/ansible && ansible-playbook site.yml --vault-password-file ~/kt6-private/vault-password | tee ~/kt6-playbook.log')
remote(LB,'cd ~/kt6 && python3 verify.py && python3 failover.py')
print('Terraform provisioner: Ansible deployment and real application checks PASS.')

