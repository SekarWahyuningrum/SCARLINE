"""Penilaian aktivitas RMT dan diagnosis kesalahan berdasarkan fungsi kognitif.

Tiga fase fungsi kognitif (Feuerstein, dipakai dalam model RMT):
- input     : memahami informasi — apa yang diketahui dan ditanyakan, membaca koordinat/tanda dengan tepat.
- elaborasi : memilih strategi, rumus, atau urutan langkah yang tepat.
- output    : melakukan perhitungan, menyajikan hasil, dan memvalidasi jawaban.
"""
from __future__ import annotations

from fractions import Fraction
from typing import Any, Dict, List, Optional, Tuple

from .mathcore import MathInputError, to_frac

PHASE_LABELS = {"input": "Input", "elaborasi": "Elaborasi", "output": "Output"}
REASON_MIN_CHARS = 15
ROMAN = {"I": "1", "II": "2", "III": "3", "IV": "4"}


def _frac(value) -> Optional[Fraction]:
    try:
        return to_frac(value)
    except (MathInputError, ValueError, TypeError, ZeroDivisionError):
        return None


# ---------------------------------------------------------------- rencana penyelesaian (Elaborasi)
def check_plan(plan: dict, data: dict) -> dict:
    """Nilai rencana siswa. Mengembalikan hasil per bagian, umpan balik, dan daftar diagnosis."""
    parts: Dict[str, dict] = {}
    diagnoses: List[Tuple[str, str, str]] = []

    try:
        known = sorted({int(i) for i in (data.get("known") or [])})
    except (TypeError, ValueError):
        known = []
    ok = known == sorted(plan["known_correct"])
    parts["known"] = {"ok": ok, "feedback": "" if ok else plan["known_feedback"]}
    if not ok:
        diagnoses.append(("input", "diketahui", "Belum tepat memilih informasi yang diketahui."))

    try:
        asked = int(data.get("asked"))
    except (TypeError, ValueError):
        asked = -1
    ok = asked == plan["asked_correct"]
    parts["asked"] = {"ok": ok, "feedback": "" if ok else "Baca kalimat perintah soal: apa yang diminta untuk ditentukan?"}
    if not ok:
        diagnoses.append(("input", "ditanya", "Belum tepat menentukan hal yang ditanyakan."))

    try:
        strategy = int(data.get("strategy"))
    except (TypeError, ValueError):
        strategy = -1
    ok = strategy == plan["strategy_correct"]
    if ok:
        parts["strategy"] = {"ok": True, "feedback": ""}
    else:
        phase, fb = plan["strategy_feedback"].get(strategy, ("elaborasi", "Pilih strategi yang sesuai dengan informasi yang diketahui."))
        parts["strategy"] = {"ok": False, "feedback": fb}
        diagnoses.append((phase, "strategi", fb))

    try:
        order = [int(i) for i in (data.get("order") or [])]
    except (TypeError, ValueError):
        order = []
    ok = order == list(range(len(plan["steps"])))
    if ok:
        parts["order"] = {"ok": True, "feedback": ""}
    else:
        if len(order) != len(plan["steps"]):
            fb = "Susun semua langkah terlebih dahulu (ketuk langkah sesuai urutan)."
        else:
            first = next(i for i, k in enumerate(order) if k != i)
            fb = f"Langkah ke-{first + 1} belum tepat. Apa yang harus diketahui lebih dulu sebelum langkah itu bisa dikerjakan?"
        parts["order"] = {"ok": False, "feedback": fb}
        diagnoses.append(("elaborasi", "urutan", "Urutan langkah penyelesaian belum tepat."))

    reason = " ".join(str(data.get("reason") or "").split())[:1000]
    ok = len(reason) >= REASON_MIN_CHARS and len(reason.split()) >= 3
    parts["reason"] = {"ok": ok, "feedback": "" if ok else "Tuliskan alasanmu memilih strategi itu dalam satu kalimat (minimal 3 kata)."}

    return {"parts": parts, "all_correct": all(p["ok"] for p in parts.values()), "diagnoses": diagnoses, "reason": reason,
            "answers": {"known": known, "asked": asked, "strategy": strategy, "order": order}}


