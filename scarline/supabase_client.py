"""Klien Supabase ringan (Auth/GoTrue + PostgREST) berbasis ``requests``.

- Operasi baca halaman memakai access token siswa, sehingga Row Level Security
  (RLS) di PostgreSQL tetap berlaku.
- Operasi tulis skor/XP memakai service role key di server, karena tabel
  hasil belajar tidak boleh ditulis langsung dari browser (anti manipulasi skor).
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, Iterable, List, Optional, Union

import requests

FilterValue = Union[str, int, float, bool, None, tuple]
log = logging.getLogger("scarline.supabase")
DNS_HINTS = ("nameresolution", "name or service not known", "getaddrinfo", "nodename nor servname", "no address associated")

ERROR_TRANSLATIONS = {
    "invalid login credentials": "Email atau password salah. Coba periksa lagi, ya!",
    "email not confirmed": "Email kamu belum dikonfirmasi. Buka kotak masuk email dan klik tautan konfirmasi dari SCARLINE.",
    "user already registered": "Email ini sudah terdaftar. Silakan masuk atau gunakan email lain.",
    "email_exists": "Email ini sudah terdaftar. Silakan masuk atau gunakan email lain.",
    "already been registered": "Email ini sudah terdaftar. Silakan masuk atau gunakan email lain.",
    "password should be at least": "Password terlalu pendek. Gunakan minimal 8 karakter.",
    "email rate limit exceeded": "Batas pengiriman email Supabase tercapai. Tunggu beberapa saat lalu coba lagi.",
    "rate limit": "Terlalu banyak percobaan. Tunggu beberapa menit lalu coba lagi.",
    "database error saving new user": "Akun gagal dibuat. Username mungkin sudah dipakai, coba username lain.",
    "unable to validate email address": "Format email tidak valid.",
    "new password should be different": "Password baru harus berbeda dari password lama.",
    "token has expired": "Tautan sudah kedaluwarsa. Minta tautan reset password yang baru.",
    "invalid jwt": "Sesi tidak valid atau sudah berakhir. Silakan masuk kembali.",
    "jwt expired": "Sesi sudah berakhir. Silakan masuk kembali.",
    "service_role_key belum diatur": "Server belum dikonfigurasi lengkap: SUPABASE_SERVICE_ROLE_KEY belum diatur (lihat README).",
}


class SupabaseError(Exception):
    def __init__(self, message: str, status: int = 0, raw: Any = None):
        super().__init__(message)
        self.status = status
        self.raw = raw

    @property
    def friendly(self) -> str:
        text = str(self).lower()
        for key, msg in ERROR_TRANSLATIONS.items():
            if key in text:
                return msg
        if self.status == 0:
            if any(h in text for h in DNS_HINTS):
                # alamat server database tidak ditemukan: biasanya proyek Supabase sedang dijeda (paused)
                return ("Server database SCARLINE sedang tidak aktif, jadi kamu belum bisa masuk atau mendaftar. "
                        "Coba lagi beberapa menit lagi; jika masih gagal, beri tahu guru/admin SCARLINE.")
            return "Tidak dapat terhubung ke server database SCARLINE. Periksa koneksi internetmu, lalu coba lagi."
        if self.status >= 500:
            return "Server sedang bermasalah. Coba lagi sebentar lagi."
        return "Terjadi kesalahan. Coba lagi, ya."


class SupabaseClient:
    def __init__(self, url: str, anon_key: str, service_key: str = "", timeout: float = 12.0):
        self.url = self.normalize_url(url)
        self.anon_key = anon_key or ""
        self.service_key = service_key or ""
        self.timeout = timeout
        self._http = requests.Session()

    # ------------------------------------------------------------------ util
    @staticmethod
    def normalize_url(url: Optional[str]) -> str:
        """Terima juga URL yang tersalin dengan akhiran /rest/v1 atau /auth/v1."""
        url = (url or "").strip().rstrip("/")
        for suffix in ("/rest/v1", "/auth/v1"):
            if url.lower().endswith(suffix):
                url = url[: -len(suffix)].rstrip("/")
        return url

    @property
    def configured(self) -> bool:
        return bool(self.url and self.anon_key)

    def probe(self) -> dict:
        return probe(self.url, self.anon_key)

    @property
    def can_write(self) -> bool:
        return bool(self.configured and self.service_key)

    def _headers(self, token: Optional[str] = None, *, service: bool = False, extra: Optional[dict] = None) -> dict:
        if service:
            if not self.service_key:
                raise SupabaseError("SUPABASE_SERVICE_ROLE_KEY belum diatur di server.", 500)
            key, bearer = self.service_key, self.service_key
        else:
            key, bearer = self.anon_key, token or self.anon_key
        headers = {"apikey": key, "Authorization": f"Bearer {bearer}", "Content-Type": "application/json"}
        if extra:
            headers.update(extra)
        return headers

    def _request(self, method: str, path: str, *, headers: dict, params=None, payload=None) -> Any:
        if not self.configured:
            raise SupabaseError("Supabase belum dikonfigurasi.", 503)
        try:
            resp = self._http.request(
                method,
                f"{self.url}{path}",
                headers=headers,
                params=params,
                data=json.dumps(payload) if payload is not None else None,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:  # jaringan putus, DNS, dll.
            # catat penyebab teknis untuk admin (tanpa kunci/token); siswa melihat pesan ramah
            log.warning("Supabase tidak terjangkau (%s %s): %s", method, path.split("?")[0], type(exc).__name__)
            raise SupabaseError(f"Network error: {exc}", 0) from exc
        if resp.status_code >= 400:
            try:
                body = resp.json()
            except ValueError:
                body = {"message": resp.text}
            msg = (
                body.get("error_description")
                or body.get("msg")
                or body.get("message")
                or body.get("error")
                or resp.text
            ) if isinstance(body, dict) else resp.text
            raise SupabaseError(str(msg), resp.status_code, body)
        if resp.status_code == 204 or not resp.content:
            return None
        try:
            return resp.json()
        except ValueError:
            return None

    # ------------------------------------------------------------------ auth
    def sign_up(self, email: str, password: str, metadata: dict, redirect_to: str = "") -> dict:
        params = {"redirect_to": redirect_to} if redirect_to else None
        return self._request(
            "POST", "/auth/v1/signup", headers=self._headers(), params=params,
            payload={"email": email, "password": password, "data": metadata},
        ) or {}

    def admin_create_user(self, email: str, password: str, metadata: dict) -> dict:
        """Buat akun yang langsung terkonfirmasi (khusus server, memakai service role key)."""
        return self._request(
            "POST", "/auth/v1/admin/users", headers=self._headers(service=True),
            payload={"email": email, "password": password, "email_confirm": True, "user_metadata": metadata},
        ) or {}

    def sign_in(self, email: str, password: str) -> dict:
        return self._request(
            "POST", "/auth/v1/token", headers=self._headers(), params={"grant_type": "password"},
            payload={"email": email, "password": password},
        )

    def refresh(self, refresh_token: str) -> dict:
        return self._request(
            "POST", "/auth/v1/token", headers=self._headers(), params={"grant_type": "refresh_token"},
            payload={"refresh_token": refresh_token},
        )

    def get_user(self, access_token: str) -> dict:
        return self._request("GET", "/auth/v1/user", headers=self._headers(access_token))

    def sign_out(self, access_token: str) -> None:
        try:
            self._request("POST", "/auth/v1/logout", headers=self._headers(access_token))
        except SupabaseError:
            pass  # token sudah kedaluwarsa: sesi lokal tetap dihapus.

    def recover(self, email: str, redirect_to: str) -> None:
        self._request(
            "POST", "/auth/v1/recover", headers=self._headers(), params={"redirect_to": redirect_to},
            payload={"email": email},
        )

    def update_password(self, access_token: str, password: str) -> dict:
        return self._request(
            "PUT", "/auth/v1/user", headers=self._headers(access_token), payload={"password": password}
        )

    # ------------------------------------------------------------------ data
    @staticmethod
    def _filters(filters: Optional[Dict[str, FilterValue]]) -> dict:
        params = {}
        for col, value in (filters or {}).items():
            if isinstance(value, tuple):
                op, val = value
                if op == "in":
                    val = "(" + ",".join(str(v) for v in val) + ")"
                params[col] = f"{op}.{val}"
            elif value is None:
                params[col] = "is.null"
            elif isinstance(value, bool):
                params[col] = f"eq.{str(value).lower()}"
            else:
                params[col] = f"eq.{value}"
        return params

    def select(
        self,
        table: str,
        *,
        token: Optional[str] = None,
        filters: Optional[Dict[str, FilterValue]] = None,
        columns: str = "*",
        order: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[dict]:
        params = {"select": columns, **self._filters(filters)}
        if order:
            params["order"] = order
        if limit:
            params["limit"] = str(limit)
        if offset:
            params["offset"] = str(offset)
        service = token is None
        return self._request("GET", f"/rest/v1/{table}", headers=self._headers(token, service=service), params=params) or []

    def insert(self, table: str, rows: Union[dict, Iterable[dict]]) -> List[dict]:
        payload = rows if isinstance(rows, list) else [rows] if isinstance(rows, dict) else list(rows)
        return self._request(
            "POST", f"/rest/v1/{table}",
            headers=self._headers(service=True, extra={"Prefer": "return=representation"}),
            payload=payload,
        ) or []

    def upsert(self, table: str, rows: Union[dict, List[dict]], on_conflict: str, ignore_duplicates: bool = False) -> List[dict]:
        payload = rows if isinstance(rows, list) else [rows]
        resolution = "ignore-duplicates" if ignore_duplicates else "merge-duplicates"
        return self._request(
            "POST", f"/rest/v1/{table}",
            headers=self._headers(service=True, extra={"Prefer": f"return=representation,resolution={resolution}"}),
            params={"on_conflict": on_conflict},
            payload=payload,
        ) or []

    def update(self, table: str, filters: Dict[str, FilterValue], values: dict, *, token: Optional[str] = None) -> List[dict]:
        if not filters:
            raise SupabaseError("Update tanpa filter ditolak demi keamanan.", 400)
        service = token is None
        return self._request(
            "PATCH", f"/rest/v1/{table}",
            headers=self._headers(token, service=service, extra={"Prefer": "return=representation"}),
            params=self._filters(filters),
            payload=values,
        ) or []

    def delete(self, table: str, filters: Dict[str, FilterValue]) -> List[dict]:
        if not filters:
            raise SupabaseError("Hapus tanpa filter ditolak demi keamanan.", 400)
        return self._request(
            "DELETE", f"/rest/v1/{table}",
            headers=self._headers(service=True, extra={"Prefer": "return=representation"}),
            params=self._filters(filters),
        ) or []


def probe(url: str, anon_key: str, timeout: float = 6.0) -> dict:
    """Cek ringan apakah Supabase bisa dihubungi (Auth + database). Tidak membaca data siswa:
    kueri memakai anon key sehingga RLS hanya mengembalikan daftar kosong."""
    base = SupabaseClient.normalize_url(url)
    out = {"auth": False, "database": False, "reason": ""}
    if not (base and anon_key):
        out["reason"] = "belum dikonfigurasi"
        return out
    headers = {"apikey": anon_key, "Authorization": f"Bearer {anon_key}"}
    try:
        out["auth"] = requests.get(f"{base}/auth/v1/health", headers=headers, timeout=timeout).ok
        out["database"] = requests.get(f"{base}/rest/v1/profiles", headers=headers, params={"select": "id", "limit": 1}, timeout=timeout).ok
    except requests.RequestException as exc:
        text = str(exc).lower()
        out["reason"] = "alamat server tidak ditemukan (proyek kemungkinan dijeda)" if any(h in text for h in DNS_HINTS) else type(exc).__name__
    return out


def _jwt_ref(key: str) -> str:
    """Ambil 'ref' proyek dari JWT kunci Supabase (bagian payload tidak rahasia). Kosong jika bukan JWT."""
    import base64

    parts = (key or "").split(".")
    if len(parts) != 3:
        return ""
    try:
        pad = parts[1] + "=" * (-len(parts[1]) % 4)
        return str(json.loads(base64.urlsafe_b64decode(pad)).get("ref") or "")
    except (ValueError, TypeError):
        return ""


def describe_config(raw_url: str, anon_key: str, service_key: str) -> dict:
    """Diagnosis format konfigurasi Supabase TANPA menampilkan nilainya: hanya ya/tidak dan sidik jari pendek."""
    import hashlib
    from urllib.parse import urlparse

    raw = raw_url or ""
    url = SupabaseClient.normalize_url(raw)
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    ref = host[: -len(".supabase.co")] if host.endswith(".supabase.co") else ""
    out = {
        "url_https": parsed.scheme == "https",
        "url_host_is_supabase_co": host.endswith(".supabase.co"),
        "url_is_dashboard_link": "supabase.com" in host,
        "url_has_spaces_or_quotes": any(ch in raw for ch in (" ", "\t", "\n", '"', "'")),
        "url_extra_path": parsed.path not in ("", "/"),
        "project_ref_length": len(ref),
        "url_fingerprint": hashlib.sha256(host.encode()).hexdigest()[:8] if host else "",
    }
    for name, key in (("anon_key", anon_key), ("service_key", service_key)):
        kref = _jwt_ref(key)
        out[f"{name}_format"] = "jwt" if kref else ("sb_key" if (key or "").startswith("sb_") else ("kosong" if not key else "tidak dikenal"))
        if kref:
            out[f"{name}_matches_url"] = bool(ref) and kref == ref
    return out
