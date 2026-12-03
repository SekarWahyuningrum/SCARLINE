# RMT.md — Rancangan Implementasi Rigorous Mathematical Thinking di SCARLINE

Dokumen ini menjadi acuan implementasi model **Rigorous Mathematical Thinking (RMT)** dalam SCARLINE (Persamaan Garis Lurus, SMP kelas VIII).

**Sumber yang dipakai:**
1. Ringkasan bab 1–6 dan simpulan buku *Rigorous Mathematical Thinking: Conceptual Formation in the Mathematics Classroom* (James T. Kinard, Sr. & Alex Kozulin), dari dokumen yang diberikan pemilik proyek.
2. Hasil audit RMT terhadap SCARLINE.
3. Rancangan revisi dari pemilik proyek: prioritas Input, Elaborasi, Output, refleksi, anti-tebakan, *psychological tools*, MLE, contoh setengah jadi, diagnosis kesalahan, dan tutor AI.

> **Catatan kejujuran.** Bagian 1 merangkum teori dari sumber nomor 1. Fase A–E di bagian 2 adalah **rancangan instruksional SCARLINE**: urutan layar belajar yang memetakan komponen RMT. Fase A–E **bukan** tahapan resmi yang dirumuskan Kinard & Kozulin. Struktur tiga fase RMT dalam buku asli (*cognitive development*, *content-as-process learning*, *cognitive conceptual construction practice*) belum terverifikasi dari dokumen sumber, sehingga **perlu dicek ke buku aslinya** sebelum dikutip dalam karya ilmiah.

---

## 1. Landasan teori (dari sumber nomor 1)

| Konsep | Isi | Asal |
|---|---|---|
| RMT | Siswa secara aktif menginternalisasi alat psikologis matematika lalu memakainya untuk mengorganisasi, meregulasi, dan mentransformasikan pemikirannya saat memecahkan masalah. | Bab 5 |
| Fungsi kognitif (Feuerstein) | **Input** (mengumpulkan informasi dengan tepat), **Elaborasi** (mengolah: sebab-akibat, bagian-keseluruhan, penalaran), **Output** (mengomunikasikan jawaban dengan tepat, menghindari *trial-and-error*). | Bab 4 |
| Learning Activity (Vygotsky/Davydov) | Tiga elemen inti: **analisis tugas**, **perencanaan tindakan**, dan **refleksi**. | Bab 3 |
| MLE (Feuerstein) | Tiga kriteria: **intensionalitas & resiprositas**, **transendensi**, **makna**. | Bab 4 |
| *Psychological tools* | Tanda & simbol, organizer grafis (tabel, garis bilangan, bidang koordinat X-Y), rumus & persamaan, bahasa matematika. | Bab 1 dan 3 |
| Konsep sehari-hari → konsep ilmiah | Intuisi empiris siswa diubah menjadi konsep yang sistematis dan generatif. | Bab 3 dan 5 |
| Asesmen dinamis | Format *sandwich* (pre-test → intervensi → post-test) dan *cake* (petunjuk bertahap saat tes). | Bab 3 dan 4 |
| Siklus penyelidikan | Representasi → Manipulasi → Validasi. | Bab 6 |
| Metakognisi | Siswa memantau, mengevaluasi, dan merefleksikan strategi pemecahan masalahnya sendiri. | Bab 5 |

## 2. Alur belajar per misi: Fase A–E (rancangan SCARLINE)

Satu fase ditampilkan dalam satu layar, dengan tombol **Kembali** dan **Lanjut** serta indikator kemajuan. Siswa harus menyelesaikan aktivitas wajib di setiap fase sebelum boleh lanjut. Fase terakhir yang dicapai disimpan (tabel `lesson_phase_progress`), sehingga siswa bisa melanjutkan dari fase yang sama. Untuk misi yang sudah selesai, semua fase terbuka sebagai mode ulasan.

