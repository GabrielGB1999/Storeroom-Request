import hmac
import json
import os
import secrets
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import quote

from flask import Flask, abort, after_this_request, jsonify, request, send_from_directory

app = Flask(__name__, static_folder="static", static_url_path="")

PASSWORD = os.environ.get("STOREKEEPER_PASSWORD", "")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")  # only admin can unblock
# "change-me" is the .env.example value
if "change-me" in (PASSWORD, ADMIN_PASSWORD) or (PASSWORD and PASSWORD == ADMIN_PASSWORD):
    sys.exit("Set different, real STOREKEEPER_PASSWORD and ADMIN_PASSWORD in .env")
DATA_FILE = os.environ.get("DATA_FILE", "/data/requests.json")
BLOCKS_FILE = os.environ.get("BLOCKS_FILE", os.path.join(os.path.dirname(DATA_FILE), "blocks.json"))
MACS_FILE = os.path.join(os.path.dirname(BLOCKS_FILE), "macs.json")
TRUSTED_FILE = os.path.join(os.path.dirname(BLOCKS_FILE), "trusted.json")
ARP_FILE = "/proc/net/arp"
COOKIE_AGE = 10 * 365 * 24 * 3600
# A MAC seen with this many different browser cookies is a shared device (a NAT
# Wi-Fi router), so it never blocks anyone. A student who clears cookies this
# many times also escapes the MAC match: the cookie is then the only identifier.
SHARED_MAC = 3
MAX_FAILS, FAIL_WINDOW = 10, 600  # wrong passwords per IP per 10 minutes
MAX_REQUESTS = 500
MAX_TEXT = 100
MAX_TOOLS = 50

lock = threading.Lock()  # waitress runs several threads
db = {}  # open requests
bans = {}  # every block ever made, kept forever (unblocking only marks it)
macs = {}  # mac -> up to SHARED_MAC cookie ids seen with it
fails = {}  # ip -> times of wrong passwords
trusted = set()  # device tokens of browsers that logged in correctly once


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, path)  # atomic: never a half-written file


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def text(v):
    """Return a trimmed string of 1..MAX_TEXT chars, or None."""
    if isinstance(v, str) and 0 < len(v.strip()) <= MAX_TEXT:
        return v.strip()


def authorized(password):
    ip, t = request.remote_addr, time.time()
    recent = [x for x in fails.get(ip, []) if x > t - FAIL_WINDOW]
    # A browser that already logged in is never locked out: behind a NAT router a
    # student's guesses share the storekeeper's IP.
    known = request.cookies.get("dev") in trusted
    if len(recent) >= MAX_FAILS and not known:
        abort(429)  # even a right password: otherwise guessing just continues
    # The page sends encodeURIComponent(password), so headers stay ASCII-safe.
    # Compare bytes: compare_digest on str raises for non-ASCII text.
    expected = quote(password, safe="!*'()").encode()
    ok = bool(password) and hmac.compare_digest(
        request.headers.get("X-Auth", "").encode(), expected
    )
    fails[ip] = recent if ok else recent + [t]
    if ok and not known:
        token = secrets.token_urlsafe(32)
        with lock:
            trusted.add(token)
            save(TRUSTED_FILE, sorted(trusted))

        @after_this_request
        def remember_device(resp):
            resp.set_cookie("dev", token, max_age=COOKIE_AGE, httponly=True, samesite="Lax")
            return resp
    return ok


def mac_of(ip):
    """MAC of a client from the kernel ARP table, or None.

    shortcut: only works for IPv4 clients on the same LAN segment as the server,
    and the container must use host networking. A router in between shows its own MAC.
    """
    try:
        with open(ARP_FILE) as f:
            for line in f.read().splitlines()[1:]:
                p = line.split()
                if len(p) > 3 and p[0] == ip and p[3] != "00:00:00:00:00:00":
                    return p[3]
    except OSError:
        pass


def valid_sid(v):
    try:
        return str(uuid.UUID(v))
    except (ValueError, TypeError):
        return None


def find_ban(sid, mac):
    """Active block for this browser cookie or this MAC. IP alone is not used:
    DHCP hands the same address to someone else later."""
    for b in bans.values():
        if not b["unblocked_at"] and (
            (sid and b["sid"] == sid)
            or (mac and b["mac"] == mac and len(macs.get(mac, [])) < SHARED_MAC)
        ):
            return b


