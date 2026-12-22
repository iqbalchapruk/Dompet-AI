# REVIEW_TAHAP1.md — Catatan Audit & Perbaikan Tahap 1

Dokumen ini mencatat seluruh kesalahan yang ditemukan pada implementasi awal Tahap 1 (commit `6f7ca14` oleh Hermes Agent) dan perbaikan yang diterapkan di branch `fix/tahap1-backend-review`, supaya agent AI berikutnya tidak mengulang pola bug yang sama pada Tahap 2+.

---

## 1. Kesalahan Kritis (Wajib Dihindari)

| No | File | Kesalahan Awal (`6f7ca14`) | Dampak | Perbaikan |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `backend/app/database.py` | `conn.commit()` dipanggil di blok `finally:` tanpa `except: conn.rollback()`. | Jika terjadi error di tengah multi-insert (sangat berisiko di Tahap 2 saat menyimpan `chat_messages` + beberapa `transactions`), data parsial ikut ter-commit. | Commit hanya saat blok `try` sukses (`if not readonly: conn.commit()`), `conn.rollback()` di blok `except Exception:`, dan `conn.close()` di `finally:`. |
| 2 | `backend/app/database.py` | URI SQLite memakai `?rw` (bukan `?mode=rwc`), dan koneksi `readonly=True` (`?mode=ro`) tetap menjalankan `PRAGMA journal_mode = WAL;` + `conn.commit()`. | Sintaks URI tidak valid & gagal untuk path berisi spasi; koneksi readonly pada file DB non-WAL crash dengan `OperationalError: attempt to write a readonly database`. | Gunakan `path.resolve().as_uri() + f"?mode={'ro' if readonly else 'rwc'}"`. Pisahkan `READ_PRAGMAS` (tanpa `journal_mode = WAL`) dan `WRITE_PRAGMAS`. |
| 3 | `backend/app/routers/transactions.py` | `PATCH /api/transactions/{id}` tidak mengecek eksistensi FK (`wallet_id`, `target_wallet_id`, `category_id`) dan tidak menangkap `sqlite3.IntegrityError`. | Mengirim `wallet_id`/`category_id` yang tidak ada menyebabkan HTTP **500** Internal Server Error. | Validasi seluruh FK sebelum `UPDATE` dan tangkap `sqlite3.IntegrityError` → HTTP **400**. |
| 4 | `backend/app/routers/transactions.py` | `PATCH` memakai `if val is not None:` bukan `payload.model_fields_set`. | Nilai eksplisit `null` diabaikan: mustahil mengubah `expense` ↔ `transfer` (`category_id: null` / `target_wallet_id: null` ditolak 400) dan mustahil mengosongkan `note`/`merchant`/`tx_time`. | Gunakan `provided = payload.model_fields_set`. Tolak `null` eksplisit hanya pada kolom non-nullable (`kind`, `amount`, `tx_date`, `needs_review`) dan izinkan `null` untuk kolom nullable. |
| 5 | `backend/app/routers/transactions.py` & `categories.py` | Tidak ada validasi kecocokan `category.kind` dengan `transaction.kind`, dan `PATCH /api/categories/{id}` mengizinkan ubah `kind` pada kategori yang sudah dipakai transaksi. | Transaksi `expense` bisa memakai kategori `income` (mis. `Gaji`), merusak konsistensi `total_expense` dan `by_category` di `GET /api/summary`. | Tambah `_validate_category_for_tx(conn, kind, category_id)` di `POST`/`PATCH` transaksi; blokir ubah `kind` kategori (`409`) bila masih dipakai transaksi aktif (`is_deleted = 0`). |
| 6 | `backend/tests/test_summary.py` | Nama file `test_summary.py` (dan tercentang selesai di `PROGRESS.md`), namun **0 test memanggil `/api/summary`** — isinya hanya test delete/restore transaksi. Saldo `v_wallet_balances` pasca transaksi & auth `APP_ACCESS_TOKEN` juga belum dites. | Bug regresi di `/api/summary`, saldo dompet, dan autentikasi tidak terdeteksi CI. | Pindahkan tes delete/restore ke `test_transactions.py`; tulis ulang `test_summary.py` khusus untuk `/api/summary`; tambah `test_database.py`, `test_auth.py`, dan uji `current_balance` lengkap di `test_wallets.py`. |

---

## 2. Bug Sedang & Keamanan

