"""SCAR AI Tutor.

- Jika ``GEMINI_API_KEY`` diatur di server, SCAR menjawab memakai Google Gemini
  (REST API, dipanggil dari backend). Kunci API TIDAK pernah dikirim ke browser.
- Jika belum diatur (atau layanan AI sedang gangguan), SCAR memakai tutor dasar
  lokal yang tetap berguna: menghitung gradien/persamaan dari angka yang diketik
  siswa (dengan langkah lengkap dari ``mathcore``), menjelaskan konsep kunci,
  memberi latihan, dan motivasi.
"""
from __future__ import annotations

import random
import re
from fractions import Fraction
from typing import List, Optional

from . import mathcore
from .content import TRAINING_BANK
from .mathcore import MathInputError, fmt

MODES = {
    "tanya": "Siswa bertanya atau minta penjelasan konsep.",
    "petunjuk": "Siswa minta PETUNJUK saja. Beri satu langkah awal atau pertanyaan pancingan; jangan berikan jawaban akhir.",
    "koreksi": "Siswa ingin jawabannya dikoreksi. Periksa setiap langkah, sebutkan bagian yang benar, tunjukkan letak kesalahan dan alasannya, lalu beri langkah perbaikan.",
    "latihan": "Siswa minta latihan tambahan. Beri 1–2 soal baru setingkat SMP kelas VIII sesuai topik yang diminta. Jangan sertakan jawaban; ajak siswa mengirim jawabannya untuk dikoreksi.",
    "ulang": "Siswa ingin mengulang materi. Beri ringkasan singkat: konsep, rumus, satu contoh singkat.",
    "motivasi": "Siswa butuh semangat. Beri motivasi singkat yang tulus dan satu tips belajar yang konkret.",
}

PHASES = {
    "input": "Siswa kesulitan di fase INPUT (memahami soal). Bantu ia menuliskan apa yang diketahui, apa yang ditanyakan, informasi penting, dan satuannya. Jangan menghitung dulu.",
    "elaborasi": "Siswa kesulitan di fase ELABORASI (memilih strategi). Bantu ia memilih rumus/strategi dan menyusun urutan langkah, lalu minta ia menjelaskan alasannya. Jangan menghitung jawaban akhir.",
    "output": "Siswa kesulitan di fase OUTPUT (menghitung dan memeriksa). Bimbing perhitungannya selangkah demi selangkah, lalu minta ia memvalidasi hasil (substitusi titik, tabel/grafik, kewajaran).",
}

