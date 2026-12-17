"""Runs as root over the local MySQL Unix socket; credentials arrive via env."""
import os
import pymysql

password = os.environ['KT6_DB_PASSWORD']
assert len(password) >= 24 and password.isalnum()
with pymysql.connect(user='root', unix_socket='/var/run/mysqld/mysqld.sock',
                     autocommit=True) as db:
    with db.cursor() as sql:
        sql.execute('CREATE DATABASE IF NOT EXISTS webapp CHARACTER SET utf8mb4')
        sql.execute('CREATE TABLE IF NOT EXISTS webapp.lab_status '
                    '(name VARCHAR(32) PRIMARY KEY, value VARCHAR(128) NOT NULL)')
        sql.execute('INSERT INTO webapp.lab_status(name,value) VALUES(%s,%s) '
                    'ON DUPLICATE KEY UPDATE value=VALUES(value)',
                    ('deployment', 'KT6-local-MySQL8'))
        for address in ('192.168.204.87', '192.168.204.88'):
            sql.execute('CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s',
                        ('webapp', address, password))
            sql.execute('ALTER USER %s@%s IDENTIFIED BY %s',
                        ('webapp', address, password))
            sql.execute('GRANT SELECT ON webapp.lab_status TO %s@%s', ('webapp', address))
print('MySQL database, read-only application accounts and marker configured.')

