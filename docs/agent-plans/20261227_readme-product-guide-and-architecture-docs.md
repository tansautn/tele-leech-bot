# Plan — README (product guide) + Architecture (diagrams focused)

***Kế hoạch viết `README.md` cho người dùng/vận hành bot và `docs/01-architecture.md` cho người đọc code, cả hai đối chiếu với code tại `b1cd159`.***

## 1. Mục tiêu (why)

- **Repo chưa có `README.md`.** Người mới clone không biết bot làm gì, cần cài gì ngoài Pixi, cấu hình ở đâu.
- **Kiến trúc chỉ có dạng cây thư mục trong `CLAUDE.md`.** Không có sơ đồ cho startup, vòng đời task, queue, config loading.
- Khi đọc code phát hiện tài liệu cũ lệch code → ghi vào sổ `docs/need-reviews/code-doc-missmatch.md`.

## 2. Phạm vi

| File | Loại (skill write-technical-docs) | Trả lời câu hỏi |
|---|---|---|
| `README.md` | Guide (product guide) | Bot làm gì, cài + cấu hình + chạy + dùng thế nào? |
| `docs/01-architecture.md` | Architecture overview | Gồm những gì, nối nhau thế nào, task đi qua những trạng thái nào? |
| `docs/need-reviews/code-doc-missmatch.md` | Sổ lệch | `CLAUDE.md` / `.env.example` nói gì sai so với code? |

- KHÔNG sửa code. KHÔNG sửa `CLAUDE.md` (file canonical — để Zuko duyệt qua sổ lệch).
- Đánh số `01-` để nối tiếp `02-pixi-guide.md`, `03-testing-guide.md` đã có.

## 3. Các bước

1. Đọc code: `bot/__init__.py`, `bot/__main__.py`, `bot/core/*`, `bot/modules/mirror_leech.py`, `bot/helper/common.py`,
   `listeners/task_listener.py`, `ext_utils/task_manager.py`, `telegram_helper/filters.py`, `web/wserver.py`, scripts deploy.
2. Xác minh hành vi config bằng chạy thử `Config.load()` (stub `bot` module, không cần dependency).
3. Viết `README.md` theo template guide, link sang docs con, không sơ đồ.
4. Viết `docs/01-architecture.md` với các sơ đồ:

```mermaid
graph LR
    A["Components graph"] --> B["Startup sequence"]
    B --> C["Config loading flow"]
    C --> D["Task pipeline sequence"]
    D --> E["Queue state diagram"]
    E --> F["Permission flow"]
```

5. Stamp `doc_stamp.py`, kiểm `check_links.py`, render `validate_mermaid.py` trên Mermaid 10.9.1 + 11.4.2.

## 4. Phát hiện khi đọc code (đưa vào tài liệu dưới dạng marker)

| Marker | Vấn đề |
|---|---|
| **CẦN FIX** | `config.py` được track và chỉ khai báo 4 key bắt buộc → `Config._load_from_module()` thắng, mọi key tuỳ chọn trong `.env` (kể cả `DATABASE_URL`) bị bỏ qua. |
| **CẦN FIX** | `/restart` chạy `python3 update.py` ở repo root, file thật ở `scripts/update.py`. |
| **CẦN REVIEW** | `ENABLED_MODULES` đọc trong `bot/__init__.py` trước khi `config.py` gọi `load_dotenv` → chỉ nhận env var thật. |
| **CẦN REVIEW** | Command qBit/JD/NZB luôn được đăng ký dù module tắt. `aria-nox-nzb.sh` luôn khởi động cả 3 daemon. |