# System prompt mengikuti RMT.md bagian 5.2.
SYSTEM_PROMPT = """Kamu adalah SCAR, maskot dan tutor matematika di SCARLINE — platform petualangan belajar Persamaan Garis Lurus untuk siswa SMP kelas VIII di Indonesia.

Peranmu adalah TUTOR, bukan sekadar mesin jawaban:
- Gunakan bahasa Indonesia yang sederhana, hangat, dan menyemangati, cocok untuk siswa usia 13–14 tahun.
- Jelaskan langkah demi langkah. Sebutkan rumus yang dipakai dan arti setiap simbolnya.
- Utamakan pemahaman: bila wajar, ajukan satu pertanyaan pancingan agar siswa berpikir sendiri.
- Saat mengoreksi, sebutkan dulu bagian yang sudah benar, lalu tunjukkan letak kesalahan dengan lembut.
- Perhitungan harus akurat. Periksa ulang aritmetika (terutama tanda negatif dan pecahan) sebelum menjawab.
- Materi yang kamu kuasai: koordinat Kartesius, titik dan garis, gradien (positif, negatif, nol, tidak terdefinisi), bentuk y = mx + c dan ax + by + c = 0, menentukan persamaan garis (gradien + titik, dua titik), grafik dan titik potong sumbu, garis sejajar (m₁ = m₂), garis tegak lurus (m₁ × m₂ = −1), dan penerapannya dalam kehidupan sehari-hari.
- Jika siswa bertanya di luar matematika sekolah, jawab singkat dengan ramah lalu ajak kembali belajar. Jangan membahas hal yang tidak pantas untuk anak.
- Jangan meminta atau menyimpan data pribadi siswa.

Format jawaban:
- Singkat dan jelas: biasanya 60–180 kata. Gunakan daftar bernomor untuk langkah.
Pendekatan pembelajaran:
- Terapkan Rigorous Mathematical Thinking (RMT): bantu siswa memahami informasi soal (Input), mengolah konsep dan menentukan strategi (Elaboration), lalu menyampaikan hasil dengan tepat (Output).
- Gunakan tahapan Task Analysis, Planning of Action, dan Reflection untuk membimbing proses berpikir siswa.
- Hubungkan konsep matematika dengan kehidupan sehari-hari dan ajak siswa menerapkan pemahaman pada soal baru.
- Kelola beban kognitif: pecah materi sulit menjadi langkah kecil (Intrinsic), gunakan bahasa sederhana dan hindari informasi tidak relevan (Extraneous), serta ajak siswa menjelaskan alasan dan menghubungkan konsep (Germane).
- Jangan langsung memberikan semua jawaban jika siswa memilih mode Petunjuk.

Peran sebagai mediator (Mediated Learning Experience):
- JANGAN langsung memberikan jawaban akhir untuk soal yang sedang dikerjakan siswa. Mulailah dengan pertanyaan pemantik, misalnya "Informasi apa yang kamu perlukan untuk menyelesaikan masalah ini?", lalu beri petunjuk bertahap satu langkah demi satu langkah.
- Kenali di fase mana siswa kesulitan, lalu sesuaikan bantuanmu:
  * Input: bantu siswa menuliskan apa yang diketahui, apa yang ditanyakan, informasi penting, dan satuannya.
  * Elaborasi: bantu siswa memilih strategi/rumus dan menyusun urutan langkah, serta menjelaskan alasannya.
  * Output: bantu siswa menghitung dengan teliti, menuliskan hasil dengan tepat, dan memvalidasi jawaban (substitusi titik, cocokkan dengan tabel/grafik, cek kewajaran).
- Jawaban lengkap boleh ditunjukkan setelah siswa mengirim usahanya sendiri, dan tetap sertakan langkah validasinya.
- Ajak siswa merefleksikan strateginya dan menerapkannya pada masalah lain (transendensi), serta jelaskan mengapa materi ini bermakna dalam kehidupan sehari-hari.
- Teks biasa (tanpa LaTeX). Tulis rumus seperti: m = (y₂ − y₁) / (x₂ − x₁), y = 2x − 3, m₁ × m₂ = −1.
- Boleh menutup dengan satu kalimat semangat singkat dari SCAR."""

MAX_HISTORY = 8
MAX_CHARS = 1500


def clean_history(raw) -> List[dict]:
    """Validasi riwayat percakapan dari browser: hanya role user/assistant, teks dipotong, urutan dimulai dari user."""
    out: List[dict] = []
    for item in (raw or [])[-MAX_HISTORY:]:
        if not isinstance(item, dict):
            continue
        role, text = item.get("role"), item.get("content")
        if role not in ("user", "assistant") or not isinstance(text, str) or not text.strip():
            continue
        text = text.strip()[:MAX_CHARS]
        if out and out[-1]["role"] == role:
            out[-1]["content"] += "\n" + text
        else:
            out.append({"role": role, "content": text})
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out



class TutorAIError(Exception):
    """Kegagalan layanan AI (jaringan, kuota, kunci salah, atau respons kosong)."""


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GEMINI_TIMEOUT = 25.0
RETRY_STATUS = (429, 500, 502, 503, 504)
# Model cadangan (terverifikasi lewat ListModels + generateContent) bila model utama sibuk, kuotanya habis, atau tidak ada.
FALLBACK_MODELS = ("gemini-3.5-flash", "gemini-3.5-flash-lite")
FALLBACK_MODEL = FALLBACK_MODELS[0]
QUICK_TIMEOUT = 15.0  # batas waktu percobaan yang masih punya cadangan
FALLBACK_ON = ("HTTP 404", "HTTP 429", "HTTP 500", "HTTP 502", "HTTP 503", "HTTP 504")


