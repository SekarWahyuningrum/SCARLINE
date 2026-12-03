"""Pengujian implementasi RMT Modul 5: Input–Elaborasi–Output, contoh setengah jadi, refleksi,
diagnosis kesalahan, tutor Gemini (tanpa panggilan jaringan), dan ekspor admin."""
import csv
import io

import pytest

from scarline.content.rmt import RMT_LESSONS
from scarline.services import _V2_CACHE
from tests.conftest import api, register
from tests.test_app import REFLECTION, complete_mission, key_for, play_quiz

SLUG = "line-constructor"
EARLIER = ["coordinate-city", "point-detective", "gradient-mountain", "equation-factory"]
M5 = RMT_LESSONS[SLUG]


@pytest.fixture(autouse=True)
def _clear_cache():
    _V2_CACHE.clear()
    yield
    _V2_CACHE.clear()


@pytest.fixture
def at_m5(logged):
    for slug in EARLIER:
        complete_mission(logged, slug)
    return logged


def good_plan(i):
    plan = M5["examples"][i]["plan"]
    return {"lesson": SLUG, "example": i, "known": plan["known_correct"], "asked": plan["asked_correct"],
            "strategy": plan["strategy_correct"], "order": list(range(len(plan["steps"]))),
            "reason": "Karena yang diketahui adalah gradien dan satu titik."}


# ---------------------------------------------------------------- halaman
def test_mission5_shows_input_and_hides_keys(at_m5):
    html = at_m5.get(f"/mission/{SLUG}").get_data(as_text=True)
    for text in ("Diketahui", "Ditanya", "Informasi penting", "Mengapa materi ini penting untuk dipelajari?",
                 "Pikirkan terlebih dahulu, informasi apa yang kamu perlukan", "Contoh setengah jadi", "Refleksi wajib",
                 "Apa konsep atau strategi matematika yang saya pelajari?", "Apakah strategi yang kamu gunakan dapat diterapkan"):
        assert text in html, text
    # kunci rencana & alasan model & isian setengah jadi tidak bocor ke HTML
    for ex in M5["examples"]:
        assert ex["plan"]["model_reason"] not in html
    assert 'name="b1"' in html and "[b1]" not in html
    # langkah penyelesaian terkunci sebelum rencana diperiksa
    assert html.count('data-done=""') == 4 and "Langkah penyelesaian terbuka setelah rencanamu diperiksa" in html


@pytest.mark.parametrize("slug", ["coordinate-city", "point-detective", "gradient-mountain", "equation-factory",
                                  "line-constructor", "parallel-perpendicular", "real-life"])
def test_every_mission_has_five_phases(app, slug):
    from scarline.content import LESSON_BY_SLUG, LESSON_ORDER

    c = app.test_client()
    register(c, username=f"u_{slug[:10].replace('-', '_')}", email=f"{slug}@sekolah.id")
    for prev in LESSON_ORDER[:LESSON_ORDER.index(slug)]:
        complete_mission(c, prev)
    html = c.get(f"/mission/{slug}").get_data(as_text=True)
    lesson = LESSON_BY_SLUG[slug]
    n = len(lesson.get("examples") or lesson.get("cases"))
    assert html.count('data-phase-key="') == 5 and html.count('class="phase-dot"') == 5
    assert html.count("data-rmt-example=") == n == len(RMT_LESSONS[slug]["examples"])
    for text in ("Diketahui", "Ditanya", "Informasi penting", "Validasi jawaban", "Jawaban akhir", "Contoh setengah jadi",
                 "Refleksi wajib", "Satu hubungan, empat cara melihatnya", "Kembali", "Lanjut"):
        assert text in html, (slug, text)
    for ex in RMT_LESSONS[slug]["examples"]:
        assert ex["plan"]["model_reason"] not in html  # kunci tidak bocor
    if slug == "real-life":
        assert html.count("data-try=") == 7 and "Satuan" in html


# ---------------------------------------------------------------- Elaborasi: rencana
def test_plan_correct_unlocks_and_is_saved(at_m5, db):
    r = api(at_m5, "/api/rmt/plan", good_plan(0)).get_json()
    assert r["all_correct"] and r["unlocked"] and r["model"]["strategy"].startswith("Rumus titik-gradien")
    row = db.tables["rmt_plans"][-1]
    assert row["ref"] == "M5-C1" and row["all_correct"] and "gradien" in row["reason"]
    html = at_m5.get(f"/mission/{SLUG}").get_data(as_text=True)
    assert 'data-done="1"' in html  # setelah dimuat ulang, langkah sudah terbuka


