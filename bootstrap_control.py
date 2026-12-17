"""Run on the owned LB; create Vault data without printing any secret.

This utility generates a lab-only CA and server certificate. It never requests
a Let's Encrypt certificate. The Vault password remains outside the project.
"""
from pathlib import Path
import json
import os
import secrets
import subprocess

ROOT = Path(__file__).resolve().parent
PRIVATE = Path.home() / 'kt6-private'
PRIVATE.mkdir(mode=0o700, exist_ok=True)
PRIVATE.chmod(0o700)
VAULT_PASSWORD = PRIVATE / 'vault-password'
if not VAULT_PASSWORD.exists():
    VAULT_PASSWORD.write_text(secrets.token_urlsafe(40) + '\n')
VAULT_PASSWORD.chmod(0o600)

def run(*arguments):
    subprocess.run(arguments, check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.PIPE)

vault = ROOT / 'ansible/vault.yml'
ca_public = ROOT / 'ansible/files/lab-ca.crt'
ca_public.parent.mkdir(parents=True, exist_ok=True)
if vault.exists():
    assert vault.read_text().startswith('$ANSIBLE_VAULT;1.1;AES256')
    if not ca_public.exists():
        retained = PRIVATE / 'ca.crt'
        assert retained.is_file(), 'Public CA missing; do not generate a mismatched CA.'
        ca_public.write_text(retained.read_text())
    for name in ('ca.key','server.key','server.csr','server.crt','server.ext','ca.srl'):
        (PRIVATE/name).unlink(missing_ok=True)
    print('Existing encrypted Vault and public CA retained; no secret displayed.')
else:
    ca_key, ca_cert = PRIVATE/'ca.key', PRIVATE/'ca.crt'
    server_key, request, server_cert = PRIVATE/'server.key', PRIVATE/'server.csr', PRIVATE/'server.crt'
    extension = PRIVATE / 'server.ext'
    extension.write_text('basicConstraints=critical,CA:FALSE\n'
                         'keyUsage=critical,digitalSignature,keyEncipherment\n'
                         'extendedKeyUsage=serverAuth\n'
                         'subjectAltName=DNS:kt6.lab,IP:192.168.204.86\n')
    run('openssl','req','-x509','-newkey','rsa:3072','-nodes','-sha256',
        '-days','365','-subj','/CN=KT6 Local Lab CA',
        '-addext','basicConstraints=critical,CA:TRUE',
        '-addext','keyUsage=critical,keyCertSign,cRLSign',
        '-keyout',str(ca_key),'-out',str(ca_cert))
    run('openssl','req','-new','-newkey','rsa:2048','-nodes','-sha256',
        '-subj','/CN=kt6.lab','-keyout',str(server_key),'-out',str(request))
    run('openssl','x509','-req','-in',str(request),'-CA',str(ca_cert),
        '-CAkey',str(ca_key),'-CAcreateserial','-days','90','-sha256',
        '-extfile',str(extension),'-out',str(server_cert))
    for path in PRIVATE.iterdir():
        if path.is_file():path.chmod(0o600)
    data = {'vault_db_password': secrets.token_hex(24),
            'vault_server_pem': server_key.read_text()+server_cert.read_text(),
            'vault_ca_private_key': ca_key.read_text()}
    vault.write_text(json.dumps(data))
    vault.chmod(0o600)
    try:
        run('ansible-vault','encrypt','--vault-password-file',str(VAULT_PASSWORD),str(vault))
        assert vault.read_text().startswith('$ANSIBLE_VAULT;1.1;AES256')
    except Exception:
        vault.unlink(missing_ok=True)
        raise
    ca_public.write_text(ca_cert.read_text())
    for path in (ca_key, server_key, request, server_cert, extension, PRIVATE/'ca.srl'):
        path.unlink(missing_ok=True)
    print('Vault AES256 created. Public local CA exported. Plaintext key files removed.')