| Fase | Nama layar | Isi | Komponen RMT | Syarat lanjut |
|---|---|---|---|---|
| **A** | Makna & Orientasi | Sapaan SCAR, tujuan pembelajaran, pertanyaan makna (siswa menjawab dulu, lalu membuka jawaban SCAR), contoh kehidupan sehari-hari, fakta menarik | MLE *meaning*, intensionalitas; konsep sehari-hari | Pertanyaan makna sudah dijawab atau dibuka |
| **B** | Input & Alat Psikologis | Konsep inti, rumus beserta arti simbol, ilustrasi bidang Kartesius, representasi bertahap **verbal → tabel → grafik → persamaan** | Fungsi Input; *psychological tools*; konsep ilmiah | Keempat representasi sudah dibuka |
| **C** | Elaborasi | Setiap contoh: **Input** (Diketahui, Ditanya, Informasi penting, Satuan) → **rencana wajib** (diketahui → ditanya → strategi/rumus → urutan langkah → alasan) → **Output** (langkah, jawaban akhir, validasi). Dilanjutkan aktivitas interaktif. | Fungsi Elaborasi; analisis tugas dan perencanaan tindakan; MLE resiprositas | Semua rencana contoh sudah diperiksa |
| **D** | Output & Latihan Terbimbing | Contoh setengah jadi (*faded worked example*), lalu mini quiz dengan umpan balik dan diagnosis | Fungsi Output; validasi; mengurangi *trial-and-error* | Contoh setengah jadi benar dan mini quiz lulus |
| **E** | Refleksi & Transendensi | Jurnal refleksi (3 pertanyaan), pertanyaan generalisasi, rangkuman, tombol selesaikan misi | Refleksi/metakognisi; MLE transendensi | Refleksi tersimpan (syarat menyelesaikan misi) |

### 2.1 Format contoh soal (wajib di semua misi)
1. **Input:** Diketahui, Ditanya, Informasi penting, Satuan (jika relevan).
2. **Elaborasi:** sebelum langkah perhitungan dibuka, siswa wajib:
   1. mengidentifikasi informasi yang diketahui;
   2. menentukan hal yang ditanyakan;
   3. memilih strategi atau rumus;
   4. menyusun urutan langkah;
   5. menuliskan alasan pemilihan strategi.

   Server menilai setiap bagian. Pilihan yang salah dijawab dengan umpan balik spesifik dan pertanyaan pemantik. Setelah 3 kali percobaan, rencana yang benar ditunjukkan, tetapi hanya jika siswa sudah menulis alasan.
3. **Output:** langkah penyelesaian, jawaban akhir, lalu **validasi**: substitusi kembali, kecocokan titik dengan persamaan, kecocokan dengan tabel atau grafik (jika relevan), dan kewajaran hasil sesuai konteks.

Materi yang dipakai adalah Persamaan Garis Lurus. Prosedur eliminasi SPLDV **tidak** digunakan. Kasus dua tarif diselesaikan sebagai titik potong dua garis.

### 2.2 Contoh setengah jadi
Minimal satu per misi, ditempatkan sebelum mini quiz. Informasi yang diketahui dan rumusnya sudah tersedia, dan beberapa langkah dikosongkan. Setiap isian dinilai server dengan umpan balik yang menunjuk jenis kesalahannya (Input, Elaborasi, atau Output).

### 2.3 Refleksi (wajib di akhir misi)
1. Apa konsep atau strategi matematika yang saya pelajari?
2. Bagaimana saya menyelesaikan permasalahan tersebut?
3. Apa yang masih membingungkan, dan bagaimana saya dapat memperbaikinya?

Ditambah pertanyaan **generalisasi**, misalnya "Apakah strategi ini dapat digunakan untuk masalah lain?" Setiap kiriman refleksi disimpan sebagai baris baru (`rmt_reflections`), sehingga refleksi lama tidak tertimpa.

## 3. Diagnosis kesalahan berdasarkan fungsi kognitif

| Fase | Contoh kesalahan dalam materi Persamaan Garis Lurus |
|---|---|
| **Input** | Urutan (x, y) tertukar, tanda koordinat terbaca terbalik, nilai y suatu titik dianggap sebagai c, salah menentukan apa yang diketahui atau ditanyakan |
| **Elaborasi** | Memilih rumus yang tidak sesuai, gradien terbalik (Δx/Δy), urutan langkah keliru, syarat sejajar/tegak lurus tertukar |
| **Output** | Salah hitung, tanda hasil terbalik, nilai c salah padahal gradien benar, tidak memvalidasi |

