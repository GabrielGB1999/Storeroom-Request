import hmac
import json
import os
import threading
import sys
import uuid
from urllib.parse import quote

from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__, static_folder="static", static_url_path="")

PASSWORD = os.environ.get("STOREKEEPER_PASSWORD", "")
if PASSWORD == "change-me":  # the .env.example value
    sys.exit("Set a real STOREKEEPER_PASSWORD in .env")
DATA_FILE = os.environ.get("DATA_FILE", "/data/requests.json")
MAX_REQUESTS = 500
MAX_TEXT = 100
MAX_TOOLS = 50

lock = threading.Lock()  # waitress runs several threads
db = {}


def load():
    try:
        with open(DATA_FILE) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save():
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(db, f)
    os.replace(tmp, DATA_FILE)  # atomic: never a half-written file


def text(v):
    """Return a trimmed string of 1..MAX_TEXT chars, or None."""
    if isinstance(v, str) and 0 < len(v.strip()) <= MAX_TEXT:
        return v.strip()


def is_storekeeper():
    # The page sends encodeURIComponent(password), so headers stay ASCII-safe.
    # Compare bytes: compare_digest on str raises for non-ASCII text.
    expected = quote(PASSWORD, safe="!*'()").encode()
    return bool(PASSWORD) and hmac.compare_digest(
        request.headers.get("X-Auth", "").encode(), expected
    )


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.post("/submit_request")
def submit_request():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="No data provided"), 400
    name, course, sup = (text(data.get(k)) for k in ("name", "course", "supervisor"))
    tools = data.get("tools")
    if not (name and course and sup and isinstance(tools, list)
            and 0 < len(tools) <= MAX_TOOLS):
        return jsonify(error="Invalid data"), 400
    tools = [text(t) for t in tools]
    if None in tools:
        return jsonify(error="Invalid tool"), 400
    with lock:
        if len(db) >= MAX_REQUESTS:
            return jsonify(error="Queue full"), 429
        req_id = str(uuid.uuid4())
        db[req_id] = dict(id=req_id, name=name, course=course, supervisor=sup,
                          tools=tools, status="pending")
        save()
    return jsonify(id=req_id, message="Request received"), 200


@app.get("/get_requests")
def get_requests():
    if not is_storekeeper():
        return jsonify(error="Unauthorized"), 401
    with lock:
        return jsonify(list(db.values())), 200


@app.post("/update_status")
def update_status():
    if not is_storekeeper():
        return jsonify(error="Unauthorized"), 401
    data = request.get_json(silent=True) or {}
    req_id, status = data.get("id"), data.get("status")
    if status not in ("ready", "fulfilled"):
        return jsonify(error="Invalid status"), 400
    with lock:
        if req_id not in db:
            return jsonify(error="Request not found"), 404
        if status == "fulfilled":
            del db[req_id]
        else:
            db[req_id]["status"] = status
        save()
    return jsonify(message="Status updated"), 200


@app.post("/clear_all")
def clear_all():
    if not is_storekeeper():
        return jsonify(error="Unauthorized"), 401
    with lock:
        db.clear()
        save()
    return jsonify(message="Cleared"), 200


@app.get("/check_status/<req_id>")
def check_status(req_id):
    with lock:
        req = db.get(req_id)
    if req is None:
        # Cleared by the storekeeper, or lost in a restart: the server can't tell which.
        return jsonify(status="gone"), 404
    return jsonify(status=req["status"]), 200


db.update(load())

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=6868)  # dev only; Docker uses waitress