def test_plan_wrong_gives_feedback_and_diagnosis(at_m5, db):
    data = good_plan(0)
    data.update(known=[0, 2], strategy=2, order=[1, 0, 2, 3], reason="pakai rumus")
    r = api(at_m5, "/api/rmt/plan", data).get_json()
    assert not r["all_correct"] and not r["unlocked"] and "model" not in r
    assert not r["parts"]["known"]["ok"] and r["parts"]["asked"]["ok"]
    assert "bukan c" in r["parts"]["strategy"]["feedback"]
    assert r["parts"]["order"]["feedback"].startswith("Langkah ke-1") and not r["parts"]["reason"]["ok"]
    phases = sorted(d["phase"] for d in db.tables["rmt_diagnoses"])
    assert phases == ["elaborasi", "input", "input"]  # diketahui(input), strategi c=5 (input), urutan (elaborasi)


def test_plan_unlocks_after_max_attempts_only_with_reason(at_m5):
    bad = {"lesson": SLUG, "example": 1, "known": [], "asked": 0, "strategy": 1, "order": [], "reason": ""}
    for _ in range(3):
        r = api(at_m5, "/api/rmt/plan", bad).get_json()
    assert r["attempt"] == 3 and not r["unlocked"]  # tanpa alasan tetap terkunci
    bad["reason"] = "Aku menebak karena belum paham rumusnya."
    r = api(at_m5, "/api/rmt/plan", bad).get_json()
    assert r["unlocked"] and r["model"]["reason"]


def test_plan_requires_unlocked_mission(logged):
    assert api(logged, "/api/rmt/plan", good_plan(0)).status_code == 403
    assert api(logged, "/api/rmt/plan", {**good_plan(0), "lesson": "tidak-ada"}).status_code == 404


# ---------------------------------------------------------------- contoh setengah jadi
def test_faded_example(at_m5, db):
    r = api(at_m5, "/api/rmt/faded", {"lesson": SLUG, "answers": {"b1": "1/3", "b2": "2", "b3": "7", "b4": "7"}}).get_json()
    res = r["results"]
    assert not r["all_correct"] and res["b4"]["ok"]
    assert res["b1"]["phase"] == "elaborasi" and "membalik" in res["b1"]["feedback"]
    assert res["b2"]["phase"] == "output" and res["b3"]["phase"] == "output"
    assert len([d for d in db.tables["rmt_diagnoses"] if d["source"] == "setengah-jadi"]) == 3
    ok = api(at_m5, "/api/rmt/faded", {"lesson": SLUG, "answers": {"b1": "3", "b2": "6", "b3": "5", "b4": "7"}}).get_json()
    assert ok["all_correct"] and "y = 3x − 5" in ok["conclusion"]


# ---------------------------------------------------------------- Output + Refleksi + penyelesaian misi
def test_reflection_required_to_complete_mission(at_m5, db):
    assert play_quiz(at_m5, "lesson", SLUG, key_for)["passed"]
    blocked = api(at_m5, f"/api/lessons/{SLUG}/complete")
    assert blocked.status_code == 403 and "refleksi" in blocked.get_json()["error"].lower()
    short = api(at_m5, "/api/rmt/reflection", {"lesson": SLUG, "learned": "ok", "process": "", "confusion": "x", "transfer": ""})
    assert short.status_code == 400 and set(short.get_json()["fields"]) == {"learned", "process", "confusion", "transfer"}
    assert api(at_m5, "/api/rmt/reflection", {"lesson": SLUG, **REFLECTION}).status_code == 200
    done = api(at_m5, f"/api/lessons/{SLUG}/complete").get_json()
    assert done["ok"] and done["xp_awarded"] == 150
    assert db.tables["rmt_reflections"][0]["transfer"].startswith("Bisa dipakai")
    # mengirim refleksi lagi menambah baris baru (riwayat tidak ditimpa)
    api(at_m5, "/api/rmt/reflection", {"lesson": SLUG, **REFLECTION, "learned": "Revisi: titik mana pun hasilnya sama."})
    assert len([r for r in db.tables["rmt_reflections"] if r["lesson_slug"] == SLUG]) == 2


