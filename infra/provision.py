"""Terraform local-exec adapter for owned VMware VMs, using NoCloud seed."""
import sys,os,json,subprocess,hashlib,io,time,re
from pathlib import Path
sys.path.insert(0,'F:/B/Marina-Cloud456/tools/python-extra')
import pycdlib
R=Path('F:/B/Marina-Cloud456')
VMWARE=Path('F:/VMware/VMware Workstation')
BASE=R/'base/jammy-source.vmdk'
EXPECTED='607e6d09fadadb0d6ece83a267f08055a0dbd626cd1a5791243459e34807767a'
def run(args):
 p=subprocess.run([str(x) for x in args],capture_output=True,text=True,encoding='utf-8',errors='replace')
 if p.returncode:raise RuntimeError(p.stdout+p.stderr)
 return p.stdout
def create(spec):
 lab=spec['lab']; name=spec['name'];ip=spec['ip'];last=int(ip.split('.')[-1])
 assert lab in ('kt4','kt5','kt6') and re.fullmatch(r'[A-Za-z0-9-]+',name)
 folder=R/lab/'vms'/name;folder.mkdir(parents=True,exist_ok=True)
 marker=folder/'owned.json';vmx=folder/(name+'.vmx')
 if marker.exists():
  assert json.loads(marker.read_text())==spec,'Existing VM specification changed'
 else:
  assert not vmx.exists() and not (folder/'disk.vmdk').exists(),'Unowned VM'
  assert hashlib.sha256(BASE.read_bytes()).hexdigest()==EXPECTED,'Base SHA mismatch'
  run([VMWARE/'vmware-vdiskmanager.exe','-r',BASE,'-t','0',folder/'disk.vmdk'])
  run([VMWARE/'vmware-vdiskmanager.exe','-x',str(spec['disk'])+'GB',folder/'disk.vmdk'])
  pub=(R/'private/lab_ed25519.pub').read_text().strip()
  hosts='\n'.join(f'192.168.204.{n} ubuntu-{i}-tseplyaevam.mcs.local ubuntu-{i}-tseplyaevam' for i,n in enumerate([81,82,83],1))
  user=f'''#cloud-config
hostname: {name.lower()}
manage_etc_hosts: false
users:
  - name: ubuntu
    gecos: Lab administrator
    groups: [adm, sudo]
    shell: /bin/bash
    sudo: ALL=(ALL) NOPASSWD:ALL
    lock_passwd: true
    ssh_authorized_keys:
      - {pub}
ssh_pwauth: false
disable_root: true
growpart:
  mode: auto
  devices: ['/']
resize_rootfs: true
write_files:
  - path: /etc/hosts
    content: |
      127.0.0.1 localhost
      {ip} {name.lower()}
'''+''.join('      '+line+'\n' for line in hosts.splitlines())+'''runcmd:
  - [systemctl, enable, --now, ssh]
final_message: 'Local lab cloud-init complete'
'''
  network=f'''version: 2
ethernets:
  ens160:
    match:
      macaddress: "00:50:56:30:45:{last:02x}"
    set-name: ens160
    addresses: [{ip}/24]
    routes:
      - to: default
        via: 192.168.204.2
    nameservers:
      addresses: [192.168.204.2]
'''
  iso=pycdlib.PyCdlib();iso.new(interchange_level=3,joliet=3,vol_ident='cidata')
  for filename,content,short in [('user-data',user,'USERDATA.;1'),('meta-data',f'instance-id: cloud456-{lab}-{last}\nlocal-hostname: {name.lower()}\n','METADATA.;1'),('network-config',network,'NETWORK.;1')]:
   b=content.encode();iso.add_fp(io.BytesIO(b),len(b),iso_path='/'+short,joliet_path='/'+filename)
  iso.write(str(folder/'seed.iso'));iso.close()
  lines={'config.version':'8','virtualHW.version':'20','displayName':name,'guestOS':'ubuntu-64','memsize':str(spec['memory']),'numvcpus':str(spec['cpus']),
   'scsi0.present':'TRUE','scsi0.virtualDev':'lsilogic','scsi0:0.present':'TRUE','scsi0:0.fileName':'disk.vmdk',
   'ide1:0.present':'TRUE','ide1:0.deviceType':'cdrom-image','ide1:0.fileName':'seed.iso',
   'ethernet0.present':'TRUE','ethernet0.connectionType':'nat','ethernet0.virtualDev':'e1000','ethernet0.addressType':'static','ethernet0.address':f'00:50:56:30:45:{last:02x}',
   'serial0.present':'TRUE','serial0.fileType':'file','serial0.fileName':'serial.log','serial0.yieldOnMsrRead':'TRUE','uuid.action':'create','gui.applyHostDisplayScalingToGuest':'FALSE','tools.syncTime':'TRUE'}
  vmx.write_text('\n'.join(f'{k} = "{v}"' for k,v in lines.items())+'\n',encoding='utf-8')
  marker.write_text(json.dumps(spec,sort_keys=True),encoding='utf-8')
 running=run([VMWARE/'vmrun.exe','-T','ws','list']).lower()
 if vmx.name.lower() not in running:
  vmx.write_text(vmx.read_text(encoding='utf-8').replace('"vmxnet3"','"e1000"'),encoding='utf-8')
  print(run([VMWARE/'vmrun.exe','-T','ws','start',vmx,'nogui']))
 print(json.dumps({'vm':name,'ip':ip,'cpus':spec['cpus'],'memory_mib':spec['memory'],'disk_gib':spec['disk'],'vmx':str(vmx)}))
if __name__=='__main__':create(json.loads(os.environ['LAB_VM_SPEC']))