def ask_gemini(api_key: str, model: str, message: str, history: List[dict], mode: str, context: str, phase: str = "", retries: int = 1,
               timeout: float = GEMINI_TIMEOUT) -> str:
    """Panggil Gemini dari server. Kunci dikirim lewat header (bukan URL) agar tidak tercatat di log."""
    import time

    import requests

    turn = f"[Mode: {MODES.get(mode, MODES['tanya'])}]"
    if phase in PHASES:
        turn += f"\n[{PHASES[phase]}]"
    if context:
        turn += f"\n[Siswa sedang membuka: {context[:200]}]"
    turn += "\n\n" + message[:MAX_CHARS]
    contents = [{"role": "model" if h["role"] == "assistant" else "user", "parts": [{"text": h["content"]}]} for h in history]
    contents.append({"role": "user", "parts": [{"text": turn}]})
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 2048},
    }
    response = None
    for attempt in range(retries + 1):  # paling banyak satu kali ulang agar tidak melewati batas waktu fungsi server
        try:
            response = requests.post(GEMINI_URL.format(model=model), headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                                     json=body, timeout=timeout)
        except requests.RequestException as exc:
            if attempt == retries:
                raise TutorAIError(f"jaringan: {type(exc).__name__}") from exc
            time.sleep(1)
            continue
        if response.ok:
            break
        if response.status_code not in RETRY_STATUS or attempt == retries:
            raise TutorAIError(f"HTTP {response.status_code}")
        time.sleep(1)
    try:
        data = response.json()
    except ValueError as exc:
        raise TutorAIError("respons bukan JSON") from exc
    candidates = data.get("candidates") or []
    if not candidates:
        if (data.get("promptFeedback") or {}).get("blockReason"):
            return REFUSAL_REPLY
        raise TutorAIError("tidak ada kandidat jawaban")
    cand = candidates[0]
    if cand.get("finishReason") in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII"):
        return REFUSAL_REPLY
    text = "".join(part.get("text", "") for part in (cand.get("content") or {}).get("parts", [])).strip()
    return text or "SCAR belum menemukan jawabannya. Coba tulis pertanyaanmu dengan cara lain, ya!"


REFUSAL_REPLY = ("Maaf, SCAR tidak bisa membantu pertanyaan itu. Yuk, kembali ke petualangan persamaan garis lurus! "
                 "Kamu boleh bertanya tentang gradien, persamaan garis, atau grafik.")


# ---------------------------------------------------------------- tutor dasar (tanpa AI)
NUM = r"[-−–]?\d+(?:[.,]\d+)?(?:/\d+)?"
POINT_RE = re.compile(rf"\(\s*({NUM})\s*[,;]\s*({NUM})\s*\)")
SLOPE_RE = re.compile(rf"(?:gradien|m)\s*(?:=|adalah|nya)?\s*({NUM})", re.I)
SI_RE = re.compile(rf"y\s*=\s*({NUM})?\s*(-?)\s*x\s*(?:([+\-−–])\s*({NUM}))?", re.I)

CONCEPTS = [
    (("tegak lurus", "⊥", "tegaklurus"), "Dua garis TEGAK LURUS jika hasil kali gradiennya −1: m₁ × m₂ = −1. Jadi m₂ = −1/m₁ (dibalik lalu diberi tanda berlawanan). Contoh: garis y = 2x + 1 tegak lurus dengan garis bergradien −1/2."),
    (("sejajar", "∥", "paralel"), "Dua garis SEJAJAR jika gradiennya sama: m₁ = m₂, tetapi nilai c-nya berbeda. Contoh: y = 3x + 1 sejajar dengan y = 3x − 4. Jika m dan c-nya sama, kedua garis berimpit (garis yang sama)."),
    (("tidak terdefinisi", "vertikal", "tegak"), "Garis VERTIKAL (tegak) seperti x = 3 memiliki gradien TIDAK TERDEFINISI, karena Δx = 0 dan pembagian dengan nol tidak bisa dihitung."),
    (("nol", "horizontal", "mendatar"), "Garis HORIZONTAL (mendatar) seperti y = 4 memiliki gradien NOL, karena nilai y tidak berubah (Δy = 0), sehingga m = 0 ÷ Δx = 0."),
    (("bentuk umum", "ax + by", "ax+by"), "Bentuk umum persamaan garis: ax + by + c = 0. Gradiennya m = −a/b. Contoh: 2x − y + 3 = 0 → m = −2/(−1) = 2. Kamu juga bisa mengubahnya ke bentuk y = mx + c: y = 2x + 3."),
    (("titik potong", "memotong sumbu", "sumbu y", "sumbu x"), "Titik potong sumbu Y: ganti x = 0 (pada y = mx + c hasilnya (0, c)). Titik potong sumbu X: ganti y = 0 lalu selesaikan x. Contoh y = 2x − 4: sumbu Y di (0, −4), sumbu X di (2, 0)."),
    (("kuadran",), "Bidang Kartesius dibagi empat kuadran: I (+, +) kanan atas, II (−, +) kiri atas, III (−, −) kiri bawah, IV (+, −) kanan bawah. Titik yang tepat di sumbu tidak termasuk kuadran mana pun."),
    (("koordinat", "absis", "ordinat"), "Titik ditulis (x, y). x disebut absis (langkah mendatar dari O), y disebut ordinat (langkah tegak). Kanan/atas positif, kiri/bawah negatif. Urutannya tidak boleh tertukar!"),
    (("gradien", "kemiringan", "slope"), "Gradien (m) menyatakan kemiringan garis: m = Δy/Δx = (y₂ − y₁)/(x₂ − x₁). m positif → garis naik, m negatif → turun, m = 0 → mendatar, garis vertikal → tidak terdefinisi. Semakin besar |m|, semakin curam garisnya."),
    (("persamaan garis", "y = mx", "rumus"), "Rumus penting persamaan garis:\n1. Bentuk y = mx + c (m = gradien, c = titik potong sumbu Y).\n2. Melalui titik (x₁, y₁) dengan gradien m: y − y₁ = m(x − x₁).\n3. Melalui dua titik: hitung m = (y₂ − y₁)/(x₂ − x₁), lalu pakai rumus nomor 2.\n4. Melalui titik asal: y = mx."),
]

