import app as a
import pytest

GOOD = dict(name="Ann", course="Mech", supervisor="Bob", tools=["hammer"])
AUTH = {"X-Auth": "pw"}
ADMIN = {"X-Auth": "admin"}
MAC = "aa:bb:cc:dd:ee:ff"
ARP = "IP address       HW type     Flags       HW address            Mask     Device\n{}\n"


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(a, "PASSWORD", "pw")
    monkeypatch.setattr(a, "ADMIN_PASSWORD", "admin")
    monkeypatch.setattr(a, "DATA_FILE", str(tmp_path / "r.json"))
    monkeypatch.setattr(a, "BLOCKS_FILE", str(tmp_path / "b.json"))
    monkeypatch.setattr(a, "db", {})
    monkeypatch.setattr(a, "bans", {})
    monkeypatch.setattr(a, "macs", {})
    monkeypatch.setattr(a, "fails", {})
    monkeypatch.setattr(a, "trusted", set())
    monkeypatch.setattr(a, "TRUSTED_FILE", str(tmp_path / "t.json"))
    monkeypatch.setattr(a, "MACS_FILE", str(tmp_path / "m.json"))
    monkeypatch.setattr(a, "ARP_FILE", str(tmp_path / "arp"))
    set_mac(tmp_path, MAC)
    return a.app.test_client()


def set_mac(tmp_path, mac):
    (tmp_path / "arp").write_text(ARP.format(f"127.0.0.1 0x1 0x2 {mac} * eth0"))


def test_full_flow(c):
    rid = c.post("/submit_request", json=GOOD).json["id"]
    assert c.get("/check_status/" + rid).json["status"] == "pending"
    assert c.get("/get_requests", headers=AUTH).json[0]["id"] == rid
    c.post("/update_status", json=dict(id=rid, status="ready"), headers=AUTH)
    assert c.get("/check_status/" + rid).json["status"] == "ready"
    c.post("/update_status", json=dict(id=rid, status="fulfilled"), headers=AUTH)
    assert c.get("/check_status/" + rid).status_code == 404
    # second Clear on the same id is a clean 404, not a crash
    r = c.post("/update_status", json=dict(id=rid, status="fulfilled"), headers=AUTH)
    assert r.status_code == 404


def test_auth_required(c):
    assert c.get("/get_requests").status_code == 401
    assert c.get("/get_requests", headers={"X-Auth": "no"}).status_code == 401
    assert c.post("/update_status", json=dict(id="x", status="ready")).status_code == 401


@pytest.mark.parametrize("bad", [
    {}, dict(GOOD, tools="hammer"), dict(GOOD, tools=[]), dict(GOOD, name=""),
    dict(GOOD, name="x" * 101), dict(GOOD, tools=[1]), dict(GOOD, course=None),
])
def test_bad_payload(c, bad):
    assert c.post("/submit_request", json=bad).status_code == 400


def test_survives_restart(c):
    rid = c.post("/submit_request", json=GOOD).json["id"]
    a.db.clear()
    a.db.update(a.load(a.DATA_FILE))  # what happens at startup
    assert a.db[rid]["name"] == "Ann"


