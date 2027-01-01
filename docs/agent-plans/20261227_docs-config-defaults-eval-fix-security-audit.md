# Plan — Docs, config defaults, eval fix, security audit, hardening

***Một plan cho cả chuỗi việc từ 2026-12-27: (A) viết `README.md` + `docs/01-architecture.md`, (B) sửa lỗi nạp config, (C) bỏ `eval()` trên input không tin cậy, (D) security audit, (E) hardening theo quyết định của Zuko (2026-12-31).***

> [!NOTE]
> Phần A đã merge vào `master` (PR #1). Phần B–D ở branch `fix/config-defaults-and-eval`. Phần E ở branch `fix/security-hardening` (tách từ B–D).

## A. Docs

### A.1. Mục tiêu (why)

- **Repo chưa có `README.md`.** Người mới clone không biết bot làm gì, cần cài gì ngoài Pixi, cấu hình ở đâu.
- **Kiến trúc chỉ có dạng cây thư mục trong `CLAUDE.md`.** Không có sơ đồ cho startup, vòng đời task, queue, config loading.
- Khi đọc code phát hiện tài liệu cũ lệch code → ghi vào sổ `docs/need-reviews/code-doc-missmatch.md`.

### A.2. Phạm vi

| File | Loại (skill write-technical-docs) | Trả lời câu hỏi |
|---|---|---|
| `README.md` | Guide (product guide) | Bot làm gì, cài + cấu hình + chạy + dùng thế nào? |
| `docs/01-architecture.md` | Architecture overview | Gồm những gì, nối nhau thế nào, task đi qua những trạng thái nào? |
| `docs/need-reviews/code-doc-missmatch.md` | Sổ lệch | `CLAUDE.md` / `.env.example` nói gì sai so với code? |

- KHÔNG sửa code. KHÔNG sửa `CLAUDE.md` (file canonical — để Zuko duyệt qua sổ lệch).
- Đánh số `01-` để nối tiếp `02-pixi-guide.md`, `03-testing-guide.md` đã có.

### A.3. Các bước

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

### A.4. Phát hiện khi đọc code

| Marker | Vấn đề |
|---|---|
| **CẦN FIX** | `config.py` được track và chỉ khai báo 4 key bắt buộc → `Config._load_from_module()` thắng, mọi key tuỳ chọn trong `.env` (kể cả `DATABASE_URL`) bị bỏ qua. |
| **CẦN FIX** | `/restart` chạy `python3 update.py` ở repo root, file thật ở `scripts/update.py`. |
| **CẦN REVIEW** | `ENABLED_MODULES` đọc trong `bot/__init__.py` trước khi `config.py` gọi `load_dotenv` → chỉ nhận env var thật. |
| **CẦN REVIEW** | Command qBit/JD/NZB luôn được đăng ký dù module tắt. `aria-nox-nzb.sh` luôn khởi động cả 3 daemon. |

## B. Fix 1 — một nơi lưu default values, `.env` đè lên

### B.1. Requirement

- Zuko: _"cung cấp 1 nơi lưu default values (thứ trước khi load .env vals đè lên)"_.
- Hiện tại `config.py` (tracked) chỉ có 4 key và gọi `load_dotenv`. Vì `config.py` import được, `Config.load()` bỏ qua env var → mọi key tuỳ chọn trong `.env` mất.
- `ENABLED_MODULES` đọc trong `bot/__init__.py` trước khi `.env` được nạp → chỉ nhận env var thật.

### B.2. Thiết kế — thứ tự ưu tiên (thấp → cao)

```mermaid
graph LR
    A["Config class<br/>schema + fallback"] --> B["config.py<br/>default values (tracked)"]
    B --> C[".env<br/>secret + giá trị deploy"]
    C --> D["env var của process"]
    D --> E["MongoDB settings.config<br/>(/bsetting, khi deploy config không đổi)"]
```

- **`config.py` = nơi lưu default values.** Chỉ phép gán literal, KHÔNG import, KHÔNG secret, KHÔNG `getenv`. Liệt kê mọi key của `Config` theo nhóm.
- **`Config.load()`** chạy tuần tự, KHÔNG còn "một nguồn": `config.py` → `load_dotenv(<repo>/.env, override=False)` → env var.
  - `override=False`: env var thật (systemd/supervisor) thắng `.env`.
  - Mỗi key nạp từ `config.py` hoặc env được ghi vào snapshot `get_deploy_config()`.
- **`load_settings()`** so sánh `deployConfig` trong MongoDB với `Config.get_deploy_config()` (giá trị đã merge) thay vì `vars(config)`.
  - Đổi `.env` → deploy config đổi → không áp override cũ từ DB (đúng ý "file thắng khi file đổi").
  - Hết lỗi ghi function/module của `config.py` vào MongoDB.
- **`_process_config_value()`** chỉ bỏ qua `None` và chuỗi rỗng; `False` / `0` từ `config.py` hoặc DB giờ được áp.
- **`bot/__init__.py`** gọi `load_dotenv` trước khi đọc `ENABLED_MODULES`.
- **`scripts/update.py`** dùng cùng thứ tự `config.py` → `.env` → env.

### B.3. Bước

1. `bot/core/config_manager.py`: `load()`, `_load_from_module()`, `_load_from_env()`, `_load_dotenv()`, `get_deploy_config()`, `_process_config_value()`.
2. `config.py`: viết lại thành file default values.
3. `bot/__init__.py`: `load_dotenv` sớm.
4. `bot/core/startup.py` `load_settings()`: dùng `Config.get_deploy_config()`.
5. `scripts/update.py` `load_config()`.
6. `.env.example`: bỏ key không tồn tại (`DOWNLOAD_DIR`), bỏ `QUEUE_ALL` trùng, sửa comment `AUTHORIZED_CHATS`, thêm `ENABLED_MODULES`, `PROXY_URL`.
7. Test: `tests/test_config_loading.py` (precedence, snapshot, `config.py` hợp lệ).
8. Docs: cập nhật README §4, architecture §4, sổ lệch R6–R11.

### B.4. Rủi ro deploy

- **Server đang chạy sẽ bắt đầu nhận mọi key trong `.env`** (trước đây bị bỏ qua). PHẢI soát `.env` trên server trước khi deploy.
- Lần khởi động đầu: `deployConfig` cũ khác snapshot mới → ghi lại, override `/bsetting` cũ không được áp một lần.

## C. Fix 3 — bỏ `eval()` trên input không tin cậy

| File | Input | Ai gửi được | Thay bằng |
|---|---|---|---|
| `bot/modules/ytdlp.py` `-opt` | Text lệnh | Authorized | `ast.literal_eval`, bắt buộc `dict` |
| `bot/helper/ext_utils/bot_utils.py` `-ff [...]` | Text lệnh | Authorized | `ast.literal_eval`, bắt buộc `list`/`tuple` of `str` |
| `bot/modules/users_settings.py` (2 chỗ) | `/usetting` | Authorized | `ast.literal_eval`, bắt buộc `dict` |
| `bot/modules/gd_search.py` | Callback data | **Bất kỳ ai thấy message** (callback không filter, data giả được) | So sánh chuỗi `"True"` |
| `bot/modules/bot_settings.py` (4 chỗ) | `/bsetting` | Sudo | `ast.literal_eval` |
| `bot/helper/common.py` `CLONE_DUMP_CHATS` | Config | Sudo / file | `ast.literal_eval` |
| `bot/helper/ext_utils/media_utils.py` (2 chỗ) | Output `ffprobe` (metadata file tải về) | Nội dung file | `json.loads` |
| `gdrive_utils/{download,upload,clone}.py` | Body lỗi HTTP Google | Mạng | `json.loads` |

- Giữ nguyên `bot/modules/exec.py` (`/exec`, `/aexec` — owner-only, đúng mục đích).
- Helper dùng chung `safe_literal(value, expected_types)` trong `bot_utils.py` — một chỗ kiểm tra kiểu, tránh lặp.
- Test: `tests/test_safe_literal.py` + test `arg_parser` cho `-ff`.

## D. Security audit

- Phạm vi: code trong repo tại HEAD `fix/config-defaults-and-eval`. KHÔNG có quyền truy cập server zuko.pro → không audit cấu hình server thật.
- Hạng mục: thực thi code (eval/exec/shell), command injection qua subprocess, phân quyền handler/callback, web selector, secrets/log, deploy scripts, dependency.
- **Report KHÔNG commit vào repo** (repo public, bot đang chạy) — giao riêng cho Zuko.

## E. Hardening theo quyết định của Zuko (2026-12-31)

### E.1. Quyết định (đối chiếu report `security-audit-20261227.md`, giữ riêng ngoài repo)

| Mục | Zuko quyết | Cách làm |
|---|---|---|
| S1 `userset tog` | Whitelist; key đặc biệt chỉ super user | `USER_TOGGLE_KEYS` cho mọi user, `AUTH`/`SUDO` chỉ khi `CustomFilters.sudo`; thêm filter `authorized` cho `^userset` |
| S2 + S9 mật khẩu hardcode, pin web | Sinh lần đầu bot start, lưu file trong working directory, đọc lại lần sau; pin gộp chung | `runtime_secrets.py` → `.runtime_secrets.json` (0600, gitignored). qBit password, SABnzbd api/nzb key, aria2 `--rpc-secret`, secret ký pin. Bind daemon về `127.0.0.1` |
| S4 + S6 option yt-dlp / rclone / aria2 | Whitelist theo option module thực sự export, còn lại reject | `option_guard.py`: allowed = option module export lúc chạy − nhóm nguy hiểm (chạy lệnh, đọc/ghi file tuỳ ý, đổi config). Không export → reject |
| S7 push GitHub | Bỏ, không thao tác repo nào | Xoá nút + handler push trong `/bsetting` |
| S8 link Telegram | Chỉ đọc chat trong `AUTHORIZED_CHATS` | Kiểm `chat_id in auth_chats` trong `get_tg_link_message()` cho mọi link |
| S10 tự update | "No update" | Bỏ `python3 update.py` khỏi `/restart`, xoá `scripts/update.py`, bỏ key `UPSTREAM_*` |
| S11 TLS | Giữ nguyên | — |
| S5 SSRF | Mọi link user đi qua URL normalizer trước khi vào handler/listener; reject ngay tại đó và mention user | Repo chưa có normalizer → viết `url_guard.py`: chuẩn hoá URL, resolve DNS, reject host local/private/reserved. Gọi ở điểm đầu tiên xử lý link: `Mirror.new_event`, `YtDlp.new_event`, `Clone`, RSS feed. Thêm aria2 `--rpc-secret` làm lớp thứ hai |

- Server không cài qBittorrent / SABnzbd / JDownloader (theo Zuko) → S2 thực tế không mở trên server, vẫn sửa code.

### E.2. Luồng secret

```mermaid
sequenceDiagram
    autonumber
    box rgba(37,99,235,0.05) Bot process
        participant B as bot/__init__.py
        participant S as startup.py
    end
    box rgba(202,138,4,0.05) File
        participant F as .runtime_secrets.json
    end
    box rgba(22,163,74,0.05) Daemon local
        participant D as aria2c / qBit / SABnzbd
        participant W as web.wserver
    end
    rect rgba(202,138,4,0.16)
        Note over B,F: Lần đầu sinh, lần sau đọc lại
        B->>F: load_runtime_secrets()
        F-->>B: aria2, qBit, SABnzbd, pin secret
    end
    rect rgba(22,163,74,0.16)
        Note over S,D: Khởi động daemon
        S->>S: patch SABnzbd.ini [misc] api_key, host
        S->>D: aria-nox-nzb.sh với ARIA2_RPC_SECRET
        S->>D: qBit set_preferences(password, 127.0.0.1)
    end
    rect rgba(37,99,235,0.16)
        Note over W,F: Web selector
        W->>F: load_runtime_secrets()
        W->>W: pin = HMAC(secret, gid), 8 chữ số
    end
```

### E.3. URL guard (S5)

```mermaid
graph LR
    U["Link từ user<br/>(lệnh, reply, -i, -b, RSS)"]
    N["normalize_url()<br/>scheme, host IDNA, port"]
    R["resolve DNS<br/>mọi IP"]
    Q{"IP global?<br/>scheme hợp lệ?"}
    OK["Handler / downloader<br/>(aria2, yt-dlp, direct)"]
    X["Reject + mention user"]

    %% 0-2 chuẩn hoá (blue)
    U --> N
    N --> R
    R --> Q
    %% 3 cho qua (green)
    Q -- "có" --> OK
    %% 4 từ chối (red)
    Q -- "không" --> X

    classDef core fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef ok fill:#dcfce7,stroke:#15803d,color:#052e16
    classDef bad fill:#fee2e2,stroke:#b91c1c,color:#450a0a
    classDef user fill:#f1f5f9,stroke:#475569,color:#0f172a
    class U user
    class N,R,Q core
    class OK ok
    class X bad
    linkStyle 0,1,2 stroke:#2563eb,stroke-width:2px
    linkStyle 3 stroke:#16a34a,stroke-width:2px
    linkStyle 4 stroke:#dc2626,stroke-width:2px
```

- Reject: `localhost`, `*.localhost`, IP loopback / private / link-local / reserved / multicast / unspecified (kể cả dạng `2130706433`, `0x7f.1`, `::ffff:127.0.0.1`), host không resolve được, scheme ngoài `http`, `https`, `ftp`, `rtmp(s)`, `rtsp`, `mms`.
- Giới hạn còn lại: redirect hoặc DNS rebinding sau lúc kiểm tra vẫn có thể trỏ về local → aria2 `--rpc-secret` là lớp chặn thứ hai cho RPC.

### E.4. Bước

1. `runtime_secrets.py` (stdlib, không import `bot` để `web/` dùng được) + `.gitignore`.
1. `bot/helper/ext_utils/url_guard.py`: `normalize_url()` + `check_user_url()` → `UrlVerdict(ok, url, reason)`.
2. Wire secret: `bot/__init__.py`, `torrent_manager.py`, `startup.py`, `aria-nox-nzb.sh`, `qBittorrent.conf`, `web/wserver.py`, `bot_utils.bt_selection_buttons`.
3. `bot/helper/ext_utils/option_guard.py`: yt-dlp, rclone, aria2, qBit, toggle key, rclone config `local`.
4. Áp guard: `ytdlp.py`, `common.before_start` (rclone flags + config user), `bot_settings.edit_aria` / `edit_qbit` / `update_aria2_options`, `users_settings` (`tog`).
5. S7 / S10: `bot_settings.py`, `restart.py`, `scripts/update.py`, `config.py`, `Config`.
6. S8: `message_utils.get_tg_link_message`.
7. Test: `tests/test_runtime_secrets.py`, `tests/test_option_guard.py`, `tests/test_tg_link_guard.py`.
8. Docs: README, architecture, sổ lệch; report audit cập nhật trạng thái (ngoài repo).
