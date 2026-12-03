"""GAME 3 — Line Builder: pilih m dan c agar mesin menggambar garis target."""
from fractions import Fraction
from random import Random

from ..mathcore import MathInputError, fmt, slope_intercept
from .common import frac_options, lattice_points, pick_two_far

INFO = {
    "slug": "line-builder",
    "title": "Line Builder",
    "tagline": "Membangun Persamaan Garis",
    "icon": "gear",
    "story": "SCAR menemukan mesin pembuat garis yang rusak! Masukkan gradien (m) dan konstanta (c) yang tepat agar mesin menggambar garis yang sama persis dengan garis target.",
    "goal": "Memahami hubungan persamaan y = mx + c dengan grafiknya.",
    "mechanic": "Rakit persamaan dengan tuas m dan c",
    "rules": [
        "Garis target (putus-putus) digambar dengan dua titik bantu.",
        "Hitung dulu Δy dan Δx dari dua titik bantu — mesin tidak mau menyala tanpa alasanmu.",
        "Pilih tuas nilai m dan c. Mesin langsung menggambar garismu.",
        "Tekan UJI MESIN. Jika garismu berimpit dengan target, tantangan selesai!",
        "2 kesempatan per garis. Poin 100/60; separuhnya jika Δy dan Δx yang kamu tulis salah.",
    ],
    "levels": {"easy": "5 garis, gradien bulat", "medium": "6 garis, ada gradien 0 dan 1/2", "hard": "7 garis, gradien pecahan & lebih banyak pilihan"},
    "max_tries": 2,
}

M_POOLS = {
    "easy": ["1", "2", "3", "-1", "-2", "-3"],
    "medium": ["1", "-1", "2", "-2", "0", "1/2", "-1/2", "3"],
    "hard": ["1/2", "-1/2", "1/3", "-2/3", "3/2", "-3/2", "2", "-3", "2/3"],
}
COUNTS = {"easy": 5, "medium": 6, "hard": 7}


def generate(rng: Random, difficulty: str):
    limit = 6 if difficulty != "hard" else 8
    k = 4 if difficulty != "hard" else 5
    pool = M_POOLS[difficulty][:]
    rng.shuffle(pool)
    rounds = []
    used = set()
    i = 0
    while len(rounds) < COUNTS[difficulty]:
        m = Fraction(pool[i % len(pool)])
        i += 1
        c = Fraction(rng.randint(-4, 4) if difficulty != "hard" else rng.randint(-5, 5))
        if (m, c) in used:
            continue
        pts = lattice_points(m, c, limit - 1)
        if len(pts) < 2:
            continue
        used.add((m, c))
        two = pick_two_far(pts, rng, prefer_axis=(difficulty == "easy"))
        m_opts = frac_options(m, [-m, m + 1, m - 1, 2 * m, 1 / m if m else Fraction(1)], k, rng)
        c_opts = frac_options(c, [-c, c + 1, c - 2, c + 2, c - 1], k, rng)
        rounds.append({
            "public": {"points": [list(p) for p in two], "range": limit, "m_options": m_opts, "c_options": c_opts, "needs_reason": True},
            "q": {
                "type": "line",
                "answer": {"m": str(m), "c": str(c)},
                "hint": "Cari c dari titik potong dengan sumbu Y, lalu hitung m = Δy ÷ Δx dari dua titik bantu.",
                "explain": f"Garis target adalah {slope_intercept(m, c)}: gradien {fmt(m)} dan memotong sumbu Y di (0, {fmt(c)}).",
            },
        })
    return rounds


def _frac_in(value, label):
    from ..mathcore import to_frac

    try:
        return to_frac(value)
    except (MathInputError, ValueError, TypeError, ZeroDivisionError):
        raise MathInputError(f"Isi {label} dengan angka, misalnya 2, −3, atau 1/2.")


def check_reason(rnd: dict, reason: dict, answer) -> dict:
    """Alasan: Δy dan Δx antara dua titik bantu (harus konsisten dengan gradien garis)."""
    dy, dx = _frac_in(reason.get("dy"), "Δy"), _frac_in(reason.get("dx"), "Δx")
    (x1, y1), (x2, y2) = rnd["public"]["points"]
    m = Fraction(rnd["q"]["answer"]["m"])
    if dx == 0:
        return {"ok": False, "phase": "output", "feedback": "Δx tidak boleh 0 untuk dua titik ini. Hitung x₂ − x₁."}
    if abs(dx) == abs(x2 - x1) and dy / dx == m:
        return {"ok": True, "feedback": f"Δy ÷ Δx = {fmt(dy / dx)} — alasanmu tepat!"}
    if dy != 0 and dx / dy == m:
        return {"ok": False, "phase": "elaborasi", "feedback": "Terbalik: gradien = Δy ÷ Δx (perubahan tegak dibagi perubahan mendatar)."}
    if dy / dx == -m:
        return {"ok": False, "phase": "output", "feedback": "Tanda Δy atau Δx terbalik. Kurangkan dengan urutan titik yang sama: (y₂ − y₁) dan (x₂ − x₁)."}
    return {"ok": False, "phase": "input", "feedback": f"Baca lagi koordinat kedua titik bantu: ({x1}, {y1}) dan ({x2}, {y2})."}


def model_reason(rnd: dict) -> dict:
    (x1, y1), (x2, y2) = rnd["public"]["points"]
    return {"dy": str(y2 - y1), "dx": str(x2 - x1)}
