# Code ↔ Docs mismatch — sổ tập trung

***Danh sách các chỗ tài liệu cũ mô tả sai code thực tế, phát hiện khi viết tài liệu mới mà không được (hoặc chưa) sửa tài liệu gốc — một nơi duy nhất để chủ repo xử lý.***

**Last updated:** 2026-12-31 · verified against [`ac880ab`](https://github.com/tansautn/tele-leech-bot/commit/ac880abbed34e9efb852a2c8eb42ed4ac33a9e8b)

> [!NOTE]
> **Code là nguồn sự thật.** Mỗi dòng dưới đây là một mô tả lỗi thời trong tài liệu, kèm điều code thực sự làm.
> Sửa tài liệu gốc xong → đổi Trạng thái sang `ĐÃ SỬA` kèm commit, KHÔNG xoá dòng.

## Mục lục

- [1. Cách ghi](#1-cách-ghi)
- [2. Root](#2-root)

## 1. Cách ghi

- **Một dòng = một mô tả sai.** Ghi đúng mục (§) của tài liệu gốc để người sửa tìm nhanh.
- **Trạng thái:** `MỞ` (chưa sửa) → `ĐÃ SỬA` + link commit. Không xoá dòng.
- **Phát hiện ở:** tài liệu nào đã đối chiếu và ghi nhận điểm lệch.
- Tài liệu mới chỉ trỏ về file này, không lặp lại bảng.

## 2. Root

- **Phát hiện ở:** [@01-architecture.md](../01-architecture.md), [@README.md](../../README.md) (2026-12-27).
- `CLAUDE.md` là file canonical cho agent — không sửa trực tiếp khi viết docs, để chủ repo duyệt.
- R6–R11: `config.py` thành file default values, `.env` / env var đè lên, `.env.example` viết lại — xem [@01-architecture.md §4](../01-architecture.md#4-nạp-cấu-hình).

| # | Tài liệu (§) | Tài liệu nói | Code thực tế | Trạng thái |
|---|---|---|---|---|
| R1 | [@CLAUDE.md](../../CLAUDE.md) §Download Engines | JDownloader status: `status_utils/jd_status.py` | `status_utils/jdownloader_status.py` | MỞ |
| R2 | [@CLAUDE.md](../../CLAUDE.md) §Download Engines | SABnzbd downloader: `download_utils/nzb_download.py` | `download_utils/nzb_downloader.py` | MỞ |
| R3 | [@CLAUDE.md](../../CLAUDE.md) §Download Engines | Direct/HTTP downloader: `download_utils/direct_listener.py` | `download_utils/direct_downloader.py` (listener nằm ở `listeners/direct_listener.py`) | MỞ |
| R4 | [@CLAUDE.md](../../CLAUDE.md) §Download Engines | yt-dlp status: `status_utils/ytdlp_status.py` | `status_utils/yt_dlp_status.py` | MỞ |
| R5 | [@CLAUDE.md](../../CLAUDE.md) mở đầu, [@.env.example](../../.env.example) | `UPSTREAM_BRANCH=deploy2025` | Remote không có branch `deploy2025` — chỉ có `master`, `deploy_2026_zk.pro` (`git ls-remote --heads`, 2026-12-27) | ĐÃ SỬA — branch `fix/security-hardening` bỏ `UPSTREAM_*` và tự update |
| R6 | [@CLAUDE.md](../../CLAUDE.md) §Key Patterns — Config loading | "loads from ONE source (not merged): `config.py` module if importable, else env vars" | Từ branch `fix/config-defaults-and-eval`: nạp theo lớp `config.py` (default) → `.env` → env var → MongoDB — [@01-architecture.md §4](../01-architecture.md#4-nạp-cấu-hình) | ĐÃ SỬA — branch `fix/config-defaults-and-eval` |
| R7 | [@.env.example](../../.env.example) | Liệt kê ~50 key tuỳ chọn như thể `.env` đọc được | Chỉ `BOT_TOKEN`, `OWNER_ID`, `TELEGRAM_API`, `TELEGRAM_HASH` có tác dụng (cùng nguyên nhân R6) | ĐÃ SỬA — branch `fix/config-defaults-and-eval` |
| R8 | [@.env.example](../../.env.example) | `DOWNLOAD_DIR = "/usr/local/share/tele-leech-bot/downloads/"` | Không phải key của `Config`. `DOWNLOAD_DIR` cố định `<cwd>/downloads/` trong `bot/__init__.py` | ĐÃ SỬA — branch `fix/config-defaults-and-eval` |
| R9 | [@.env.example](../../.env.example) | `QUEUE_ALL` khai báo hai lần (`"6"` rồi `""`) | python-dotenv lấy giá trị sau cùng → rỗng | ĐÃ SỬA — branch `fix/config-defaults-and-eval` |
| R10 | [@.env.example](../../.env.example) | Comment `AUTHORIZED_CHATS=[ -1001234567890, 123456789 ]` | `update_variables()` tách bằng dấu cách, mỗi phần `chat_id` hoặc `chat_id\|thread_id` — dạng list Python không parse được | ĐÃ SỬA — branch `fix/config-defaults-and-eval` |
| R11 | [@.env.example](../../.env.example) | Không có `ENABLED_MODULES` | Key quyết định engine nào chạy, nhưng chỉ đọc từ env var thật — [@README.md §4.3](../../README.md#43-bật--tắt-engine--enabled_modules) | ĐÃ SỬA — branch `fix/config-defaults-and-eval` |
