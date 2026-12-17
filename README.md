# КТ 6. Конвергентная инфраструктура

Учебный проект по дисциплине «Безопасность облачных сервисов». Terraform создаёт три виртуальные машины Ubuntu 22.04 в VMware Workstation. Ansible настраивает HAProxy, два экземпляра Flask-приложения и MySQL 8. Пользователь обращается к HAProxy по HTTPS, а балансировщик передаёт запросы готовым бэкендам.

| Узел | Адрес в VMnet8 | Назначение |
| --- | --- | --- |
| LB | `192.168.204.86` | HAProxy, MySQL 8 и управление Ansible |
| App1 | `192.168.204.87` | Flask через Gunicorn |
| App2 | `192.168.204.88` | Flask через Gunicorn |

Схему можно открыть в draw.io из файла `КТ 6 — Локальная архитектура.drawio`. В локальном варианте используется VMware NAT и отдельный VMDK для каждой ВМ. MySQL установлен на LB. HTTPS использует лабораторную CA. При отказе LB или MySQL потребуется восстановление этой ВМ.

## Файлы проекта

- `infra/` — Terraform, адаптер VMware и пример переменных.
- `ansible/` — инвентарь, playbook и роли `hardening`, `mysql`, `backend`, `haproxy`.
- `upstream/` — исходное приложение из [mmumshad/simple-webapp-flask](https://github.com/mmumshad/simple-webapp-flask/tree/9cbf47d743437b09750fcb16548a382d2a3e37c1) с лицензией MIT. Отдельный `wsgi.py` добавляет `/healthz`, `/db-health` и заголовок `X-App-Node`.
- `deploy.py`, `bootstrap_control.py` — развёртывание через SSH и создание локальных секретов в Ansible Vault.
- `verify.py`, `failover.py`, `windows_probe.py` — проверки HTTPS, БД, переключения бэкенда и сетевых ограничений.

## Запуск локального стенда

Потребуются Windows, VMware Workstation с `vmrun.exe` и `vmware-vdiskmanager.exe`, Terraform 1.14.2 или новее, Python и клиент OpenSSH. В использованной конфигурации VMnet8 имеет сеть `192.168.204.0/24`, адрес Windows `.1` и шлюз `.2`. Адреса `.86`–`.88` должны быть свободны. Для установки пакетов гостевым системам нужен выход в интернет.

1. Скачайте [образ Ubuntu 22.04](https://cloud-images.ubuntu.com/jammy/20261109/jammy-server-cloudimg-amd64.vmdk) и сохраните его как `base/jammy-source.vmdk` в каталоге `R`, заданном в `infra/provision.py`. Адаптер сверяет SHA-256 `607e6d09fadadb0d6ece83a267f08055a0dbd626cd1a5791243459e34807767a`.
2. Укажите в `infra/provision.py` расположение рабочего каталога `R`, Python-зависимостей и VMware. Установите `pycdlib` по `infra/requirements.txt` в указанный каталог зависимостей либо в используемый Python. Сгенерируйте отдельную пару SSH-ключей для стенда. Поместите открытый ключ по пути `R/private/lab_ed25519.pub`. Заполните `infra/terraform.tfvars` из примера. Для автоматического подключения в учебной среде ключ должен быть доступен OpenSSH в пакетном режиме.
3. Из корня репозитория выполните в PowerShell:

   ```powershell
   terraform -chdir=infra init
   terraform -chdir=infra validate
   terraform -chdir=infra apply '-target=terraform_data.vm'
   ```

4. Дождитесь окончания cloud-init на всех ВМ. В консоли каждой машины либо в её `serial.log` проверьте открытый ключ SSH-сервера и его отпечаток. Добавьте подтверждённый ключ в файл `ssh_known_hosts_file` из `terraform.tfvars`. Для каждого узла используйте строку `IP ssh-ed25519 КЛЮЧ`. После этого запустите полное применение. Terraform вызовет Ansible и выполнит проверочные сценарии.

   ```powershell
   terraform -chdir=infra apply
   ```

   При первом запуске на LB генерируются собственная CA, сертификат и Vault. Для проверки HTTPS используйте публичный сертификат CA, сгенерированный на вашем стенде в `~/kt6/ansible/files/lab-ca.crt`.

## Результаты проверки

На стенде 10 HTTPS-запросов распределились поровну между App1 и App2. После остановки службы App1 все восемь проверочных запросов обслужил App2. После восстановления App1 снова отвечали оба узла. Оба бэкенда подключились к MySQL 8. С Windows доступ к порту 443 подтвердился, подключение к MySQL на порту 3306 завершилось по тайм-ауту.

На LB эти проверки можно повторить из каталога `~/kt6` командами `python3 verify.py` и `python3 failover.py`. Второй сценарий временно останавливает App1 и затем запускает его снова. Запускайте его на собственном учебном стенде.
