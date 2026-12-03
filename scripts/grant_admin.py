"""Beri (atau cabut) akses ekspor data admin SCARLINE untuk satu akun.

Pemakaian (di folder proyek, dengan .env berisi SUPABASE_URL & SUPABASE_SERVICE_ROLE_KEY):
    python scripts/grant_admin.py email@sekolah.id          # beri akses
    python scripts/grant_admin.py email@sekolah.id --revoke # cabut akses

Akses ekspor juga mensyaratkan email tersebut tercantum di environment variable ADMIN_EMAILS.
Penanda disimpan di app_metadata akun Supabase, yang tidak bisa diubah oleh pengguna sendiri.
"""
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
URL = os.environ["SUPABASE_URL"].rstrip("/")
for suffix in ("/rest/v1", "/auth/v1"):
    if URL.endswith(suffix):
        URL = URL[: -len(suffix)]
KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
H = {"apikey": KEY, "Authorization": f"Bearer {KEY}"}


def find_user(email: str):
    page = 1
    while True:
        r = requests.get(f"{URL}/auth/v1/admin/users", headers=H, params={"page": page, "per_page": 200}, timeout=30)
        r.raise_for_status()
        users = r.json().get("users", [])
        for u in users:
            if (u.get("email") or "").lower() == email:
                return u
        if len(users) < 200:
            return None
        page += 1


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    email = sys.argv[1].strip().lower()
    grant = "--revoke" not in sys.argv
    user = find_user(email)
    if not user:
        print(f"Akun dengan email {email} tidak ditemukan. Daftarkan akunnya di SCARLINE terlebih dahulu.")
        sys.exit(2)
    meta = dict(user.get("app_metadata") or {})
    meta["scarline_admin"] = grant
    r = requests.put(f"{URL}/auth/v1/admin/users/{user['id']}", headers=H, json={"app_metadata": meta}, timeout=30)
    r.raise_for_status()
    print(("Akses admin DIBERIKAN untuk " if grant else "Akses admin DICABUT untuk ") + email)


if __name__ == "__main__":
    main()