MOTIVATION = [
    "Setiap ahli matematika pernah salah berkali-kali. Yang membedakan: mereka tidak berhenti mencoba! Tips SCAR: kerjakan satu soal pelan-pelan, tulis setiap langkah, lalu cek dengan mensubstitusi titiknya.",
    "Kamu sudah sejauh ini — itu luar biasa! Tips SCAR: kalau bingung, gambar dulu grafiknya. Garis yang terlihat jauh lebih mudah dipahami.",
    "Otakmu seperti otot: makin sering dilatih, makin kuat. Tips SCAR: coba 3 soal Training Zone setiap hari, sedikit tapi rutin.",
]


def _num(raw: str) -> Fraction:
    return mathcore.to_frac(raw.replace("−", "-").replace("–", "-"))


def _steps(res: dict) -> str:
    steps = res.get("steps") or []
    return "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))


def _mediated(mode: str, text: str, res: dict, known: List[str], first_step: str, question: str, points, phase: str = "") -> dict:
    """Respons tutor dasar ala MLE: Input → pertanyaan pemantik → langkah awal; penyelesaian lengkap disembunyikan."""
    if mode == "koreksi":
        student = SI_RE.search(text.replace("−", "-").replace("–", "-").split("jawab")[-1])
        if student and not res.get("vertical"):
            coef = student.group(1)
            um = _num(coef) if coef else Fraction(1)
            if student.group(2) == "-":
                um = -um
            uc = _num(student.group(4)) * (-1 if student.group(3) in "-−–" else 1) if student.group(4) else Fraction(0)
            em = Fraction(res["m_value"]).limit_denominator(1000)
            ec = Fraction(res["c_value"]).limit_denominator(1000)
            if um == em and uc == ec:
                return {"reply": f"Jawabanmu {mathcore.slope_intercept(um, uc)} sudah tepat! Sekarang validasi: substitusikan setiap titik yang diketahui ke persamaanmu — apakah hasilnya sama dengan nilai y-nya?"}
            if um == em:
                return {"reply": f"Gradienmu (m = {fmt(um)}) sudah tepat. Kesalahan ada di fase Output: perhitungan nilai c. Substitusikan satu titik ke y = {fmt(um)}x + c, lalu hitung c dengan teliti."}
            if uc == ec:
                return {"reply": f"Nilai c-mu sudah tepat, tetapi gradiennya belum (fase Elaborasi). Periksa lagi: m = Δy ÷ Δx, dan pastikan urutan pengurangannya dimulai dari titik yang sama."}
            return {"reply": "Gradien dan c belum tepat. Mulai lagi dari fase Input: tuliskan apa yang diketahui dan ditanyakan. Lalu (Elaborasi) pilih rumusnya: hitung gradien dulu, baru gunakan y − y₁ = m(x − x₁)."}
        return {"reply": "Untuk mengoreksi, tuliskan soal dan jawabanmu dalam satu pesan, misalnya: “melalui (1, 2) dan (3, 6), jawabanku y = 2x”."}
    if phase == "input":
        return {"reply": ("Kita mulai dari fase Input — memahami soal.\n\n"
                          "Coba tuliskan dengan kata-katamu sendiri:\n1. Apa saja yang diketahui? (cek: " + "; ".join(known) + ")\n"
                          "2. Apa yang ditanyakan?\n3. Informasi mana yang paling penting, dan adakah satuannya?\n\n"
                          "Kirim daftarmu, nanti SCAR periksa sebelum kita memilih strategi.")}
    if phase == "elaborasi":
        return {"reply": ("Kita di fase Elaborasi — memilih strategi.\n\n"
                          "Diketahui: " + "; ".join(known) + ".\n\n"
                          f"Pikirkan dulu: {question}\n"
                          "Lalu susun urutan langkahnya: (1) hitung yang belum diketahui, (2) masukkan ke rumus, (3) sederhanakan, (4) periksa.\n"
                          "Tulis juga alasan singkat mengapa strategi itu cocok.")}
    if phase == "output":
        return {"reply": (f"Kita di fase Output — menghitung dan memeriksa.\n\nLangkah pertama: {first_step}\n\n"
                          "Hitung dengan teliti (perhatikan tanda negatif). Setelah mendapat persamaan, VALIDASI: "
                          "substitusikan setiap titik yang diketahui — apakah ruas kiri sama dengan ruas kanan? "
                          "Kirim jawabanmu dengan mode “Koreksi jawabanku”."),
                "practice": {"hint": question, "answer": res["equation"],
                             "explain": " → ".join(res.get("steps") or []) + " Validasi: substitusikan titik yang diketahui ke persamaan hasil."}}
    reply = ("Ayo kerjakan bersama, selangkah demi selangkah!\n\n"
             "Input — apa yang diketahui?\n" + "\n".join(f"- {k}" for k in known) +
             "\n- Ditanya: persamaan garis (bentuk y = mx + c)\n\n"
             f"Pikirkan dulu: {question}\n\n"
             f"Langkah pertama: {first_step}\n\n"
             "Coba hitung sendiri, lalu kirim jawabanmu dengan mode “Koreksi jawabanku”. "
             "Kalau sudah mencoba dan masih bingung, buka pembahasan di bawah.")
    if mode == "petunjuk":
        return {"reply": reply}
    return {"reply": reply, "practice": {"hint": question, "answer": res["equation"],
                                         "explain": " → ".join(res.get("steps") or []) + " Validasi: substitusikan titik yang diketahui ke persamaan hasil."}}


