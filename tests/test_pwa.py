"""SCARLINE sebagai aplikasi (PWA): manifest, service worker, halaman offline & pasang."""
import json
import os

ROOT = os.path.join(os.path.dirname(__file__), "..", "scarline")


def test_manifest_valid_and_installable(client):
    r = client.get("/manifest.webmanifest")
    assert r.status_code == 200 and r.mimetype == "application/manifest+json"
    m = json.loads(r.get_data(as_text=True))
    assert m["display"] == "standalone" and m["scope"] == "/" and m["start_url"].startswith("/dashboard")
    sizes = {(i["sizes"], i.get("purpose", "any")) for i in m["icons"]}
    assert {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= sizes
    for icon in m["icons"]:  # setiap ikon benar-benar ada dan berupa PNG
        res = client.get(icon["src"])
        assert res.status_code == 200 and res.data[:8] == b"\x89PNG\r\n\x1a\n", icon["src"]
        res.close()
    for sc in m["shortcuts"]:
        assert sc["url"].split("?")[0] in ("/map", "/tutor", "/playground")


def test_service_worker_served_from_root_and_never_caches_pages(client):
    r = client.get("/sw.js")
    body = r.get_data(as_text=True)
    assert r.status_code == 200 and r.mimetype == "text/javascript"
    assert r.headers["Cache-Control"] == "no-cache" and r.headers["Service-Worker-Allowed"] == "/"
    assert "__VERSION__" not in body and "scarline-static-" in body
    # keamanan data: hanya GET; navigasi selalu dari jaringan; /api tidak disentuh
    assert "req.method !== 'GET'" in body and "req.mode === 'navigate'" in body and "fetch(req).catch" in body
    assert "/api" not in body.split("PRECACHE")[1].split("];")[0]


def test_service_worker_version_follows_deploy(client, monkeypatch):
    monkeypatch.setenv("VERCEL_GIT_COMMIT_SHA", "abc123def4567890")
    assert "var VERSION = 'abc123def456'" in client.get("/sw.js").get_data(as_text=True)


def test_offline_page_is_self_contained(client):
    r = client.get("/offline")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Kamu sedang offline" in html
    assert "csrf" not in html.lower() and "<script src" not in html and "<link" not in html


def test_install_page_public(client):
    html = client.get("/install").get_data(as_text=True)
    assert "Pasang SCARLINE sebagai aplikasi" in html and "data-install-app" in html and "Tambah ke Layar Utama" in html
    assert "Buat Akun" in html and 'rel="manifest"' in html


def test_install_page_logged_in(logged):
    html = logged.get("/install").get_data(as_text=True)
    assert "Pasang SCARLINE sebagai aplikasi" in html and "Keluar" in html  # menu akun tetap tampil


def test_base_links_manifest_public(client):
    html = client.get("/").get_data(as_text=True)
    assert 'rel="manifest" href="/manifest.webmanifest"' in html and "apple-touch-icon" in html and "js/pwa.js" in html


def test_base_links_manifest_logged_in(logged):
    html = logged.get("/dashboard").get_data(as_text=True)
    assert 'rel="manifest" href="/manifest.webmanifest"' in html and "js/pwa.js" in html and "Pasang Aplikasi" in html
