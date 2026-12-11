"""Koneksi Supabase: pesan ramah saat server tidak terjangkau, cek kesehatan mendalam, ping harian."""
from scarline.supabase_client import SupabaseClient, SupabaseError, probe


def test_dns_failure_message_is_friendly_and_non_technical():
    err = SupabaseError("Network error: HTTPSConnectionPool(...) (Caused by NameResolutionError(...))", 0)
    assert "sedang tidak aktif" in err.friendly and "SUPABASE_URL" not in err.friendly


def test_other_network_failure_message():
    err = SupabaseError("Network error: Read timed out", 0)
    assert "Periksa koneksi internetmu" in err.friendly and "SUPABASE_URL" not in err.friendly


def test_real_client_reports_unreachable_host():
    client = SupabaseClient("https://scarline-tidak-ada.invalid", "anon-uji", "service-uji", timeout=5)
    try:
        client.sign_in("a@b.id", "Garis123")
        raised = None
    except SupabaseError as exc:
        raised = exc
    assert raised is not None and raised.status == 0
    res = probe("https://scarline-tidak-ada.invalid", "anon-uji", timeout=5)
    assert res["auth"] is False and res["database"] is False and res["reason"]


def test_probe_not_configured():
    assert probe("", "")["reason"] == "belum dikonfigurasi"


def test_health_deep_reports_reachability(app, client, db):
    r = client.get("/api/health?deep=1").get_json()
    assert r["supabase_reachable"] is True and r["ok"] is True
    db.reachable = False
    r = client.get("/api/health?deep=1").get_json()
    assert r["supabase_reachable"] is False and r["ok"] is False and "dijeda" in r["supabase_problem"]
    assert "supabase_reachable" not in client.get("/api/health").get_json()  # cek cepat tidak menghubungi Supabase


def test_keepalive_endpoint_runs_deep_check(client):
    r = client.get("/api/keepalive")
    assert r.status_code == 200 and r.get_json()["supabase_reachable"] is True and r.headers["Cache-Control"] == "no-store"


def test_config_check_never_reveals_values():
    import base64, json
    from scarline.supabase_client import describe_config

    payload = base64.urlsafe_b64encode(json.dumps({"ref": "abcdefghijklmnopqrst", "role": "anon"}).encode()).decode().rstrip("=")
    anon = f"eyJhbGciOiJIUzI1NiJ9.{payload}.tandatangan-rahasia"
    good = describe_config("https://abcdefghijklmnopqrst.supabase.co", anon, "sb_secret_rahasiaku")
    assert good["url_host_is_supabase_co"] and good["project_ref_length"] == 20 and good["anon_key_matches_url"] is True
    assert good["service_key_format"] == "sb_key"
    other = describe_config("https://zzzzzzzzzzzzzzzzzzzz.supabase.co", anon, "")
    assert other["anon_key_matches_url"] is False and other["service_key_format"] == "kosong"
    bad = describe_config(" https://supabase.com/dashboard/project/x ", "", "")
    assert bad["url_is_dashboard_link"] and bad["url_has_spaces_or_quotes"] and bad["url_extra_path"]
    text = json.dumps([good, other, bad])
    assert "rahasia" not in text and "abcdefghijklmnopqrst" not in text and "tandatangan" not in text


def test_health_deep_includes_config_check(client):
    r = client.get("/api/health?deep=1").get_json()
    assert "url_fingerprint" in r["supabase_config_check"]