def test_queue_cap(c, monkeypatch):
    monkeypatch.setattr(a, "MAX_REQUESTS", 2)
    codes = [c.post("/submit_request", json=GOOD).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_non_ascii_password(c, monkeypatch):
    monkeypatch.setattr(a, "PASSWORD", "contraseña")
    ok = {"X-Auth": "contrase%C3%B1a"}  # what encodeURIComponent sends
    assert c.get("/get_requests", headers=ok).status_code == 200
    assert c.get("/get_requests", headers={"X-Auth": "contraseña"}).status_code == 401


def test_clear_all(c):
    c.post("/submit_request", json=GOOD)
    assert c.post("/clear_all").status_code == 401
    assert c.post("/clear_all", headers=AUTH).status_code == 200
    assert c.get("/get_requests", headers=AUTH).json == []


def test_records_ip_mac_cookie(c):
    r = c.post("/submit_request", json=GOOD)
    assert "sid=" in r.headers["Set-Cookie"] and "HttpOnly" in r.headers["Set-Cookie"]
    req = c.get("/get_requests", headers=AUTH).json[0]
    assert (req["ip"], req["mac"]) == ("127.0.0.1", MAC)
    assert req["sid"] == c.get_cookie("sid").value


def test_mac_of_parsing(tmp_path, monkeypatch):
    f = tmp_path / "arp"
    f.write_text(ARP.format("10.0.0.5 0x1 0x0 00:00:00:00:00:00 * eth0\n10.0.0.6 0x1 0x2 " + MAC + " * eth0"))
    monkeypatch.setattr(a, "ARP_FILE", str(f))
    assert a.mac_of("10.0.0.6") == MAC
    assert a.mac_of("10.0.0.5") is None  # incomplete entry
    assert a.mac_of("10.0.0.9") is None
    monkeypatch.setattr(a, "ARP_FILE", str(tmp_path / "missing"))
    assert a.mac_of("10.0.0.6") is None


def block_one(c):
    rid = c.post("/submit_request", json=GOOD).json["id"]
    r = c.post("/block", json=dict(id=rid), headers=AUTH)
    assert r.status_code == 200
    return rid, r.json["ban"]


def test_block_flow(c, tmp_path):
    rid, ban = block_one(c)
    assert ban == dict(id="B0001", mac=MAC, ip="127.0.0.1")
    assert c.get("/get_requests", headers=AUTH).json == []  # left the queue
    # same browser: told it is blocked, cannot submit
    assert c.get("/me").json == dict(blocked=True, ban=ban)
    r = c.post("/submit_request", json=GOOD)
    assert (r.status_code, r.json["ban"]) == (403, ban)
    # cleared cookies, same MAC: still blocked
    assert a.app.test_client().post("/submit_request", json=GOOD).status_code == 403
    # new browser and new MAC: not blocked (IP alone does not block)
    set_mac(tmp_path, "11:22:33:44:55:66")
    assert a.app.test_client().post("/submit_request", json=GOOD).status_code == 200
    # old cookie on a new MAC: still blocked
    assert c.post("/submit_request", json=GOOD).status_code == 403
    # the permanent record says what happened
    saved = a.load(a.BLOCKS_FILE)["B0001"]
    assert saved["name"] == "Ann" and saved["tools"] == ["hammer"] and saved["mac"] == MAC
    assert saved["sid"] == c.get_cookie("sid").value and saved["request_id"] == rid


def test_block_and_unblock_need_the_right_password(c):
    rid = c.post("/submit_request", json=GOOD).json["id"]
    assert c.post("/block", json=dict(id=rid)).status_code == 401
    block_one(c)
    assert c.get("/bans", headers=AUTH).status_code == 401  # storekeeper is not admin
    assert c.post("/unblock", json=dict(id="B0001"), headers=AUTH).status_code == 401
    assert c.post("/unblock", json=dict(id="B0001")).status_code == 401


def test_unblock_keeps_history(c):
    block_one(c)
    assert c.post("/unblock", json=dict(id="B0001"), headers=ADMIN).status_code == 200
    assert c.post("/unblock", json=dict(id="nope"), headers=ADMIN).status_code == 404
    assert c.get("/me").json["blocked"] is False
    assert c.post("/submit_request", json=GOOD).status_code == 200
    bans = c.get("/bans", headers=ADMIN).json
    assert bans[0]["id"] == "B0001" and bans[0]["unblocked_at"]


def test_second_block_of_same_person_reuses_the_ban(c):
    block_one(c)
    c.post("/unblock", json=dict(id="B0001"), headers=ADMIN)
    r1 = c.post("/submit_request", json=GOOD).json["id"]
    r2 = c.post("/submit_request", json=GOOD).json["id"]
    assert c.post("/block", json=dict(id=r1), headers=AUTH).json["ban"]["id"] == "B0002"
    # r2 is the same person, now blocked: it is just removed, no second record
    assert c.post("/block", json=dict(id=r2), headers=AUTH).json["ban"]["id"] == "B0002"
    assert len(a.bans) == 2 and c.get("/get_requests", headers=AUTH).json == []


def test_old_request_without_device_info_blocks_nobody_else(c, tmp_path):
    rid = c.post("/submit_request", json=GOOD).json["id"]
    for k in ("sid", "ip", "mac"):
        del a.db[rid][k]  # a request saved before this feature existed
    c.post("/block", json=dict(id=rid), headers=AUTH)
    (tmp_path / "arp").write_text(ARP.format(""))  # and a client with no MAC at all
    assert a.app.test_client().post("/submit_request", json=GOOD).status_code == 200


def test_bad_cookie_is_replaced(c):
    c.set_cookie("sid", "<script>")
    c.post("/submit_request", json=GOOD)
    assert c.get("/get_requests", headers=AUTH).json[0]["sid"] != "<script>"


def test_shared_mac_does_not_block_the_whole_class(c):
    block_one(c)  # cookie 1 on MAC
    # a second student behind the same NAT router: blocked (cannot tell yet)
    assert a.app.test_client().post("/submit_request", json=GOOD).status_code == 403
    # a third distinct cookie: the MAC is shared, so MAC no longer blocks
    assert a.app.test_client().post("/submit_request", json=GOOD).status_code == 200
    assert a.app.test_client().post("/submit_request", json=GOOD).status_code == 200
    # the prankster's own cookie is still blocked
    assert c.post("/submit_request", json=GOOD).status_code == 403
    assert len(a.load(a.MACS_FILE)[MAC]) == a.SHARED_MAC  # capped and saved


def test_me_ignores_mac(c):
    block_one(c)
    other = a.app.test_client()  # e.g. the storekeeper's screen on the same Wi-Fi
    assert other.get("/me").json["blocked"] is False
    assert c.get("/me").json["blocked"] is True


def test_password_guessing_is_limited(c):
    for _ in range(a.MAX_FAILS):
        assert c.get("/bans", headers={"X-Auth": "guess"}).status_code == 401
    assert c.get("/bans", headers={"X-Auth": "guess"}).status_code == 429
    assert c.get("/bans", headers=ADMIN).status_code == 429  # right one too, for now
    a.fails["127.0.0.1"] = [0]  # old failures expire
    assert c.get("/bans", headers=ADMIN).status_code == 200


def test_guessing_never_locks_out_a_logged_in_device(c):
    storekeeper = a.app.test_client()
    assert storekeeper.get("/get_requests", headers=AUTH).status_code == 200  # first login
    for _ in range(a.MAX_FAILS):  # a student on the same IP (NAT) guesses
        c.get("/bans", headers={"X-Auth": "guess"})
    assert c.get("/bans", headers=ADMIN).status_code == 429  # the guesser is stuck
    assert storekeeper.get("/get_requests", headers=AUTH).status_code == 200  # we are not
    assert storekeeper.get("/get_requests", headers={"X-Auth": "no"}).status_code == 401
    assert a.load(a.TRUSTED_FILE) == [storekeeper.get_cookie("dev").value]  # survives restart
    # a forged device cookie does not help
    c.set_cookie("dev", "made-up")
    assert c.get("/bans", headers=ADMIN).status_code == 429
