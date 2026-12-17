"""Lab extension; upstream app.py is retained without edits.

Upstream provides only '/' and '/how-are-you'. These separate endpoints add
readiness and an explicit MySQL connectivity demonstration for this lab.
"""
import os
import socket
import pymysql
from flask import jsonify
from app import app


@app.after_request
def identify_node(response):
    response.headers['X-App-Node'] = socket.gethostname()
    return response


@app.get('/healthz')
def healthz():
    return jsonify(status='ready', node=socket.gethostname())


@app.get('/db-health')
def db_health():
    try:
        with pymysql.connect(
            host=os.environ['DB_HOST'], user=os.environ['DB_USER'],
            password=os.environ['DB_PASSWORD'], database=os.environ['DB_NAME'],
            connect_timeout=3, read_timeout=3, write_timeout=3,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT value FROM lab_status WHERE name=%s", ('deployment',))
                marker = cursor.fetchone()[0]
                cursor.execute('SELECT VERSION()')
                version = cursor.fetchone()[0]
        return jsonify(status='ok', node=socket.gethostname(),
                       database_marker=marker, mysql_version=version)
    except (pymysql.MySQLError, KeyError, TypeError):
        # Do not expose credentials, SQL details or stack traces to HTTP clients.
        return jsonify(status='unavailable', node=socket.gethostname()), 503