def test_quiz_wrong_answer_is_diagnosed(at_m5, db):
    st = api(at_m5, "/api/runs", {"kind": "lesson", "ref": SLUG}).get_json()
    r1 = api(at_m5, f"/api/runs/{st['run_id']}/answer", {"index": 0, "answer": {"m": "2", "c": "3"}}).get_json()
    assert r1["diagnosis"]["phase"] == "output"  # m benar, c salah
    r2 = api(at_m5, f"/api/runs/{st['run_id']}/answer", {"index": 1, "answer": {"m": "1/3", "c": "-1"}}).get_json()
    assert r2["diagnosis"]["phase"] == "elaborasi"
    r3 = api(at_m5, f"/api/runs/{st['run_id']}/answer", {"index": 2, "answer": 3}).get_json()
    assert r3["diagnosis"]["phase"] == "input" and "+4" in r3["diagnosis"]["detail"]
    rows = [d for d in db.tables["rmt_diagnoses"] if d["source"] == "lesson"]
    assert [d["ref"] for d in rows] == ["M5-1", "M5-2", "M5-3"] and all(d["lesson_slug"] == SLUG for d in rows)


# ---------------------------------------------------------------- tanpa migrasi 003
def test_without_migration_003_mission_still_works(app, db):
    db.missing_tables = {"lesson_phase_progress", "rmt_plans", "rmt_reflections", "rmt_diagnoses"}
    c = app.test_client()
    register(c)
    for slug in EARLIER:
        complete_mission(c, slug)
    html = c.get(f"/mission/{SLUG}").get_data(as_text=True)
    assert "migrasi database 003" in html
    assert api(c, "/api/rmt/plan", good_plan(0)).get_json()["unlocked"]
    assert api(c, "/api/rmt/reflection", {"lesson": SLUG, **REFLECTION}).status_code == 503
    assert play_quiz(c, "lesson", SLUG, key_for)["passed"]
    assert api(c, f"/api/lessons/{SLUG}/complete").get_json()["ok"]  # tidak memblokir siswa


# ---------------------------------------------------------------- pre-test & post-test tidak berubah
def test_pretest_not_diagnosed_and_unchanged(logged, db):
    d = api(logged, "/api/runs", {"kind": "pretest"}).get_json()
    res = api(logged, f"/api/runs/{d['run_id']}/finish", {"answers": {}}).get_json()
    assert res["total"] == 10 and "rmt_diagnoses" not in db.tables


# ---------------------------------------------------------------- ekspor admin
def make_admin(app, db, email="rina@sekolah.id"):
    app.config["ADMIN_EMAILS"] = f"guru@sekolah.id, {email}"
    db.users[email]["app_metadata"] = {"scarline_admin": True}


def test_export_hidden_from_students(logged, app, db):
    assert logged.get("/admin/export").status_code == 404
    app.config["ADMIN_EMAILS"] = "rina@sekolah.id"          # email terdaftar tapi belum diberi izin server
    assert logged.get("/admin/export").status_code == 404
    assert logged.get("/admin/export/refleksi.csv").status_code == 404
    db.users["rina@sekolah.id"]["app_metadata"] = {"scarline_admin": True}
    app.config["ADMIN_EMAILS"] = "guru@sekolah.id"          # izin ada, tapi email tidak terdaftar
    assert logged.get("/admin/export").status_code == 404


def test_export_requires_login(client):
    assert client.get("/admin/export/asesmen.csv").status_code == 302


def test_admin_export_csv(app, db):
    student = app.test_client()
    register(student, username="budi_garis", email="budi@sekolah.id")
    for slug in EARLIER:
        complete_mission(student, slug)
    api(student, "/api/rmt/reflection", {"lesson": SLUG, **REFLECTION, "learned": "=HYPERLINK(\"http://x\") rumus gradien"})
    api(student, "/api/rmt/faded", {"lesson": SLUG, "answers": {"b1": "1/3"}})
    d = api(student, "/api/runs", {"kind": "pretest"}).get_json()
    api(student, f"/api/runs/{d['run_id']}/finish", {"answers": {"0": 1}})

    admin = app.test_client()
    register(admin)
    make_admin(app, db)
    page = admin.get("/admin/export").get_data(as_text=True)
    assert "Ekspor Data Hasil Belajar" in page and "Unduh CSV" in page

    def rows(name):
        resp = admin.get(f"/admin/export/{name}.csv")
        assert resp.status_code == 200 and resp.mimetype == "text/csv" and resp.headers["Cache-Control"] == "no-store"
        return list(csv.reader(io.StringIO(resp.get_data(as_text=True).lstrip("﻿"))))

    ref = rows("refleksi")
    assert ref[0][:4] == ["waktu_wib", "username", "nama", "kelas"] and ref[1][1] == "budi_garis"
    m5 = [r for r in ref[1:] if r[4].startswith("M05")]
    assert m5 and m5[0][5].startswith("'=HYPERLINK")  # formula injection dinetralkan
    diag = rows("diagnosis")
    assert any(r[8] == "elaborasi" and r[4] == "setengah-jadi" for r in diag[1:])
    ases = rows("asesmen")
    assert ases[1][4] == "pretest" and ases[1][5] == "10" and "topik_koordinat_persen" in ases[0]
    assert len(rows("rencana")) >= 2
    assert admin.get("/admin/export/rahasia.csv").status_code == 404