def public(ban):
    return {k: ban[k] for k in ("id", "mac", "ip")}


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
    sid = valid_sid(request.cookies.get("sid")) or str(uuid.uuid4())
    ip = request.remote_addr
    mac = mac_of(ip)
    with lock:
        seen = macs.setdefault(mac, []) if mac else []
        if mac and sid not in seen and len(seen) < SHARED_MAC:
            seen.append(sid)
            save(MACS_FILE, macs)
        ban = find_ban(sid, mac)
        if ban:
            return jsonify(error="Blocked", ban=public(ban)), 403
        if len(db) >= MAX_REQUESTS:
            return jsonify(error="Queue full"), 429
        req_id = str(uuid.uuid4())
        db[req_id] = dict(id=req_id, name=name, course=course, supervisor=sup,
                          tools=tools, status="pending", sid=sid, ip=ip, mac=mac, at=now())
        save(DATA_FILE, db)
    resp = jsonify(id=req_id, message="Request received")
    resp.set_cookie("sid", sid, max_age=COOKIE_AGE, httponly=True, samesite="Lax")
    return resp, 200


@app.get("/me")
def me():
    with lock:
        # Cookie only: a device that never sent a request (the storekeeper's
        # screen on the same Wi-Fi) must not be covered. MAC is checked on submit.
        ban = find_ban(valid_sid(request.cookies.get("sid")), None)
    return jsonify(blocked=bool(ban), ban=ban and public(ban))


@app.get("/get_requests")
def get_requests():
    if not authorized(PASSWORD):
        return jsonify(error="Unauthorized"), 401
    with lock:
        return jsonify(list(db.values())), 200


@app.post("/update_status")
def update_status():
    if not authorized(PASSWORD):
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
        save(DATA_FILE, db)
    return jsonify(message="Status updated"), 200


@app.post("/block")
def block():
    if not authorized(PASSWORD):
        return jsonify(error="Unauthorized"), 401
    data = request.get_json(silent=True) or {}
    with lock:
        r = db.get(data.get("id"))
        if r is None:
            return jsonify(error="Request not found"), 404
        # Already blocked (same person, another open request): just clear this one.
        ban = find_ban(r.get("sid"), r.get("mac"))
        if not ban:
            bid = f"B{len(bans) + 1:04d}"  # records are never deleted, so this is unique
            bans[bid] = dict(
                id=bid, request_id=r["id"], name=r["name"], course=r["course"],
                supervisor=r["supervisor"], tools=r["tools"], sid=r.get("sid"),
                ip=r.get("ip"), mac=r.get("mac"), at=r.get("at"),
                blocked_at=now(), unblocked_at=None,
            )
            ban = bans[bid]
            save(BLOCKS_FILE, bans)  # evidence first: a crash here only leaves a harmless extra request
        del db[r["id"]]
        save(DATA_FILE, db)
    return jsonify(ban=public(ban)), 200


@app.get("/bans")
def list_bans():
    if not authorized(ADMIN_PASSWORD):
        return jsonify(error="Unauthorized"), 401
    with lock:
        return jsonify(sorted(bans.values(), key=lambda b: b["blocked_at"], reverse=True))


@app.post("/unblock")
def unblock():
    if not authorized(ADMIN_PASSWORD):
        return jsonify(error="Unauthorized"), 401
    data = request.get_json(silent=True) or {}
    with lock:
        ban = bans.get(data.get("id"))
        if ban is None:
            return jsonify(error="Block not found"), 404
        ban["unblocked_at"] = ban["unblocked_at"] or now()
        save(BLOCKS_FILE, bans)
    return jsonify(message="Unblocked"), 200


@app.post("/clear_all")
def clear_all():
    if not authorized(PASSWORD):
        return jsonify(error="Unauthorized"), 401
    with lock:
        db.clear()
        save(DATA_FILE, db)
    return jsonify(message="Cleared"), 200


@app.get("/check_status/<req_id>")
def check_status(req_id):
    with lock:
        req = db.get(req_id)
    if req is None:
        # Cleared by the storekeeper, or lost in a restart: the server can't tell which.
        return jsonify(status="gone"), 404
    return jsonify(status=req["status"]), 200


db.update(load(DATA_FILE))
bans.update(load(BLOCKS_FILE))
macs.update(load(MACS_FILE))
trusted.update(load(TRUSTED_FILE))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=6868)  # dev only; Docker uses waitress
