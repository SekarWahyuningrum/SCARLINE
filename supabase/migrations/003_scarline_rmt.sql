-- =====================================================================
-- SCARLINE — migrasi 003: data pembelajaran Rigorous Mathematical Thinking (RMT)
--
-- AMAN untuk database yang sudah berisi data:
--   * hanya MENAMBAH 4 tabel baru (create table if not exists),
--   * TIDAK mengubah, menimpa, atau menghapus tabel/kolom/data lama,
--   * setiap jawaban siswa disimpan sebagai baris baru (riwayat tidak ditimpa),
--   * boleh dijalankan ulang (idempotent).
-- Jalankan di Supabase Dashboard → SQL Editor setelah 002_scarline_features.sql.
-- =====================================================================

-- ---------------------------------------------------------------- kemajuan fase pembelajaran per misi
-- Menyimpan fase terakhir yang dicapai siswa di setiap misi agar bisa melanjutkan dari fase yang sama.
create table if not exists public.lesson_phase_progress (
  user_id          uuid not null references public.profiles (id) on delete cascade,
  lesson_slug      text not null references public.lessons (slug) on delete cascade,
  current_phase    text not null,
  completed_phases jsonb not null default '[]'::jsonb,
  updated_at       timestamptz not null default now(),
  primary key (user_id, lesson_slug)
);

-- ---------------------------------------------------------------- Elaborasi: rencana penyelesaian & alasan
-- Satu baris per pengiriman rencana (contoh soal, contoh setengah jadi, atau alasan di game).
create table if not exists public.rmt_plans (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null references public.profiles (id) on delete cascade,
  source       text not null check (source in ('contoh', 'setengah-jadi', 'game', 'latihan')),
  ref          text not null,                       -- id contoh / id soal / slug game + ronde
  lesson_slug  text,
  answers      jsonb not null default '{}'::jsonb,  -- isian siswa per bagian rencana
  checks       jsonb not null default '{}'::jsonb,  -- hasil pemeriksaan per bagian (benar/salah)
  reason       text not null default '' check (char_length(reason) <= 1000),
  all_correct  boolean not null default false,
  attempt      int not null default 1,
  created_at   timestamptz not null default now()
);
create index if not exists rmt_plans_user_idx on public.rmt_plans (user_id, ref, created_at desc);

-- ---------------------------------------------------------------- Refleksi (jurnal RMT) di akhir modul
-- Setiap kiriman refleksi disimpan sebagai baris baru; yang terbaru ditampilkan.
create table if not exists public.rmt_reflections (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null references public.profiles (id) on delete cascade,
  lesson_slug  text not null references public.lessons (slug) on delete cascade,
  learned      text not null check (char_length(learned) between 1 and 1000),   -- konsep/strategi yang dipelajari
  process      text not null check (char_length(process) between 1 and 1000),   -- cara menyelesaikan masalah
  confusion    text not null check (char_length(confusion) between 1 and 1000), -- yang masih membingungkan & rencana perbaikan
  transfer     text not null default '' check (char_length(transfer) <= 1000),  -- generalisasi (transendensi)
  created_at   timestamptz not null default now()
);
create index if not exists rmt_reflections_user_idx on public.rmt_reflections (user_id, lesson_slug, created_at desc);

-- ---------------------------------------------------------------- Diagnosis kesalahan per fungsi kognitif
create table if not exists public.rmt_diagnoses (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null references public.profiles (id) on delete cascade,
  source       text not null,                      -- misi, rencana, setengah-jadi, latihan, harian, final, game, ...
  ref          text not null,                      -- id soal / contoh / bagian rencana
  lesson_slug  text,
  topic        text,
  phase        text not null check (phase in ('input', 'elaborasi', 'output')),
  detail       text not null default '',           -- penjelasan singkat jenis kesalahan
  your_answer  text not null default '',
  created_at   timestamptz not null default now()
);
create index if not exists rmt_diagnoses_user_idx on public.rmt_diagnoses (user_id, created_at desc);

-- ---------------------------------------------------------------- RLS: siswa hanya membaca miliknya
alter table public.lesson_phase_progress enable row level security;
alter table public.rmt_plans             enable row level security;
alter table public.rmt_reflections       enable row level security;
alter table public.rmt_diagnoses         enable row level security;

do $$
declare t text;
begin
  foreach t in array array['lesson_phase_progress', 'rmt_plans', 'rmt_reflections', 'rmt_diagnoses']
  loop
    execute format('drop policy if exists "own rows read" on public.%I', t);
    execute format('create policy "own rows read" on public.%I for select to authenticated using (auth.uid() = user_id)', t);
    -- Penulisan hanya lewat server (service role) yang selalu memfilter user_id siswa yang login.
    execute format('revoke insert, update, delete on public.%I from anon, authenticated', t);
  end loop;
end $$;
