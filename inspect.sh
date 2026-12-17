#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
appssh() { ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -i "$HOME/.ssh/kt6_ansible" "ubuntu@$1" "set -euo pipefail; $2"; }
case "${1:-nodes}" in
  nodes)
    hostname; . /etc/os-release; echo "$PRETTY_NAME"; ip -br -4 addr show ens160; nproc; free -m; lsblk -o NAME,SIZE,TYPE,MOUNTPOINTS
    for ip in 192.168.204.87 192.168.204.88; do appssh "$ip" 'hostname; nproc; free -m; lsblk -dn -o NAME,SIZE,TYPE'; done
    ;;
  ansible)
    ansible --version | head -n 4
    cd ansible
    ansible-inventory --graph
    ansible all -m ping
    ;;
  playbook)
    tail -n 16 "$HOME/kt6-playbook.log"
    ;;
  source)
    for ip in 192.168.204.87 192.168.204.88; do
      appssh "$ip" 'hostname; sudo git -C /opt/kt6-webapp/source rev-parse HEAD; sha256sum /opt/kt6-webapp/source/app.py; /opt/kt6-webapp/venv/bin/pip show Flask gunicorn PyMySQL | grep -E "^(Name|Version):"'
    done
    echo 'Original app.py on app1 (same hash on both nodes):'
    appssh 192.168.204.87 'cat /opt/kt6-webapp/source/app.py'
    ;;
  services)
    systemctl is-active haproxy mysql fail2ban
    sudo haproxy -c -f /etc/haproxy/haproxy.cfg
    for ip in 192.168.204.87 192.168.204.88; do
      appssh "$ip" 'hostname; systemctl is-active kt6-webapp; systemctl show kt6-webapp -p User -p AmbientCapabilities -p NoNewPrivileges -p ProtectSystem; curl -fsS http://127.0.0.1/healthz; echo'
    done
    ;;
  haproxy)
    sudo sed -n '12,70p' /etc/haproxy/haproxy.cfg
    printf 'show stat\n' | sudo socat - /run/haproxy/admin.sock | cut -d, -f1,2,18
    ;;
  tls)
    openssl x509 -in ansible/files/lab-ca.crt -noout -subject -dates -fingerprint -sha256
    echo | openssl s_client -connect 192.168.204.86:443 -servername kt6.lab -verify_hostname kt6.lab -CAfile ansible/files/lab-ca.crt 2>/dev/null | grep -E '(subject=|issuer=|Verification:|Verify return code:|Protocol|Cipher)'
    curl --noproxy '*' --cacert ansible/files/lab-ca.crt --resolve kt6.lab:443:192.168.204.86 -sSI https://kt6.lab/ | head -n 8
    curl --noproxy '*' -sSI http://192.168.204.86/ | head -n 5
    ;;
  requests)
    python3 verify.py
    ;;
  database)
    sudo mysql -NBe "SELECT VERSION(); SELECT @@bind_address, @@innodb_buffer_pool_size, @@max_connections; SELECT user,host FROM mysql.user WHERE user='webapp'; SELECT * FROM webapp.lab_status; SHOW GRANTS FOR 'webapp'@'192.168.204.87'; SHOW GRANTS FOR 'webapp'@'192.168.204.88';"
    sudo ss -lntp | grep -E '(:3306|:33060)[[:space:]]'
    ;;
  failover)
    python3 failover.py
    printf 'show stat\n' | sudo socat - /run/haproxy/admin.sock | cut -d, -f1,2,18
    ;;
  firewall)
    hostname; sudo ufw status verbose
    for ip in 192.168.204.87 192.168.204.88; do appssh "$ip" 'hostname; sudo ufw status verbose'; done
    ;;
  ssh)
    hostname; sudo sshd -T | grep -E '^(passwordauthentication|kbdinteractiveauthentication|permitrootlogin|pubkeyauthentication|maxauthtries) '
    for ip in 192.168.204.87 192.168.204.88; do appssh "$ip" "hostname; sudo sshd -T | grep -E '^(passwordauthentication|kbdinteractiveauthentication|permitrootlogin|pubkeyauthentication|maxauthtries) '"; done
    ;;
  fail2ban)
    sudo fail2ban-client status sshd
    echo 'Administrative ban of documentation-only address 192.0.2.123; not a simulated real attack.'
    trap 'sudo fail2ban-client set sshd unbanip 192.0.2.123 >/dev/null' EXIT
    sudo fail2ban-client set sshd banip 192.0.2.123
    sudo fail2ban-client status sshd
    sudo ufw status | grep 192.0.2.123
    sudo fail2ban-client set sshd unbanip 192.0.2.123
    trap - EXIT
    ;;
  vault)
    head -n 1 ansible/vault.yml
    stat -c '%a %n' ansible/vault.yml "$HOME/kt6-private/vault-password" "$HOME/.ssh/kt6_ansible"
    sudo stat -c '%a %n' /etc/haproxy/certs/kt6.pem
    echo 'Vault password and TLS private key content are deliberately not printed.'
    for ip in 192.168.204.87 192.168.204.88; do appssh "$ip" 'hostname; sudo stat -c "%a %U:%G %n" /etc/kt6-webapp.env'; done
    ;;
  isolation)
    echo 'LB -> app1 HTTP is permitted:'
    curl --noproxy '*' -fsS --max-time 4 http://192.168.204.87/healthz; echo
    echo 'app2 -> app1 HTTP must be denied (app1 accepts only LB):'
    appssh 192.168.204.88 'if curl --noproxy "*" -fsS --connect-timeout 3 --max-time 4 http://192.168.204.87/healthz; then echo "ERROR: unexpected access"; exit 1; else echo "Denied as expected"; fi'
    ;;
  final)
    python3 verify.py
    sha256sum ansible/site.yml ansible/roles/haproxy/templates/haproxy.cfg.j2 ansible/roles/backend/files/wsgi.py
    ;;
  *) echo 'Unknown inspection mode' >&2; exit 2;;
esac