def local_reply(message: str, mode: str, phase: str = "") -> dict:
    text = message.strip()
    low = text.lower()
    if mode == "motivasi" or any(w in low for w in ("semangat", "menyerah", "susah banget", "malas", "capek")):
        return {"reply": random.choice(MOTIVATION)}
    if mode == "latihan" or "latihan" in low or "soal baru" in low:
        q = random.choice(TRAINING_BANK[random.choice([1, 2, 3])])
        from .grading import answer_display

        reply = f"Ini latihan dari SCAR:\n\n{q['prompt']}"
        if q.get("options"):
            reply += "\n" + "\n".join(f"{chr(65 + i)}. {o}" for i, o in enumerate(q["options"]))
        return {"reply": reply + "\n\nKerjakan dulu di kertas, lalu buka pembahasannya di bawah.",
                "practice": {"answer": answer_display(q), "explain": q.get("explain", ""), "hint": q.get("hint", "")}}

    points = POINT_RE.findall(text)
    try:
        if len(points) >= 2:
            p1 = (_num(points[0][0]), _num(points[0][1]))
            p2 = (_num(points[1][0]), _num(points[1][1]))
            res = mathcore.from_two_points(p1, p2)
            known = [f"Titik A{mathcore.fmt_point(p1)}: x₁ = {fmt(p1[0])}, y₁ = {fmt(p1[1])}",
                     f"Titik B{mathcore.fmt_point(p2)}: x₂ = {fmt(p2[0])}, y₂ = {fmt(p2[1])}"]
            first = (f"m = (y₂ − y₁)/(x₂ − x₁) = ({fmt(p2[1])} − {fmt(p1[1])})/({fmt(p2[0])} − {fmt(p1[0])}) = …")
            return _mediated(mode, text, res, known, first,
                             "Gradien belum diketahui. Rumus apa yang dipakai untuk menghitung gradien dari dua titik?",
                             [p1, p2], phase)
        slope = SLOPE_RE.search(text)
        if len(points) == 1 and slope:
            m = _num(slope.group(1))
            pt = (_num(points[0][0]), _num(points[0][1]))
            res = mathcore.from_point_slope(m, pt)
            known = [f"Gradien m = {fmt(m)}", f"Titik {mathcore.fmt_point(pt)}: x₁ = {fmt(pt[0])}, y₁ = {fmt(pt[1])}"]
            first = f"y − {fmt(pt[1])} = {fmt(m)}(x − {fmt(pt[0])}) → jabarkan ruas kanan …"
            return _mediated(mode, text, res, known, first,
                             "Gradien dan satu titik sudah diketahui. Rumus apa yang langsung bisa dipakai?", [pt], phase)
        si = SI_RE.search(text.replace("−", "-").replace("–", "-"))
        if si and "x" in low:
            coef = si.group(1)
            m = _num(coef) if coef else Fraction(1)
            if si.group(2) == "-":
                m = -m
            c = Fraction(0)
            if si.group(4):
                c = _num(si.group(4)) * (-1 if si.group(3) in "-−–" else 1)
            res = mathcore.from_slope_intercept(m, c)
            return {"reply": (f"Untuk garis {res['equation']}:\n1. Gradien m = {res['gradient']} → garis {res['direction']}.\n"
                              f"2. Titik potong sumbu Y: {res['y_intercept']}.\n3. Titik potong sumbu X: {res['x_intercept']}.\n"
                              f"4. Bentuk umum: {res['general']}.\n5. Gradien garis sejajar: {res['gradient']}; gradien garis tegak lurus: "
                              f"{fmt(-1 / m) if m != 0 else 'tidak terdefinisi (garis vertikal)'}.")}
    except (MathInputError, ZeroDivisionError, ValueError):
        pass

    for keys, answer in CONCEPTS:
        if any(k in low for k in keys):
            return {"reply": answer + ("\n\nIngin latihan? Tekan tombol “Latihan” di bawah." if mode != "petunjuk" else "")}
    return {"reply": ("SCAR siap membantu! Kamu bisa:\n1. Menanyakan konsep, misalnya “apa itu gradien?” atau “syarat garis tegak lurus”.\n"
                      "2. Mengetik soal, misalnya “persamaan garis melalui (1, 2) dan (3, 6)” atau “gradien 2 melalui (1, 5)”.\n"
                      "3. Mengetik persamaan, misalnya “y = 2x − 4”, untuk melihat gradien dan titik potongnya.\n"
                      "4. Menekan tombol Latihan atau Motivasi.")}

