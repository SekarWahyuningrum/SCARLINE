"""Ekspor data hasil belajar (CSV) khusus administrator.

Otorisasi berlapis:
1. Harus login (sesi Supabase yang valid).
2. Email akun tercantum di environment variable ``ADMIN_EMAILS``.
3. Akun Supabase memiliki ``app_metadata.scarline_admin = true``. Penanda ini hanya bisa
   dipasang dengan service role key (``scripts/grant_admin.py``), sehingga seseorang yang
   mendaftar memakai email admin tidak otomatis mendapat akses.
Pengguna yang tidak memenuhi syarat mendapat 404 (halaman dianggap tidak ada).
"""
from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone

from flask import Blueprint, Response, abort, current_app, g, render_template

from .content import LESSON_BY_SLUG, TOPIC_LABELS
from .security import get_db, login_required
from .supabase_client import SupabaseError

bp = Blueprint("admin", __name__, url_prefix="/admin")
WIB = timezone(timedelta(hours=7))
PAGE = 1000

DATASETS = {
    "asesmen": {"table": "assessment_attempts", "title": "Pre-test & post-test", "order": "created_at.asc",
                "desc": "Nilai, jumlah benar, durasi, dan persentase per topik setiap pre-test dan post-test."},
    "refleksi": {"table": "rmt_reflections", "title": "Refleksi RMT", "order": "created_at.asc",
                 "desc": "Jawaban tiga pertanyaan jurnal RMT dan pertanyaan generalisasi di akhir modul."},
    "diagnosis": {"table": "rmt_diagnoses", "title": "Diagnosis kesalahan", "order": "created_at.asc",
                  "desc": "Kesalahan siswa yang diklasifikasikan ke fungsi kognitif Input, Elaborasi, atau Output."},
    "rencana": {"table": "rmt_plans", "title": "Rencana penyelesaian & alasan", "order": "created_at.asc",
                "desc": "Rencana Elaborasi siswa pada contoh soal dan contoh setengah jadi, termasuk alasan tertulis."},
}


def admin_emails() -> set:
    raw = current_app.config.get("ADMIN_EMAILS", "")
    return {e.strip().lower() for e in raw.split(",") if e.strip()}


def is_admin() -> bool:
    email = (g.get("email") or "").lower()
    if not email or email not in admin_emails():
        return False
    try:
        user = get_db().get_user(g.token) or {}
    except SupabaseError:
        return False
    if (user.get("email") or "").lower() != email:
        return False
    return bool((user.get("app_metadata") or {}).get("scarline_admin"))


def _require_admin():
    if not is_admin():
        abort(404)


def _all_rows(table: str, order: str) -> list:
    db = get_db()
    out, offset = [], 0
    while True:
        rows = db.select(table, token=None, order=order, limit=PAGE, offset=offset)
        out.extend(rows)
        if len(rows) < PAGE:
            return out
        offset += PAGE


def _profiles() -> dict:
    return {p["id"]: p for p in _all_rows("profiles", "created_at.asc")}


def _when(iso) -> str:
    try:
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return str(iso or "")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(WIB).strftime("%Y-%m-%d %H:%M")


def _safe(value) -> str:
    """Cegah formula injection saat CSV dibuka di Google Sheets/Excel."""
    s = "" if value is None else str(value)
    if s[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def _who(profiles: dict, uid: str) -> list:
    p = profiles.get(uid, {})
    return [p.get("username", "(akun dihapus)"), p.get("full_name", ""), p.get("class_name", "")]


def build_csv(dataset: str) -> str:
    spec = DATASETS[dataset]
    rows = _all_rows(spec["table"], spec["order"])
    profiles = _profiles()
    buf = io.StringIO()
    w = csv.writer(buf)
    base = ["waktu_wib", "username", "nama", "kelas"]
    if dataset == "asesmen":
        topics = list(TOPIC_LABELS)
        w.writerow(base + ["jenis", "nilai", "benar", "total", "durasi_detik"] + [f"topik_{t}_persen" for t in topics])
        for r in rows:
            ts = r.get("topic_scores") or {}
            per = []
            for t in topics:
                v = ts.get(t)
                per.append(round(v["correct"] * 100 / v["total"]) if v and v.get("total") else "")
            w.writerow([_when(r["created_at"])] + _who(profiles, r["user_id"]) +
                       [r["kind"], r["score"], r["correct"], r["total"], r.get("duration_seconds", 0)] + per)
    elif dataset == "refleksi":
        w.writerow(base + ["misi", "konsep_strategi_yang_dipelajari", "cara_menyelesaikan", "yang_membingungkan_dan_perbaikan", "generalisasi"])
        for r in rows:
            lesson = LESSON_BY_SLUG.get(r["lesson_slug"], {})
            w.writerow([_when(r["created_at"])] + _who(profiles, r["user_id"]) +
                       [f"M{lesson.get('no', 0):02d} {lesson.get('region', r['lesson_slug'])}",
                        _safe(r["learned"]), _safe(r["process"]), _safe(r["confusion"]), _safe(r.get("transfer", ""))])
    elif dataset == "diagnosis":
        w.writerow(base + ["sumber", "misi", "topik", "ref", "fase", "detail", "jawaban_siswa"])
        for r in rows:
            w.writerow([_when(r["created_at"])] + _who(profiles, r["user_id"]) +
                       [r["source"], r.get("lesson_slug") or "", r.get("topic") or "", r["ref"], r["phase"],
                        _safe(r.get("detail")), _safe(r.get("your_answer"))])
    else:  # rencana
        w.writerow(base + ["sumber", "ref", "misi", "percobaan", "semua_benar", "hasil_per_bagian", "alasan_siswa"])
        for r in rows:
            checks = r.get("checks") or {}
            w.writerow([_when(r["created_at"])] + _who(profiles, r["user_id"]) +
                       [r["source"], r["ref"], r.get("lesson_slug") or "", r.get("attempt", 1),
                        "ya" if r.get("all_correct") else "tidak",
                        "; ".join(f"{k}={'benar' if v else 'salah'}" for k, v in checks.items()), _safe(r.get("reason"))])
    return "﻿" + buf.getvalue()  # BOM agar karakter Indonesia/simbol terbaca benar


@bp.route("/export")
@login_required
def export_page():
    _require_admin()
    from .views import _base, _svc

    ctx = _base(_svc())
    counts = {}
    for key, spec in DATASETS.items():
        try:
            counts[key] = len(_all_rows(spec["table"], spec["order"]))
        except SupabaseError:
            counts[key] = None  # tabel belum ada (migrasi belum dijalankan)
    return render_template("pages/admin_export.html", **ctx, datasets=DATASETS, counts=counts)


@bp.route("/export/<dataset>.csv")
@login_required
def export_csv(dataset):
    _require_admin()
    if dataset not in DATASETS:
        abort(404)
    try:
        body = build_csv(dataset)
    except SupabaseError:
        abort(503)
    current_app.logger.info("Ekspor %s oleh %s", dataset, g.get("email"))
    stamp = datetime.now(WIB).strftime("%Y%m%d-%H%M")
    return Response(body, mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="scarline-{dataset}-{stamp}.csv"',
                             "Cache-Control": "no-store"})