def test_export_paginates(app, db):
    from scarline import admin as admin_mod

    db.tables["rmt_diagnoses"] = [{"id": str(i), "user_id": "x", "source": "s", "ref": "r", "phase": "input", "detail": "",
                                   "your_answer": "", "created_at": "2026-01-01T00:00:00+00:00", "_seq": i} for i in range(2500)]
    with app.test_request_context():
        from flask import g

        g.scarline_db = db
        app.extensions["scarline_db"] = db
        assert len(admin_mod._all_rows("rmt_diagnoses", "created_at.asc")) == 2500


# ---------------------------------------------------------------- fase A–E
def test_phase_progress_saved_and_merged(at_m5, db):
    assert api(at_m5, "/api/rmt/phase", {"lesson": SLUG, "phase": "C", "completed": ["A", "B"]}).get_json()["saved"]
    api(at_m5, "/api/rmt/phase", {"lesson": SLUG, "phase": "B", "completed": ["A"]})  # kembali ke B: B tetap tercatat selesai
    row = next(r for r in db.tables["lesson_phase_progress"] if r["lesson_slug"] == SLUG)
    assert row["current_phase"] == "B" and row["completed_phases"] == ["A", "B"]
    html = at_m5.get(f"/mission/{SLUG}").get_data(as_text=True)
    assert 'data-initial="B"' in html and "&#34;A&#34;" in html or '"A"' in html
    assert api(at_m5, "/api/rmt/phase", {"lesson": SLUG, "phase": "Z"}).status_code == 400
    assert api(at_m5, "/api/rmt/phase", {"lesson": "real-life", "phase": "A"}).status_code == 403  # misi terkunci


def test_faded_done_reflected_on_page(at_m5):
    html = at_m5.get(f"/mission/{SLUG}").get_data(as_text=True)
    assert 'data-faded-done=""' in html
    api(at_m5, "/api/rmt/faded", {"lesson": SLUG, "answers": {"b1": "3", "b2": "6", "b3": "5", "b4": "7"}})
    assert 'data-faded-done="1"' in at_m5.get(f"/mission/{SLUG}").get_data(as_text=True)


def test_all_lesson_contents_are_consistent():
    from scarline.content.rmt import PHASES
    from scarline.rmt import check_faded, check_plan

    assert [p["key"] for p in PHASES] == ["A", "B", "C", "D", "E"]
    for slug, data in RMT_LESSONS.items():
        for ex in data["examples"]:
            pl = ex["plan"]
            good = {"known": pl["known_correct"], "asked": pl["asked_correct"], "strategy": pl["strategy_correct"],
                    "order": list(range(len(pl["steps"]))), "reason": "alasan saya cukup panjang"}
            assert check_plan(pl, good)["all_correct"], ex["id"]
            assert ex["known"] and ex["asked"] and ex["important"] and ex["validation"], ex["id"]
        f = data["faded"]
        assert check_faded(f, {ln["blank"]: ln["answer"] for ln in f["lines"] if ln.get("blank")})["all_correct"], slug


# ---------------------------------------------------------------- permainan anti-tebakan
@pytest.mark.parametrize("slug,difficulty", [("line-detective", "easy"), ("parallel-perpendicular", "easy"),
                                             ("line-builder", "easy"), ("gradient-rush", "medium")])
def test_games_require_reasoning(logged, db, slug, difficulty):
    from tests.test_app import solve_round

    data = api(logged, "/api/runs", {"kind": "game", "ref": slug, "difficulty": difficulty}).get_json()
    idx = next(i for i, it in enumerate(data["items"]) if it.get("needs_reason"))
    sol = solve_round(slug, data["run_id"], idx, logged)
    # tanpa alasan: ditolak, tidak memakai kesempatan
    bare = api(logged, f"/api/runs/{data['run_id']}/answer", {"index": idx, "answer": sol["answer"]})
    assert bare.status_code == 422 and "alasan" in bare.get_json()["message"]
    # jawaban benar tetapi alasan salah: selesai, poin separuh, diagnosis tercatat
    bad_reason = {k: "99" for k in sol["reason"]}
    r = api(logged, f"/api/runs/{data['run_id']}/answer", {"index": idx, "answer": {"answer": sol["answer"], "reason": bad_reason}}).get_json()
    assert r["correct"] and not r["reason"]["ok"] and r["points"] < 100  # separuh (termasuk bonus kecepatan)
    assert any(d["source"] == "game" and d["ref"] == f"{slug}:{idx}" for d in db.tables["rmt_diagnoses"])
    # ronde lain dengan alasan benar: poin penuh (≥ 100)
    nxt = [i for i, it in enumerate(data["items"]) if it.get("needs_reason") and i != idx]
    if nxt:
        sol2 = solve_round(slug, data["run_id"], nxt[0], logged)
        r2 = api(logged, f"/api/runs/{data['run_id']}/answer", {"index": nxt[0], "answer": sol2}).get_json()
        assert r2["correct"] and r2["reason"]["ok"] and r2["points"] >= 100