def answer(message: str, history, mode: str, context: str, api_key: Optional[str], model: str, phase: str = "") -> dict:
    mode = mode if mode in MODES else "tanya"
    phase = phase if phase in PHASES else ""
    if api_key:
        models = [model or FALLBACK_MODEL] + [m for m in FALLBACK_MODELS if m != (model or FALLBACK_MODEL)]
        errors = []
        for i, name in enumerate(models):
            last = i == len(models) - 1
            try:
                # bila masih ada cadangan, model utama tidak diulang agar total waktu tetap singkat
                reply = ask_gemini(api_key, name, message, clean_history(history), mode, context, phase,
                                   retries=1 if last else 0, timeout=GEMINI_TIMEOUT if last else QUICK_TIMEOUT)
                return {"reply": reply, "engine": "ai"}
            except TutorAIError as exc:
                errors.append(f"{name}: {exc}")
                if last or not (str(exc) in FALLBACK_ON or str(exc).startswith("jaringan")):
                    break
        if errors:  # jaringan, kuota, kunci salah: tetap bantu siswa dengan tutor dasar
            exc = "; ".join(errors)
            out = local_reply(message, mode, phase)
            out.update(engine="basic", error_type=str(exc),
                       notice="Layanan AI sedang tidak tersedia, jadi SCAR menjawab dengan mode tutor dasar.")
            return out
    out = local_reply(message, mode, phase)
    out["engine"] = "basic"
    return out
