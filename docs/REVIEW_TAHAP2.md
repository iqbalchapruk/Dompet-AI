# REVIEW_TAHAP2.md — Catatan Audit & Perbaikan Tahap 2

Dokumen ini mencatat seluruh kesalahan yang ditemukan pada implementasi awal Tahap 2 (commit `16b9043`, PR #2 oleh Hermes Agent) dan perbaikan yang diterapkan di branch `feat/tahap2-ai-parsing-ocr`, supaya agent AI berikutnya tidak mengulang pola bug yang sama pada Tahap 3+.

---

## 1. Kesalahan Kritis (Wajib Dihindari)

| No | File | Kesalahan Awal (`16b9043`) | Dampak | Perbaikan |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `services/llm_parser.py` | Transaksi `transfer` dengan `wallet_id=None`, `target_wallet_id=None`, atau `wallet_id == target_wallet_id` tetap di-return dengan `needs_review=1` lalu langsung di-insert ke DB. | Crash HTTP **500** (`IntegrityError: CHECK constraint failed`) karena melanggar `schema.sql` dan `SPEC.md §5`. Lolos CI karena unit test hanya memanggil `_normalize_one()` tanpa insert DB. | Tolak item `transfer` tidak valid (tidak di-return/insert) dan kembalikan pesan klarifikasi ramah di `reply`. Ditambah HTTP integration test di `test_chat.py`. |
| 2 | `services/llm_parser.py` | Default `reply` adalah `"Baik, sudah saya simpan."` ketika LLM mengembalikan JSON rusak atau kosong. | Menyesatkan user (mengira transaksi tercatat padahal 0 transaksi disimpan). | Jika parse gagal → `"Maaf, pesan belum bisa saya pahami. ..."`; jika tidak ada transaksi valid → pesan alasan / `"Tidak ada transaksi valid yang disimpan."`. |
| 3 | `services/llm_parser.py` & `routers/receipt.py` | Data URL gambar Vision LLM di-hardcode `data:image/png;base64,...` tanpa meneruskan `content_type` asli (`image/jpeg`, `image/png`, `image/webp`). | Sebagian provider Vision (termasuk gateway OpenAI-compatible seperti `generativelanguage.googleapis.com`) dapat menolak atau menurunkan akurasi OCR JPEG/WebP. | Teruskan `content_type` dari `receipt.py` ke `call_llm(..., mime_type=content_type)` dengan whitelist MIME aman. |
| 4 | `services/llm_parser.py` | `_coerce_amount()` menghapus semua karakter non-digit (`re.sub(r"[^\d]", "", value)`). | `"50000.00"` berubah menjadi **`5000000`** (100× lipat!), `"-50000"` berubah menjadi positif `50000`, dan float tidak menolak `NaN`/`inf`. | Tangani pemisah ribuan/desimal Indonesia (`50.000,00`) & internasional (`50,000.00`, `50000.00`), tolak tanda minus eksplisit, cek `math.isfinite`, dan gunakan `round()`. |
| 5 | `routers/chat.py`, `routers/receipt.py`, `services/llm_parser.py` | `call_llm()` dijalankan **di dalam** `with get_connection() as conn:` tanpa `timeout` dan tanpa error handling (`502`/`503`). | Koneksi SQLite WAL tertahan selama request HTTP LLM (3–30 detik), berisiko lock; API key kosong/timeout/429/5xx menghasilkan raw HTTP **500**. | Baca referensi & susun prompt dalam koneksi `readonly=True` singkat → panggil LLM **di luar** transaksi DB dengan `LLM_TIMEOUT_SECONDS` (default 30s) → buka 1 transaksi tulis untuk simpan. Lempar `LLMNotConfiguredError` (`503`) dan `LLMProviderError` (`502`). |

---

## 2. Bug Sedang & Celah Kontrak API

- **`_extract_json_object()`:** Regex `_FENCE_RE` memakai `^...$` (gagal bila ada prosa di sekitar code block), dan JSON non-dict (`[1, 2, 3]`) menyebabkan `AttributeError` saat memanggil `data.get(...)`. Diperbaiki: `finditer` tanpa anchor + wajib `isinstance(parsed, dict)`.
- **Validasi kalender `tx_date`:** Regex `^\d{4}-\d{2}-\d{2}$` meloloskan `"2026-02-31"`. Diperbaiki dengan `datetime.strptime("%Y-%m-%d")` (fallback `now_date`).
- **`GET /api/chat/messages` (`SPEC.md §4`):** Ditambahkan cursor `before_id`, tautan `transactions` terkait per pesan assistant, validasi `source: Literal["chat", "voice", "receipt"]`, dan `limit` via `Query(ge=1, le=100)`.
- **Upload struk (`receipt.py`):** Pembacaan file kini dibatasi `file.read(max_bytes + 1)`, menolak file kosong (`400`), dan menyimpan kolom `chat_messages.attachment_name`.
- **Input chat spasi saja (`schemas.py`):** `ChatParseRequest.message` kini di-`.strip()` dan ditolak (`422`) bila kosong.
- **Prompt LLM (`llm_parser.py`):** Menghilangkan query ganda `reference_data(conn)` dan mengirim nama display asli (`QRIS`, `Mandiri`, `BRImo`) alih-alih lowercase.
- **Eliminasi duplikasi:** `_now_parts` dan logic simpan `chat_messages` + `transactions` disatukan ke helper `now_parts()` dan `save_parsed_exchange()` di `services/llm_parser.py`.
- **Konfigurasi LLM (`backend/.env.example` & `backend/app/config.py`):** Default `OPENAI_BASE_URL` ditetapkan ke gateway OpenAI-compatible pribadi **`https://generativelanguage.googleapis.com/v1beta/openai/`** (dengan `LLM_TIMEOUT_SECONDS=30`).

---

## 3. Checklist Pencegahan untuk Tahap 3+

- [ ] Jangan pernah menahan koneksi/transaksi DB saat menunggu request HTTP eksternal.
- [ ] Setiap perubahan logika normalisasi data (LLM parser) wajib diuji lewat **HTTP integration test** sampai ke DB SQLite (bukan hanya unit test terisolasi).
- [ ] Selalu tangani error provider eksternal dengan HTTP status eksplisit (`502`/`503`) tanpa membocorkan API key.
- [ ] Pastikan `OPENAI_BASE_URL` dan `OPENAI_API_KEY` (`generativelanguage.googleapis.com`) hanya disimpan di `backend/.env` server LXC (izin `600`), tidak pernah di-commit ke repo.