def test_reason_feedback_classifies_phase():
    from random import Random

    from scarline.games import line_builder, parallel_perpendicular

    rnd = parallel_perpendicular.generate(Random(3), "medium")[0]
    m1, m2 = rnd["m1"], rnd["m2"]
    from fractions import Fraction

    flipped = str(-Fraction(m1)) if Fraction(m1) != 0 else "5"
    res = parallel_perpendicular.check_reason(rnd, {"m1": flipped, "m2": m2}, rnd["answer"])
    assert not res["ok"] and res["phase"] in ("output", "elaborasi")
    lb = line_builder.generate(Random(1), "easy")[0]
    (x1, y1), (x2, y2) = lb["public"]["points"]
    inv = line_builder.check_reason(lb, {"dy": str(x2 - x1), "dx": str(y2 - y1) if y2 != y1 else "1"}, None)
    assert not inv["ok"]


@pytest.mark.parametrize("phase,word", [("input", "Input"), ("elaborasi", "Elaborasi"), ("output", "Output")])
def test_tutor_phase_aware(logged, phase, word):
    from tests.test_features import api as _api
    body = _api(logged, "/api/tutor", {"message": "persamaan garis melalui (1, 2) dan (3, 6)", "mode": "tanya", "phase": phase}).get_json()
    assert word in body["reply"]
    assert "y = 2x" not in body["reply"]  # jawaban akhir tidak dibocorkan


def test_tutor_phase_passed_to_gemini(monkeypatch):
    from scarline import tutor
    seen = {}

    def fake(api_key, model, message, history, mode, context, phase="", **kw):
        seen["phase"] = phase
        return "ok"
    monkeypatch.setattr(tutor, "ask_gemini", fake)
    out = tutor.answer("halo", [], "tanya", "", "k", "m", "elaborasi")
    assert out["engine"] == "ai" and seen["phase"] == "elaborasi"
    tutor.answer("halo", [], "tanya", "", "k", "m", "bukan-fase")
    assert seen["phase"] == ""


def test_health_reports_flags_without_secrets(app, client):
    app.config.update(GEMINI_API_KEY="AIza-rahasia-uji", ADMIN_EMAILS="guru@sekolah.id")
    r = client.get("/api/health")
    body = r.get_data(as_text=True)
    assert r.status_code == 200 and r.get_json()["tutor_ai_configured"] is True and r.get_json()["admin_emails_configured"] is True
    assert "rahasia" not in body and "guru@" not in body and r.headers["Cache-Control"] == "no-store"
    app.config.update(GEMINI_API_KEY="")
    assert client.get("/api/health").get_json()["tutor_ai_configured"] is False


def test_tutor_falls_back_to_verified_model(monkeypatch):
    from scarline import tutor
    calls = []

    def fake(api_key, model, *a, **kw):
        calls.append((model, kw.get("retries")))
        if model == "model-sibuk":
            raise tutor.TutorAIError("HTTP 429")
        return "jawaban cadangan"
    monkeypatch.setattr(tutor, "ask_gemini", fake)
    out = tutor.answer("halo", [], "tanya", "", "k", "model-sibuk")
    assert out == {"reply": "jawaban cadangan", "engine": "ai"}
    assert calls == [("model-sibuk", 0), (tutor.FALLBACK_MODEL, 0)]  # cadangan pertama berhasil; cadangan kedua tidak dipanggil


def test_tutor_no_fallback_on_bad_key(monkeypatch):
    from scarline import tutor
    calls = []

    def fake(api_key, model, *a, **kw):
        calls.append(model)
        raise tutor.TutorAIError("HTTP 403")
    monkeypatch.setattr(tutor, "ask_gemini", fake)
    out = tutor.answer("halo", [], "tanya", "", "k", "model-lain")
    assert out["engine"] == "basic" and "HTTP 403" in out["error_type"] and calls == ["model-lain"]