Diagnosis dicatat dari rencana, contoh setengah jadi, jawaban salah di mini quiz/latihan/harian/misi rahasia/kehidupan nyata, dan alasan di permainan. Data disimpan di tabel `rmt_diagnoses` dan dapat diekspor admin. Pre-test dan post-test **tidak diubah**.

## 4. Permainan tanpa tebakan
Sebelum jawaban diperiksa, siswa wajib menunjukkan alasan matematisnya:

| Permainan | Alasan yang diminta |
|---|---|
| Parallel or Perpendicular? | Menuliskan gradien m₁ dan m₂ dari kedua persamaan |
| Line Detective | Menuliskan m dan c pelaku dari berkas petunjuk |
| Line Builder | Menuliskan Δy dan Δx dari dua titik bantu |
| Gradient Rush (ronde memilih garis) | Menuliskan Δy dan Δx garis yang dipilih |

Skor penuh hanya diberikan jika alasan dan jawaban sama-sama tepat. Jumlah kesempatan dikurangi supaya siswa tidak bisa menang hanya dengan eliminasi.

## 5. SCAR AI Tutor sebagai mediator MLE

### 5.1 Arsitektur
- Gemini dipanggil dari backend Flask (`/api/tutor`), tidak pernah dari browser.
- Kunci API disimpan di environment variable `GEMINI_API_KEY`, model di `GEMINI_MODEL`. Kunci dikirim lewat header, bukan URL.
- Pemakaian dibatasi 40 pertanyaan per jam per sesi.
- Jika AI tidak tersedia, tutor dasar lokal mengikuti prinsip yang sama.
- Siswa dapat memilih letak kesulitannya: **memahami soal (Input)**, **memilih strategi (Elaborasi)**, atau **menghitung & memeriksa (Output)**.

### 5.2 System prompt (prinsip)
SCAR adalah tutor dan **mediator**, bukan mesin jawaban:
1. **Tidak langsung memberi jawaban akhir.** Mulai dengan pertanyaan pemantik ("Informasi apa yang kamu perlukan untuk menyelesaikan masalah ini?"), lalu beri petunjuk bertahap satu langkah demi satu langkah.
2. **Sesuaikan bantuan dengan fase kesulitan:**
   - *Input:* bantu menuliskan yang diketahui, ditanyakan, informasi penting, dan satuan.
   - *Elaborasi:* bantu memilih strategi atau rumus dan menyusun urutan langkah, serta menanyakan alasannya.
   - *Output:* bantu menghitung dengan teliti dan **meminta siswa memvalidasi** hasilnya (substitusi titik, tabel/grafik, kewajaran).
3. Jawaban lengkap boleh ditunjukkan setelah siswa mengirim usahanya sendiri, dan tetap disertai validasi.
4. **Makna dan transendensi:** hubungkan dengan kehidupan sehari-hari, dan ajak siswa menerapkan strategi pada masalah lain.
5. Bahasa Indonesia yang sederhana dan hangat untuk siswa SMP. Rumus ditulis sebagai teks biasa (tanpa LaTeX). Perhitungan harus akurat.
6. Materi dibatasi pada Persamaan Garis Lurus. Pertanyaan di luar topik dijawab singkat lalu diarahkan kembali. Jangan meminta data pribadi.

## 6. Data dan keamanan
- **Migrasi `003_scarline_rmt.sql`** hanya menambah tabel `lesson_phase_progress`, `rmt_plans`, `rmt_reflections`, dan `rmt_diagnoses`. Semua tabel memakai RLS: siswa hanya membaca miliknya, penulisan hanya lewat server. Tidak ada tabel atau data lama yang diubah.
- **Ekspor `/admin/export`** (CSV pre/post-test, refleksi, diagnosis, rencana) hanya untuk akun yang memenuhi tiga syarat: login, email tercantum di `ADMIN_EMAILS`, dan memiliki `app_metadata.scarline_admin` yang dipasang lewat `scripts/grant_admin.py` dengan service role key.