# ---------------------------------------------------------------- contoh setengah jadi
def check_faded(faded: dict, answers: dict) -> dict:
    results: Dict[str, dict] = {}
    diagnoses: List[Tuple[str, str, str]] = []
    for line in faded["lines"]:
        key = line.get("blank")
        if not key:
            continue
        raw = str((answers or {}).get(key, "")).strip()
        norm = ROMAN.get(raw.upper(), raw)
        if line.get("money"):
            from .grading import normalize_money

            norm = normalize_money(norm)
        user, expected = _frac(norm), _frac(line["answer"])
        if user is not None and user == expected:
            results[key] = {"ok": True, "feedback": "Tepat!"}
            continue
        phase, fb = line["default"]
        for wrong_raw, (ph, msg) in line.get("wrong", {}).items():
            if user is not None and _frac(wrong_raw) == user:
                phase, fb = ph, msg
                break
        if not raw:
            fb = "Isi bagian yang kosong ini dulu."
        elif user is None:
            fb = "Tulis jawabanmu sebagai angka, misalnya 3 atau 1/2."
        results[key] = {"ok": False, "feedback": fb, "phase": phase}
        if raw:
            diagnoses.append((phase, key, fb))
    return {"results": results, "all_correct": all(r["ok"] for r in results.values()), "diagnoses": diagnoses}


# ---------------------------------------------------------------- diagnosis jawaban soal
def diagnose_answer(q: dict, raw: Any) -> Tuple[str, str]:
    """Klasifikasikan jawaban salah ke fase Input/Elaborasi/Output."""
    t = q.get("type")
    if t == "mc":
        try:
            idx = int(raw)
        except (TypeError, ValueError):
            idx = -1
        tagged = (q.get("option_phase") or {}).get(idx) or (q.get("option_phase") or {}).get(str(idx))
        if tagged:
            return tagged[0], tagged[1]
        return "elaborasi", "Konsep atau strategi yang dipilih belum tepat."
    if t == "tf":
        return "elaborasi", "Kesimpulan tentang pernyataan belum tepat; periksa konsep yang mendasarinya."
    if t == "point":
        try:
            ux, uy = (_frac(v) for v in raw)
            ex, ey = (_frac(v) for v in q["answer"])
        except (TypeError, ValueError):
            return "input", "Titik belum dipilih dengan benar."
        if (ux, uy) == (ey, ex):
            return "input", "Urutan (x, y) tertukar saat membaca koordinat."
        if ux is not None and ex is not None and (ux == -ex or uy == -ey):
            return "input", "Arah/tanda koordinat terbaca terbalik."
        return "output", "Posisi titik yang ditempatkan belum tepat."
    if t == "num":
        user, expected = _frac(raw), _frac(q["answer"])
        if user is None or expected is None:
            return "output", "Format jawaban belum tepat."
        if expected != 0 and user == -expected:
            return "output", "Tanda hasil perhitungan terbalik."
        if expected != 0 and user != 0 and (user == 1 / expected or user == -1 / expected):
            return "elaborasi", "Rumus terbalik (Δx ÷ Δy, bukan Δy ÷ Δx)."
        return "output", "Hasil perhitungan belum tepat."
    if t == "line":
        if not isinstance(raw, dict):
            return "output", "Persamaan belum diisi lengkap."
        um, uc = _frac(raw.get("m")), _frac(raw.get("c"))
        em, ec = _frac(q["answer"]["m"]), _frac(q["answer"]["c"])
        if um == em:
            return "output", "Gradien sudah tepat, tetapi perhitungan nilai c belum tepat."
        if uc == ec and um is not None and em is not None and um == -em:
            return "output", "Tanda gradien terbalik saat menghitung."
        if uc == ec:
            return "elaborasi", "Nilai c tepat, tetapi cara menentukan gradien belum tepat."
        return "elaborasi", "Strategi menyusun persamaan (gradien dan c) belum tepat."
    return "elaborasi", "Strategi penyelesaian belum tepat."
