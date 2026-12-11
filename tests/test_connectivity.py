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
