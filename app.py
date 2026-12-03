
import os
import pymysql
from flask import Flask, jsonify

app = Flask(__name__)

@app.route("/health")
def health():
    return jsonify(
        status="ok",
        server="aws-docker-app",
        release="v2"
    )

@app.route("/servers")
def servers():
    try:
        conn = pymysql.connect(
            host=os.environ["DB_HOST"],
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            database=os.environ["DB_NAME"],
            connect_timeout=5,
            cursorclass=pymysql.cursors.DictCursor
        )
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT id, hostname, status FROM servers")
                data = cursor.fetchall()
        finally:
            conn.close()
        return jsonify(data)
    except Exception:
        app.logger.exception("Database query failed")
        return jsonify(error="Database unavailable"), 503