| No | File | Kesalahan Awal | Perbaikan |
| :--- | :--- | :--- | :--- |
| 7 | `routers/summary.py`, `routers/transactions.py` | `month` dipakai langsung ke `LIKE f"{month}%"` tanpa validasi. Input `month=2026-1` mencocokkan Okt–Des, dan `month=%` mengambil semua bulan. | Validasi regex `^\d{4}-(0[1-9]|1[0-2])$` (HTTP **400**) dan gunakan `f"{month}-%"`. |
| 8 | `backend/app/schemas.py` | Regex `tx_time` `\d{2}:\d{2}` meloloskan `"99:99"`; `name` dompet/kategori belum di-`.strip()` sehingga `"   "` lolos `min_length=1`. | Ganti regex ke `^(?:[01]\d|2[0-3]):[0-5]\d$`; tambahkan validator `_strip_non_empty` pada `name`. |
| 9 | `backend/app/auth.py` | Perbandingan Bearer token memakai `!=` biasa dan `APP_ACCESS_TOKEN` dibaca statis saat import. | Gunakan getter lazy `get_app_access_token()`, `secrets.compare_digest`, dan header `WWW-Authenticate: Bearer` pada `401`. |
| 10 | `backend/app/main.py` | Fallback CORS `["*"]` saat `CORS_ORIGINS` kosong dan memakai `@app.on_event("startup")` (deprecated di FastAPI ≥0.115). | Hanya pasang `CORSMiddleware` bila `CORS_ORIGINS` diisi (cocok dengan mode 1-origin Proxmox); ganti ke `lifespan`. |
| 11 | `backend/app/config.py` | Docstring menyebut dibaca secara lazy, tetapi kenyataannya env dibaca saat import. | Tambah getter lazy (`get_db_url()`, `get_app_access_token()`, `is_llm_configured()`, dll.) dan fallback `try/except ImportError` untuk `python-dotenv`. |
| 12 | `backend/app/routers/health.py` | `"configured": bool(OPENAI_API_KEY)` tetap `True` jika masih berisi placeholder `"your_api_key_here"`. | Gunakan `is_llm_configured()` yang menolak string kosong dan placeholder `"your_api_key_here"`. |

---

## 3. Perbaikan Minor & Workflow

- **`backend/app/routers/categories.py`:** Query `kind` dibatasi `CategoryKind | None = None` (`422` untuk nilai salah); pesan error `409` memakai `effective_name` & `effective_kind` (sebelumnya mencetak `'None'` bila `PATCH` hanya mengubah `kind`).
- **`backend/app/routers/transactions.py`:** Hapus dead code `_row_to_out`; filter `?wallet_id=` (bila `target_wallet_id` tidak diisi) kini mencakup transfer masuk `(wallet_id = ? OR target_wallet_id = ?)`; `ORDER BY` ditambah `COALESCE(tx_time, '00:00') DESC, id DESC` agar deterministik; `kind` dibatasi `TxKind` dan `needs_review` dibatasi `0..1`.
- **`backend/app/routers/summary.py`:** Kategori `expense` yang sudah dinonaktifkan tetapi punya transaksi pada bulan tersebut tetap tampil di `by_category` (`c.is_active = 1 OR t.id IS NOT NULL`), sementara `total_budget` tetap hanya menjumlahkan kategori aktif.
- **`backend/tests/conftest.py`:** Tambahkan `atexit` cleanup untuk file temp `.db`/`-wal`/`-shm` dan `DELETE FROM chat_messages;` pada `_reset_db()`.
- **Workflow Git (`WORKFLOW.md §1`):** Commit `6f7ca14` langsung di-push ke `feat/initial` tanpa feature branch/PR. Untuk Tahap 2+, selalu gunakan feature branch + Pull Request agar perubahan direview & CI hijau sebelum merge.
- **Catatan privasi repo:** Commit `ef1a745` menuliskan subnet LAN rumah, nama token Proxmox, dan path audit server internal di `WORKFLOW.md`/`PROGRESS.md`. Aman selama repo tetap **private**; wajib disanitasi jika repo suatu saat dibuka ke publik.

---

## 4. Checklist Pencegahan untuk Agent Selanjutnya (Tahap 2+)

- [ ] Selalu bungkus operasi multi-query (mis. simpan `chat_messages` + `transactions`) dalam satu `with get_connection() as conn:` — jangan buat koneksi terpisah di tengah transaksi.
- [ ] Gunakan `model_fields_set` pada setiap endpoint `PATCH` yang memiliki kolom nullable.
- [ ] Validasi format tanggal/waktu/bulan secara ketat di Pydantic & query param, dan gunakan `Literal` untuk enum (`kind`, `source`, `type`).
- [ ] Pastikan setiap nama file test & centang di `PROGRESS.md` benar-benar menguji endpoint/fitur yang diklaim (termasuk edge case error `400`/`401`/`409`/`422`).
- [ ] Gunakan feature branch + Pull Request sesuai `WORKFLOW.md §1`, dan tunggu CI GitHub Actions hijau sebelum merge.
