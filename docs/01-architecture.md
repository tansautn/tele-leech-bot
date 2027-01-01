# Architecture Overview

***Bot gồm những thành phần nào, khởi động theo thứ tự nào, nạp cấu hình ra sao và một task mirror/leech đi qua những bước nào — dành cho người sửa code hoặc merge từ upstream.***

**Last updated:** 2026-12-31 · verified against [`ac880ab`](https://github.com/tansautn/tele-leech-bot/commit/ac880abbed34e9efb852a2c8eb42ed4ac33a9e8b)

> [!NOTE]
> **Bot là MỘT process asyncio điều phối, việc tải nặng giao cho daemon local.**
> Bot không tự tải torrent/NZB: nó gửi lệnh tới `aria2c` / `qBittorrent` / `SABnzbd` / `JDownloader` qua RPC trên localhost,
> rồi nhận tiến độ bằng callback hoặc polling. Phần bot tự làm là: parse lệnh, queue, hậu xử lý file và upload.
> Mọi state dùng chung (task, queue, user) nằm trong dict global ở [@bot/\_\_init\_\_.py](../bot/__init__.py), bảo vệ bằng `asyncio.Lock`.

- **Tài liệu liên quan:** [@README.md](../README.md) — cài đặt và sử dụng. [@CLAUDE.md](../CLAUDE.md) — convention cho agent.
- **Bảng màu sơ đồ** (dùng chung mọi graph / sequence bên dưới):

| Màu | Vùng / node | Đường dẫn |
|---|---|---|
| Xám | Người dùng Telegram, lệnh admin | Lệnh / request từ người dùng |
| Xanh dương | Bot process (handler, module, listener) | Luồng điều khiển nội bộ |
| Vàng | File cấu hình, env var | — |
| Xanh lá | Daemon local (aria2c, qBittorrent, SABnzbd, JDownloader, web) | Daemon ghi file |
| Cyan | MongoDB, thư mục `downloads/` | Đọc / ghi state |
| Hồng | Dịch vụ ngoài (Telegram, Google Drive, Rclone remote) | — |
| Cam | — | Dispatch: bot giao việc cho daemon |
| Đỏ | Queue | Callback / polling tiến độ (nét đứt) |
| Tím | — | Upload kết quả ra ngoài |

## Mục lục

- [1. Thuật ngữ](#1-thuật-ngữ)
- [2. Components & vai trò](#2-components--vai-trò)
- [3. Khởi động](#3-khởi-động)
- [4. Nạp cấu hình](#4-nạp-cấu-hình)
- [5. Pipeline một task](#5-pipeline-một-task)
- [6. Lifecycle & queue](#6-lifecycle--queue)
- [7. Phân quyền](#7-phân-quyền)
- [8. Endpoints & cổng local](#8-endpoints--cổng-local)
- [9. Vận hành](#9-vận-hành)
- [10. Điểm cần xử lý](#10-điểm-cần-xử-lý)

## 1. Thuật ngữ

| Term | Định danh trong code | Mô tả |
|---|---|---|
| **Mirror** | `Mirror(is_leech=False)` | Tải rồi upload lên Google Drive hoặc Rclone remote |
| **Leech** | `is_leech=True` | Tải rồi upload lên Telegram |
| **Task** | `TaskConfig` → `TaskListener` → `Mirror` / `YtDlp` / `Clone` | Một lệnh của user. Object vừa giữ option vừa nhận callback |
| **mid** | `listener.mid` (= message id) | Khoá của task trong `task_dict`, `queued_dl`, `queued_up`; thư mục `downloads/<mid>` |
| **gid** | `download.gid()` | Id của job bên daemon (aria2 gid, torrent hash, nzo_id…) |
| **Engine** | `is_qbit`, `is_jd`, `is_nzb`, `is_ytdlp` | Daemon / thư viện thực hiện tải |
| **up_dest** | `listener.up_dest` | Đích upload đã resolve: GDrive id, Rclone path, hoặc chat Telegram |
| **Status object** | `status_utils/*_status.py` | Adapter đọc tiến độ của từng engine, nằm trong `task_dict[mid]` |
| **Module** | `ENABLED_MODULES` | Bật/tắt engine: `aria2c`, `qBit`, `nZB`, `jD`, `rclone` (`tgLeech`, `ytDlp` chưa được kiểm tra trong code) |

## 2. Components & vai trò

### 2.1. Tổng quan

```mermaid
graph TB
    subgraph Users["Người dùng"]
        U["User / group chat"]
        BR["Trình duyệt<br/>(chọn file torrent)"]
    end
    subgraph Ext["Dịch vụ ngoài"]
        TG(["Telegram MTProto"])
        GD["Google Drive API"]
        RC["Rclone remote"]
    end
    subgraph Bot["Bot process — python -m bot"]
        CL["TgClient<br/>bot + user session"]
        H["handlers.py<br/>+ CustomFilters"]
        M["modules/*<br/>Mirror, YtDlp, Clone"]
        TL["TaskListener<br/>hậu xử lý + upload"]
    end
    subgraph Daemons["Daemon local"]
        D["aria2c · qBittorrent<br/>SABnzbd · JDownloader"]
        WEB["web.wserver<br/>FastAPI"]
    end
    subgraph Stores["State"]
        DB[("MongoDB")]
        FS[("downloads/MID")]
    end

    %% 0-1 lệnh từ user (slate)
    U -- "/mirror link" --> TG
    BR -- "BASE_URL + pin" --> WEB
    %% 2-4 điều khiển nội bộ (blue)
    TG -- "update" --> CL
    CL --> H
    H --> M
    %% 5 dispatch (orange)
    M -- "addUri / add torrent / add nzb" --> D
    %% 6-7 daemon (green)
    D -- "ghi file" --> FS
    WEB -- "chọn / bỏ file" --> D
    %% 8 callback / polling (red, nét đứt)
    D -.-> TL
    %% 9 hậu xử lý (blue)
    TL -- "7z, ffmpeg, split" --> FS
    %% 10 state (cyan)
    M -- "user_data, rss, settings" --> DB
    %% 11-13 upload (purple)
    TL -- "leech" --> CL
    TL -- "upload" --> GD
    TL -- "rclone copy" --> RC

    classDef user fill:#f1f5f9,stroke:#475569,color:#0f172a
    classDef ext fill:#fce7f3,stroke:#be185d,color:#500724
    classDef core fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef daemon fill:#dcfce7,stroke:#15803d,color:#052e16
    classDef store fill:#cffafe,stroke:#0e7490,color:#083344
    class U,BR user
    class TG,GD,RC ext
    class CL,H,M,TL core
    class D,WEB daemon
    class DB,FS store
    style Users fill:#f8fafc,stroke:#94a3b8,stroke-width:2px,color:#0f172a
    style Ext fill:#fdf2f8,stroke:#ec4899,stroke-width:2px,color:#500724
    style Bot fill:#eff6ff,stroke:#3b82f6,stroke-width:2px,color:#0f172a
    style Daemons fill:#f0fdf4,stroke:#22c55e,stroke-width:2px,color:#052e16
    style Stores fill:#ecfeff,stroke:#06b6d4,stroke-width:2px,color:#083344
    linkStyle 0,1 stroke:#64748b,stroke-width:1.5px
    linkStyle 2,3,4 stroke:#2563eb,stroke-width:2px
    linkStyle 5 stroke:#ea580c,stroke-width:2.5px
    linkStyle 6,7 stroke:#16a34a,stroke-width:2px
    linkStyle 8 stroke:#dc2626,stroke-width:2px,stroke-dasharray:6 4
    linkStyle 9 stroke:#2563eb,stroke-width:2px
    linkStyle 10 stroke:#0891b2,stroke-width:1.5px
    linkStyle 11,12,13 stroke:#7c3aed,stroke-width:2.5px
```

| Component | File | Vai trò |
|---|---|---|
| **Global state** | [@bot/\_\_init\_\_.py](../bot/__init__.py) | Event loop (uvloop), `ENABLED_MODULES`, dict `task_dict` / `queued_dl` / `user_data` / `rss_dict`…, các `Lock`, `scheduler` |
| **Entry point** | [@bot/\_\_main\_\_.py](../bot/__main__.py) | Thứ tự khởi động — [§3](#3-khởi-động) |
| **Config** | [@config_manager.py](../bot/core/config_manager.py) | Class `Config` (classmethod), nguồn sự thật của mọi key — [§4](#4-nạp-cấu-hình) |
| **TgClient** | [@mltb_client.py](../bot/core/mltb_client.py) | Pyrogram (`kurigram`) bot client + user client tuỳ chọn (Premium → split 4 GB) |
| **TorrentManager** | [@torrent_manager.py](../bot/core/torrent_manager.py) | Client aria2 (WebSocket) + qBittorrent (HTTP, bọc retry `tenacity`) |
| **Handlers** | [@handlers.py](../bot/core/handlers.py) | Đăng ký mọi command + callback query, gắn filter quyền — [§7](#7-phân-quyền) |
| **Command modules** | [@bot/modules/](../bot/modules/) | Một file một nhóm lệnh. `mirror_leech.py`, `ytdlp.py`, `clone.py` tạo task |
| **TaskConfig** | [@common.py](../bot/helper/common.py) | Base của task: option, `before_start()`, extract / ffmpeg / zip / split |
| **TaskListener** | [@task_listener.py](../bot/helper/listeners/task_listener.py) | `on_download_complete` → hậu xử lý → upload → `on_upload_complete` |
| **Queue** | [@task_manager.py](../bot/helper/ext_utils/task_manager.py) | `check_running_tasks()`, `start_from_queued()` — [§6.2](#62-queue) |
| **Status message** | [@message_utils.py](../bot/helper/telegram_helper/message_utils.py) | `update_status_message()` chạy theo `SetInterval(STATUS_UPDATE_INTERVAL)` |
| **DB** | [@db_handler.py](../bot/helper/ext_utils/db_handler.py) | `AsyncMongoClient`, collection `settings.*`, `users`, `rss.<bot_id>`, `tasks.<bot_id>` |
| **Web selector** | [@wserver.py](../web/wserver.py) | FastAPI chạy bằng Gunicorn khi có `BASE_URL` — [§8](#8-endpoints--cổng-local) |

### 2.2. Định tuyến engine

- `Mirror.new_event()` chọn downloader theo cờ lệnh và dạng link ([@mirror_leech.py](../bot/modules/mirror_leech.py)). Link HTML được thử đổi qua `direct_link_generator` trước.

```mermaid
graph LR
    N["Mirror.new_event()"]
    Y["YtDlp.new_event()"]
    TGD["TelegramDownloadHelper"]
    DD["add_direct_download"]
    JD["add_jd_download"]
    QB["add_qb_torrent"]
    NZ["add_nzb"]
    RCD["add_rclone_download"]
    GDD["add_gd_download"]
    A2["add_aria2_download"]
    YT["YoutubeDLHelper"]

    %% 0-7 chọn downloader (blue)
    N -- "reply file Telegram" --> TGD
    N -- "link sinh ra dict nhiều file" --> DD
    N -- "/jd*" --> JD
    N -- "/qb*" --> QB
    N -- "/nzb*" --> NZ
    N -- "rclone path" --> RCD
    N -- "GDrive link / id" --> GDD
    N -- "còn lại: URL, magnet, .torrent" --> A2
    %% 8 yt-dlp (blue)
    Y -- "/ytdl*" --> YT

    classDef core fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef daemon fill:#dcfce7,stroke:#15803d,color:#052e16
    classDef ext fill:#fce7f3,stroke:#be185d,color:#500724
    class N,Y core
    class DD,JD,QB,NZ,A2 daemon
    class TGD,RCD,GDD,YT ext
    linkStyle 0,1,2,3,4,5,6,7,8 stroke:#2563eb,stroke-width:2px
```

- _Xanh lá = giao cho daemon local · hồng = bot tự gọi thư viện / dịch vụ ngoài trong process._

| Engine | Downloader | Nhận tiến độ bằng | Status |
|---|---|---|---|
| **aria2c** | [@aria2_download.py](../bot/helper/mirror_leech_utils/download_utils/aria2_download.py) | Callback WebSocket `onDownloadComplete` / `onBtDownloadComplete` / `onDownloadError` ([@aria2_listener.py](../bot/helper/listeners/aria2_listener.py)) | `aria2_status.py` |
| **Direct (nhiều file)** | [@direct_downloader.py](../bot/helper/mirror_leech_utils/download_utils/direct_downloader.py) | Vòng lặp trong [@direct_listener.py](../bot/helper/listeners/direct_listener.py), tải qua aria2 | `direct_status.py` |
| **qBittorrent** | [@qbit_download.py](../bot/helper/mirror_leech_utils/download_utils/qbit_download.py) | Polling 3 giây ([@qbit_listener.py](../bot/helper/listeners/qbit_listener.py)) | `qbit_status.py` |
| **JDownloader** | [@jd_download.py](../bot/helper/mirror_leech_utils/download_utils/jd_download.py) | Polling 3 giây qua MyJD API ([@jdownloader_listener.py](../bot/helper/listeners/jdownloader_listener.py)) | `jdownloader_status.py` |
| **SABnzbd** | [@nzb_downloader.py](../bot/helper/mirror_leech_utils/download_utils/nzb_downloader.py) | Polling ([@nzb_listener.py](../bot/helper/listeners/nzb_listener.py)) | `nzb_status.py` |
| **yt-dlp** | [@yt_dlp_download.py](../bot/helper/mirror_leech_utils/download_utils/yt_dlp_download.py) | Progress hook của thư viện, trong process | `yt_dlp_status.py` |
| **Telegram** | [@telegram_download.py](../bot/helper/mirror_leech_utils/download_utils/telegram_download.py) | Progress callback Pyrogram | `telegram_status.py` |
| **GDrive / Rclone** | `gd_download.py` / `rclone_download.py` | Trong helper (API / subprocess `rclone`) | `gdrive_status.py` / `rclone_status.py` |

## 3. Khởi động

- Toàn bộ khởi động chạy trong `bot_loop.run_until_complete(main())`, sau đó mới đăng ký handler và `run_forever()`.

```mermaid
sequenceDiagram
    autonumber
    box rgba(37,99,235,0.05) Bot process
        participant P as python -m bot
        participant C as Config
        participant S as startup.py
        participant T as TgClient
        participant TM as TorrentManager
    end
    box rgba(22,163,74,0.05) Daemon local
        participant D as aria2c / qBit / SABnzbd
    end
    box rgba(8,145,178,0.05) State
        participant DB as MongoDB
    end

    rect rgba(37,99,235,0.16)
        Note over P,C: Import bot/__init__.py
        P->>P: uvloop, load_dotenv, ENABLED_MODULES
    end
    rect rgba(202,138,4,0.16)
        Note over P,DB: Nạp cấu hình
        P->>C: Config.load() (config.py, .env, env)
        P->>S: load_settings()
        S->>DB: deployConfig, settings.*, users, rss
        DB-->>C: load_dict(settings.config) khi deploy config không đổi
    end
    rect rgba(22,163,74,0.16)
        Note over P,D: Kết nối
        P->>T: start_bot() + start_user()
        P->>S: load_configurations() + update_variables()
        S->>D: chạy aria-nox-nzb.sh, gunicorn nếu có BASE_URL
        P->>TM: initiate() theo ENABLED_MODULES
        TM->>D: WebSocket 6800, HTTP 8090
        P->>D: update_*_options() và PROXY_URL
    end
    rect rgba(8,145,178,0.16)
        Note over P,DB: Hậu khởi động (gather)
        P->>DB: save_settings()
        P->>T: restart_notification(), telegraph
    end
    rect rgba(37,99,235,0.16)
        Note over P,TM: Sẵn sàng
        P->>TM: add_aria2_callbacks()
        P->>P: add_handlers(), run_forever()
    end
```

- **Import `bot.modules.rss` có side effect:** dòng cuối file gọi `add_job()` + `scheduler.start()` → RSS job chạy mỗi `RSS_DELAY` giây ngay khi handler được import.
- **`update_variables()`** dịch chuỗi config sang state: `AUTHORIZED_CHATS` → `auth_chats`, `SUDO_USERS` → `sudo_users`, `GDRIVE_ID` + `list_drives.txt` → `drives_ids`. Ép `LEECH_SPLIT_SIZE` ≤ `TgClient.MAX_SPLIT_SIZE`.

## 4. Nạp cấu hình

- **Một nơi lưu default values: [@config.py](../config.py)** — chỉ phép gán literal, không import, không secret. `.env` và env var đè lên theo lớp.

| Lớp (thấp → cao) | Nguồn | Ghi chú |
|---|---|---|
| 1 | Thuộc tính class `Config` | Schema + kiểu của mọi key |
| 2 | `config.py` (tracked) | Default của project — sửa default ở đây |
| 3 | `.env` (gitignored) | Secret + giá trị riêng mỗi deploy. Nạp bằng `load_dotenv(override=False)` |
| 4 | Env var của process | systemd / supervisor / shell — thắng `.env` |
| 5 | MongoDB `settings.config` | Override từ `/bsetting`, CHỈ áp khi lớp 2–4 không đổi so với lần trước |

```mermaid
graph TD
    S["Config.load()"]
    MOD["_load_from_module()<br/>default từ config.py"]
    DOT["_load_dotenv()<br/>.env → os.environ"]
    ENV["_load_from_env()<br/>env var đè lên"]
    V["_validate_required_config()"]
    Q2{"DATABASE_URL?"}
    Q3{"get_deploy_config()<br/>khác deployConfig?"}
    W["Ghi deployConfig mới<br/>bỏ qua override cũ"]
    L["load_dict(settings.config)<br/>áp override từ /bsetting"]
    SV["save_settings()<br/>Config.get_all() → settings.config"]
    RUN["Bot chạy với Config"]
    BS["/bsetting"]
    SET["Config.set() + database.update_config()"]
    F1["config.py"]
    F2[".env"]
    F3["env var của process"]
    DB[("MongoDB settings.*")]

    %% 0-2 nguồn cấu hình (yellow)
    F1 --> MOD
    F2 --> DOT
    F3 --> ENV
    %% 3-11 luồng nạp (blue)
    S --> MOD
    MOD --> DOT
    DOT --> ENV
    ENV --> V
    V --> Q2
    Q2 -- "không" --> RUN
    Q2 -- "có" --> Q3
    Q3 -- "có" --> W
    Q3 -- "không" --> L
    %% 12-13 (blue)
    W --> SV
    L --> SV
    %% 14-15 ghi / đọc state (cyan)
    SV --> DB
    DB --> L
    %% 16 (blue)
    SV --> RUN
    %% 17-18 đổi lúc chạy (slate)
    BS --> SET
    SET --> DB

    classDef core fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef cfg fill:#fef9c3,stroke:#a16207,color:#422006
    classDef store fill:#cffafe,stroke:#0e7490,color:#083344
    classDef user fill:#f1f5f9,stroke:#475569,color:#0f172a
    class S,MOD,DOT,ENV,V,Q2,Q3,W,L,SV,RUN,SET core
    class F1,F2,F3 cfg
    class DB store
    class BS user
    linkStyle 0,1,2 stroke:#ca8a04,stroke-width:2px
    linkStyle 3,4,5,6,7,8,9,10,11 stroke:#2563eb,stroke-width:2px
    linkStyle 12,13 stroke:#2563eb,stroke-width:2px
    linkStyle 14,15 stroke:#0891b2,stroke-width:2px
    linkStyle 16 stroke:#2563eb,stroke-width:2px
    linkStyle 17,18 stroke:#64748b,stroke-width:1.5px
```

- **Giá trị "unset"** = `None` hoặc chuỗi rỗng → không đè lớp dưới. `False`, `0`, `[]`, `{}` là giá trị thật và được áp.
  - Hệ quả: không thể xoá trắng một default khác rỗng bằng `KEY=""` trong `.env` — sửa trong `config.py`.
- **`get_deploy_config()`** — snapshot các key được lớp 2–4 set (đã đổi kiểu). [@startup.py](../bot/core/startup.py) `load_settings()` so snapshot này với `deployConfig` trong MongoDB.
  - Đổi `config.py`, `.env` hoặc env var → snapshot đổi → ghi `deployConfig` mới, override `/bsetting` cũ KHÔNG được áp, rồi `save_settings()` ghi đè `settings.config`.
  - Không đổi → override `/bsetting` được áp lên trên.
- **`ENABLED_MODULES`** đọc trong [@bot/\_\_init\_\_.py](../bot/__init__.py) lúc import — file này gọi `load_dotenv` trước, nên nhận cả `.env` lẫn env var (không đọc từ `config.py`).
- Test: [@test_config_loading.py](../tests/test_config_loading.py).

## 5. Pipeline một task

- Ví dụ `/mirror <url>` qua aria2c. Engine khác chỉ khác ở phase "Tải".

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    box rgba(37,99,235,0.05) Bot process
        participant M as Mirror
        participant Q as task_manager
        participant TL as TaskListener
        participant UP as Uploader
    end
    box rgba(22,163,74,0.05) Daemon local
        participant D as aria2c
    end

    rect rgba(37,99,235,0.16)
        Note over U,M: Parse
        U->>M: /mirror url -flags
        M->>M: arg_parser(), get_tag()
        M->>M: guard_user_link() — reject + mention nếu link local
        M->>M: before_start() — lọc flag rclone
        M->>M: direct_link_generator nếu link là trang HTML
    end
    rect rgba(220,38,38,0.16)
        Note over M,Q: Queue tải
        M->>Q: check_running_tasks(dl)
        Q-->>M: is_over_limit, Event
    end
    rect rgba(234,88,12,0.16)
        Note over M,D: Tải
        M->>D: addUri (pause=true nếu vào queue)
        M->>TL: on_download_start(), status message
        D--)TL: onDownloadComplete
    end
    rect rgba(37,99,235,0.16)
        Note over TL,TL: Hậu xử lý
        TL->>TL: join, extract, ffmpeg, name_sub
        TL->>TL: screenshots, convert, sample, zip, split
    end
    rect rgba(220,38,38,0.16)
        Note over TL,Q: Queue upload
        TL->>Q: check_running_tasks(up)
        Q-->>TL: Event.wait() nếu đầy
    end
    rect rgba(124,58,237,0.16)
        Note over TL,UP: Upload
        TL->>UP: Telegram / GoogleDrive / Rclone
        UP->>TL: on_upload_complete()
        TL->>U: link hoặc file, clean_download()
        TL->>Q: start_from_queued()
    end
```

- **Thứ tự hậu xử lý cố định** trong `on_download_complete()`: join → extract → ffmpeg → name substitute → screenshots → convert → sample video → compress → split (chỉ leech, không nén).
- **Đích upload** chọn theo thứ tự: leech → `TelegramUploader`; `up_dest` là GDrive id → `GoogleDriveUpload`; còn lại → `RcloneTransferHelper`.
- **Seed torrent (`-d`):** upload đọc từ bản symlink `downloads/<mid>10000`, file gốc tiếp tục seed.

## 6. Lifecycle & queue

### 6.1. Trạng thái task

```mermaid
stateDiagram-v2
    [*] --> Parsing: lệnh mirror / leech
    Parsing --> QueueDl: vượt giới hạn tải
    Parsing --> Download: còn slot
    QueueDl --> Download: start_from_queued
    Download --> PostProcess: on_download_complete
    PostProcess --> QueueUp: vượt giới hạn upload
    PostProcess --> Upload: còn slot
    QueueUp --> Upload: start_from_queued
    Upload --> Seed: torrent với -d
    Upload --> Done: on_upload_complete
    Seed --> Done: đạt ratio hoặc time
    Download --> Failed: on_download_error
    Upload --> Failed: on_upload_error
    QueueDl --> Cancelled: /cancel
    Download --> Cancelled: /cancel
    Done --> [*]
    Failed --> [*]
    Cancelled --> [*]

    classDef waiting fill:#fef9c3,stroke:#a16207,stroke-width:2px,color:#422006
    classDef active fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#0f172a
    classDef ok fill:#dcfce7,stroke:#15803d,stroke-width:2px,color:#052e16
    classDef bad fill:#fee2e2,stroke:#b91c1c,stroke-width:2px,color:#450a0a
    classDef gone fill:#e5e7eb,stroke:#4b5563,stroke-width:2px,color:#111827
    class QueueDl,QueueUp waiting
    class Parsing,Download,PostProcess,Upload,Seed active
    class Done ok
    class Failed bad
    class Cancelled gone
```

- _Vàng = chờ queue · xanh dương = đang chạy · xanh lá = xong · đỏ = lỗi · xám = huỷ._
- Tên state khớp `MirrorStatus` trong [@status_utils.py](../bot/helper/ext_utils/status_utils.py) (`QueueDl`, `Download`, `Extract`/`FFmpeg`/`Archive`/`Split`…, `QueueUp`, `Upload`, `Seed`). `PostProcess` gom các status hậu xử lý.

### 6.2. Queue

- **Hai tập đang chạy** `non_queued_dl`, `non_queued_up` và **hai hàng chờ** `queued_dl`, `queued_up` (dict `mid → asyncio.Event`), cùng khoá `queue_dict_lock`.
- **`check_running_tasks(listener, state)`** — task vượt giới hạn khi:
  - `QUEUE_ALL` > 0 và `dl + up ≥ QUEUE_ALL` (và giới hạn riêng của state, nếu có, cũng đã đầy); hoặc
  - giới hạn riêng `QUEUE_DOWNLOAD` / `QUEUE_UPLOAD` đã đầy.
  - Bỏ qua kiểm tra khi có `-f` (cả hai), `-fd` (tải), `-fu` (upload).
- **`start_from_queued()`** — gọi sau mỗi lần một task rời một tập. Ưu tiên giải phóng **upload trước download** khi có `QUEUE_ALL`.
- Task chờ tải với aria2 vẫn được add vào daemon ở trạng thái pause (`pause` / `pause-metadata`), `Event.set()` mới cho chạy tiếp.

## 7. Phân quyền

| Filter | Điều kiện đúng (một trong) | Gắn cho |
|---|---|---|
| **`CustomFilters.owner`** | `uid == OWNER_ID` | `/shell`, `/exec`, `/aexec`, `/clearlocals`, `/addsudo`, `/rmsudo` |
| **`CustomFilters.sudo`** | owner · `user_data[uid]["SUDO"]` · `uid in sudo_users` | `/bsetting`, `/auth`, `/unauth`, `/users`, `/restart`, `/log` |
| **`CustomFilters.authorized`** | owner/sudo · `user_data[uid]["AUTH"]` · chat trong `user_data` có `AUTH` (lọc theo topic) · chat trong `auth_chats` | Lệnh mirror/leech, status, cancel, GDrive tools, `/usetting` |

- `^userset` cần `authorized`. Không filter: `/start` và phần lớn callback query (`^cancel`, `^status`, `^sel`…) — module tự kiểm tra người bấm. Nguồn: [@filters.py](../bot/helper/telegram_helper/filters.py), [@handlers.py](../bot/core/handlers.py).
### 7.1. Lớp bảo vệ input

| Lớp | File | Chặn gì | Khi bị chặn |
|---|---|---|---|
| **URL guard** | [@url_guard.py](../bot/helper/ext_utils/url_guard.py) | Chuẩn hoá URL, resolve DNS, reject `localhost` / IP private / loopback / link-local / reserved, scheme lạ | Dừng ngay ở handler, mention user kèm lý do |
| **Option guard** | [@option_guard.py](../bot/helper/ext_utils/option_guard.py) | Option yt-dlp / flag rclone / option aria2, qBittorrent: chỉ nhận option module đang export, trừ nhóm chạy lệnh / đọc-ghi file / đổi wiring | Báo option bị từ chối, không chạy task |
| **Rclone config user** | `find_rclone_local_access()` | Remote `local`, alias / crypt / union trỏ vào đường dẫn trên server | Từ chối lúc upload và lúc dùng (trừ super user) |
| **Settings toggle** | `is_toggle_allowed()` | `userset tog`: user thường chỉ toggle key có sẵn trong menu; `AUTH` / `SUDO` chỉ super user | "Not allowed!" |
| **Link Telegram** | `get_tg_link_message()` | Chỉ đọc chat có trong `AUTHORIZED_CHATS` (config / `.env`) | Báo lỗi, mention user |
| **Literal parser** | `safe_literal()` | Thay `eval()` | Báo định dạng sai |

```mermaid
graph LR
    U["Lệnh của user"]
    H["Handler<br/>Mirror / YtDlp / Clone / RSS"]
    G1["url_guard"]
    G2["option_guard"]
    D["Downloader + daemon"]
    X["Reject + mention user"]

    %% 0-1 luồng lệnh (slate, blue)
    U --> H
    H --> G1
    %% 2 qua guard (blue)
    G1 -- "link hợp lệ" --> G2
    %% 3 dispatch (orange)
    G2 -- "option hợp lệ" --> D
    %% 4-5 từ chối (red, nét đứt)
    G1 -. "link local / lạ" .-> X
    G2 -. "option nguy hiểm" .-> X

    classDef user fill:#f1f5f9,stroke:#475569,color:#0f172a
    classDef core fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef daemon fill:#dcfce7,stroke:#15803d,color:#052e16
    classDef bad fill:#fee2e2,stroke:#b91c1c,color:#450a0a
    class U user
    class H,G1,G2 core
    class D daemon
    class X bad
    linkStyle 0 stroke:#64748b,stroke-width:1.5px
    linkStyle 1,2 stroke:#2563eb,stroke-width:2px
    linkStyle 3 stroke:#ea580c,stroke-width:2.5px
    linkStyle 4,5 stroke:#dc2626,stroke-width:2px,stroke-dasharray:6 4
```

- **Super user** = owner hoặc sudo (`TaskConfig.is_super_user`, `CustomFilters.sudo`).
- **Giới hạn còn lại của URL guard:** redirect hoặc DNS rebinding sau lúc kiểm tra vẫn có thể trỏ về local. aria2 RPC có `--rpc-secret` nên request giả mạo không gọi được RPC.
- _Khi merge upstream:_ upstream không có các lớp này — PHẢI giữ lại. Test: `tests/test_url_guard.py`, `tests/test_option_guard.py`, `tests/test_tg_link_guard.py`.

### 7.2. Không `eval()`

- **Không `eval()` trên input không tin cậy.** Mọi chỗ parse literal từ user (`-opt`, `-ff [...]`, `/usetting`, `/bsetting`, `CLONE_DUMP_CHATS`) đi qua
  `safe_literal()` trong [@bot_utils.py](../bot/helper/ext_utils/bot_utils.py) (`ast.literal_eval` + kiểm tra kiểu + giới hạn độ dài).
  Callback `list_types` so sánh chuỗi `"True"` thay vì `eval` callback data (data callback có thể bị client giả mạo).
  Output `ffprobe` và body lỗi Google API parse bằng `json.loads`. Chỉ `/exec`, `/aexec` (owner) còn chạy code — đúng mục đích.
  - _Khi merge upstream:_ upstream vẫn dùng `eval()` ở các chỗ này — PHẢI giữ `safe_literal`. Test: [@test_safe_literal.py](../tests/test_safe_literal.py).

## 8. Endpoints & cổng local

| Endpoint / cổng | Caller | Auth | Handler | Hiệu ứng |
|---|---|---|---|---|
| `GET /` | Trình duyệt | — | `homepage()` | Trang giới thiệu |
| `GET /app/files` | Trình duyệt | — | `files()` | Render `page.html` chọn file |
| `GET\|POST /app/files/torrent?gid=&pin=` | `page.html` | `pin` = HMAC(`web_pin_secret`, `gid`), 8 chữ số | `handle_torrent()` | GET: cây file. POST: chọn/bỏ file trên aria2 / qBittorrent / SABnzbd, đổi tên |
| `127.0.0.1:6800/jsonrpc` | Bot, web | `--rpc-secret` = `aria2_rpc_secret` | aria2c | RPC + WebSocket event |
| `127.0.0.1:8090/api/v2/` | Bot, web | localhost không cần auth; password = `qbit_password` | qbittorrent-nox | WebUI API |
| `127.0.0.1:8070` | Bot, web | API key = `sabnzbd_api_key` | sabnzbdplus | REST API |
| `0.0.0.0:BASE_URL_PORT` | Internet | xem dòng trên | Gunicorn + `web.wserver:app` | Chỉ chạy khi có `BASE_URL` |

- **Secret sinh lần đầu chạy:** [@runtime_secrets.py](../runtime_secrets.py) tạo `.runtime_secrets.json` (gitignored, mode 0600) ở repo root, lần sau đọc lại. Xoá file = đổi toàn bộ secret ở lần khởi động sau.
  - `startup.py` ghi `api_key`, `nzb_key`, `host = 127.0.0.1` vào `[misc]` của `SABnzbd.ini` trước khi chạy daemon (kể cả khi file được khôi phục từ MongoDB), truyền `ARIA2_RPC_SECRET` cho `aria-nox-nzb.sh`, ép password + bind `127.0.0.1` cho qBittorrent.
- `pin` = HMAC-SHA256(`web_pin_secret`, `gid`) rút gọn 8 chữ số, so sánh constant-time ([@runtime_secrets.py](../runtime_secrets.py) `web_pin`).
  - `WEB_PINCODE = False` → pin nằm sẵn trong URL nút "Select Files".
  - `WEB_PINCODE = True` → URL không kèm pin, user bấm nút "Pincode" để bot gửi pin riêng.

## 9. Vận hành

| Thành phần | Lịch / trigger | Tác động |
|---|---|---|
| `update_status_message` | `SetInterval(STATUS_UPDATE_INTERVAL)` mỗi chat | Sửa tin nhắn status |
| `rss_monitor` | APScheduler, mỗi `RSS_DELAY` giây | Đọc feed, tạo task theo lệnh đã đăng ký |
| `_qb_listener`, `_jd_listener`, `_nzb_listener` | Vòng `sleep(3)` khi có task của engine | Phát hiện xong / lỗi / stalled |
| `/restart` | Sudo | Dừng daemon (`pkill`), `os.execl` lại `python -m bot`. KHÔNG tự update code |

- **Không thao tác git từ bot.** Đã bỏ tự update (`scripts/update.py`, key `UPSTREAM_*`) và nút push file private trong `/bsetting`. Cập nhật code bằng `git pull` thủ công.
- **CẦN REVIEW — engine tắt vẫn có lệnh.** Mọi command `/qb*`, `/jd*`, `/nzb*` luôn đăng ký; [@aria-nox-nzb.sh](../aria-nox-nzb.sh) luôn khởi động cả 3 daemon dù `ENABLED_MODULES` tắt chúng.
- `Config.ENABLED_MODULES` tồn tại nhưng không được code dùng — giá trị thật đọc từ `.env` / env var ([§4](#4-nạp-cấu-hình)).

<details><summary>Đường dẫn cố định (giả định chạy root trong container)</summary>

| Đường dẫn | Dùng cho |
|---|---|
| `<cwd>/downloads/` | `DOWNLOAD_DIR` — cố định, không phải key cấu hình |
| `/root/.netrc` | Copy từ `.netrc` lúc khởi động |
| `/JDownloader/cfg`, `/JDownloader/JDownloader.jar` | JDownloader |
| `log.txt`, `.restartmsg` | Log, tin nhắn báo restart |
| `.runtime_secrets.json` | Secret sinh lần đầu chạy ([§8](#8-endpoints--cổng-local)) |
| `thumbnails/`, `rclone/`, `tokens/` | File của user, khôi phục từ MongoDB lúc khởi động |

</details>

## 10. Điểm cần xử lý

| Marker | Vấn đề | Chi tiết |
|---|---|---|
| **CẦN REVIEW** | Engine tắt vẫn đăng ký lệnh, daemon vẫn khởi động | [§9](#9-vận-hành) |
| **CẦN XÁC NHẬN** | Chạy non-root → chuỗi `cp /root/.netrc && ./aria-nox-nzb.sh` dừng, daemon không chạy | [@README.md §2](../README.md#2-điều-kiện-tiên-quyết) |

- Tài liệu cũ lệch code: [@code-doc-missmatch.md](need-reviews/code-doc-missmatch.md).
