# Tele Leech Bot

***Telegram bot tải file từ torrent, magnet, link trực tiếp, Usenet, yt-dlp, Google Drive, Rclone hoặc chính Telegram, xử lý sau tải (giải nén, nén, ffmpeg, đổi tên), rồi đẩy lên Telegram, Google Drive hoặc Rclone remote.***

**Last updated:** 2026-12-31 · verified against [`ac880ab`](https://github.com/tansautn/tele-leech-bot/commit/ac880abbed34e9efb852a2c8eb42ed4ac33a9e8b)

> [!IMPORTANT]
> **Fork của [mirror-leech-telegram-bot](https://github.com/anasty17/mirror-leech-telegram-bot), chạy bằng Pixi trên một máy Linux (không Docker).**
> Bot tự khởi động `aria2c`, `qbittorrent-nox`, `sabnzbdplus` trên localhost — các binary này PHẢI có sẵn trong `PATH` của máy.
> Hai điểm khác upstream: bật/tắt engine bằng `ENABLED_MODULES`, và proxy cho download engine bằng `PROXY_URL` / cờ `-px`.

## Mục lục

- [1. Bot làm được gì](#1-bot-làm-được-gì)
- [2. Điều kiện tiên quyết](#2-điều-kiện-tiên-quyết)
- [3. Cài đặt](#3-cài-đặt)
- [4. Cấu hình](#4-cấu-hình)
- [5. Chạy bot](#5-chạy-bot)
- [6. Sử dụng](#6-sử-dụng)
- [7. Tài liệu khác](#7-tài-liệu-khác)
- [8. Khắc phục sự cố](#8-khắc-phục-sự-cố)
- [9. Điểm cần xử lý](#9-điểm-cần-xử-lý)
- [10. License](#10-license)

## 1. Bot làm được gì

| Nhóm | Hỗ trợ | Ghi chú |
|---|---|---|
| **Nguồn tải** | HTTP/FTP trực tiếp, magnet, `.torrent`, `.nzb`, link JDownloader, yt-dlp (~mọi site video), Google Drive, Rclone path, file/link Telegram | Link trang chia sẻ (filehost) được đổi sang link trực tiếp bằng [@direct_link_generator.py](bot/helper/mirror_leech_utils/download_utils/direct_link_generator.py) |
| **Đích upload** | Telegram (leech), Google Drive, Rclone remote | Mặc định chọn bằng `DEFAULT_UPLOAD` (`gd` hoặc `rc`), ghi đè từng task bằng `-up` |
| **Hậu xử lý** | Giải nén `-e`, nén `-z` (có mật khẩu), nối file `-j`, ffmpeg `-ff`, chuyển đổi media `-ca`/`-cv`, sample video `-sv`, screenshot `-ss`, đổi tên `-ns`, chia nhỏ khi leech | Chạy tuần tự sau khi tải xong — xem [@01-architecture.md §5](docs/01-architecture.md#5-pipeline-một-task) |
| **Quản lý task** | Status realtime, huỷ, queue (giới hạn tải/upload song song), force start, chọn file torrent qua web, bulk link, RSS tự động | — |
| **Google Drive tools** | Clone, đếm, xoá, tìm kiếm | Lệnh `/clone`, `/count`, `/del`, `/list` |
| **Tìm kiếm** | Torrent (plugin qBittorrent hoặc search API), NZB (NZBHydra) | `/search`, `/nzbsearch` |

## 2. Điều kiện tiên quyết

- **Telegram:** bot token từ [@BotFather](https://t.me/BotFather), `API_ID` + `API_HASH` từ [my.telegram.org](https://my.telegram.org), Telegram user id của chủ bot.
- **Pixi:** [cài đặt](https://pixi.sh/latest/#installation). Python 3.11 và mọi thư viện Python do Pixi quản lý — xem [@02-pixi-guide.md](docs/02-pixi-guide.md).
- **Binary hệ thống** — Pixi KHÔNG cài các binary này:

| Binary | Dùng cho | BẮT BUỘC khi |
|---|---|---|
| `aria2c` | Link trực tiếp, magnet/torrent mặc định | Luôn — [@aria-nox-nzb.sh](aria-nox-nzb.sh) gọi khi khởi động |
| `qbittorrent-nox` | Lệnh `/qb*`, torrent search | Luôn — script khởi động gọi |
| `sabnzbdplus` | Lệnh `/nzb*` | Luôn — script khởi động gọi |
| `ffmpeg`, `ffprobe` | Thumbnail, split video, convert, `-ff` | Leech media |
| `7z`, `split` | Giải nén / nén / chia file | Dùng `-e`, `-z`, leech file lớn |
| `rclone` | Upload/download Rclone, `rclone serve` | Đích `rc` hoặc module `rclone` |
| `java` + `/JDownloader/JDownloader.jar` | Lệnh `/jd*` | Module `jD` |

- **MongoDB** (tuỳ chọn): lưu cấu hình đổi lúc chạy, dữ liệu user, RSS, task dở dang.

> [!WARNING]
> Bot giả định chạy trên Linux kiểu container: copy `.netrc` vào `/root/.netrc`, dùng `/JDownloader/cfg`.
> Lệnh khởi động daemon trong [@startup.py](bot/core/startup.py) là một chuỗi `chmod … && cp .netrc /root/.netrc && … && ./aria-nox-nzb.sh`.
> Chạy dưới user không ghi được `/root` (như user `telebot` của [@install-service.sh](install-service.sh)) → `cp` lỗi → `aria-nox-nzb.sh` không chạy → không có daemon nào.
> **CẦN XÁC NHẬN** trên server thật: nếu đúng, _khởi động daemon riêng_ (chạy [@aria-nox-nzb.sh](aria-nox-nzb.sh) trước bot) hoặc cho user quyền ghi `/root/.netrc`.

## 3. Cài đặt

- **Mục tiêu:** có source + môi trường Pixi chạy được test syntax.

```bash
git clone https://github.com/tansautn/tele-leech-bot.git
cd tele-leech-bot
pixi install
```

```bash
pixi run -e test test-syntax
```

- **Kiểm tra:** `test-syntax` pass toàn bộ (compile-check mọi file `.py`). Chi tiết test: [@03-testing-guide.md](docs/03-testing-guide.md).

<details><summary>Dành cho dev / AI agent — submodule rules</summary>

```bash
git submodule update --init --recursive
```

- Submodule `.agents` chứa rule dùng chung cho AI agent. Bot chạy không cần nó.

</details>

## 4. Cấu hình

### 4.1. Key bắt buộc

| Key | Lấy ở đâu | Ví dụ |
|---|---|---|
| `BOT_TOKEN` | @BotFather | `123456:ABC-...` |
| `OWNER_ID` | User id Telegram của chủ bot | `123456789` |
| `TELEGRAM_API` | my.telegram.org → API_ID | `1234567` |
| `TELEGRAM_HASH` | my.telegram.org → API_HASH | `0123abcd...` |

```bash
cp .env.example .env
```

- Điền 4 key trên vào `.env`.
- Lần chạy đầu bot tự tạo `.runtime_secrets.json` (gitignored, mode 0600): mật khẩu qBittorrent, API key SABnzbd, aria2 `--rpc-secret`, secret ký pin web. Xoá file để đổi toàn bộ ở lần khởi động sau.

> [!IMPORTANT]
> **Thứ tự ưu tiên (thấp → cao):** class `Config` → [@config.py](config.py) → `.env` → env var của process → override `/bsetting` trong MongoDB.
> - **[@config.py](config.py) là nơi lưu default values** cho mọi key — tracked, chỉ gán literal, KHÔNG chứa secret.
> - **`.env`** (gitignored) chứa secret và giá trị riêng của từng deploy. Key bỏ trống hoặc comment = giữ default.
> - Env var thật (systemd / supervisor) thắng `.env`. Chi tiết: [@01-architecture.md §4](docs/01-architecture.md#4-nạp-cấu-hình).

### 4.2. Key tuỳ chọn hay dùng

- **Mọi key hợp lệ** là thuộc tính của class `Config` trong [@config_manager.py](bot/core/config_manager.py); default của từng key nằm trong [@config.py](config.py).

| Key | Mặc định | Ý nghĩa |
|---|---|---|
| `DATABASE_URL` | `""` | MongoDB URI. Có thì `/bsetting`, `/usetting`, RSS được lưu qua restart |
| `AUTHORIZED_CHATS` | `""` | Chat/user được dùng bot, cách nhau bằng dấu cách. Giới hạn topic: `chat_id\|thread_id` |
| `SUDO_USERS` | `""` | User có quyền sudo, cách nhau bằng dấu cách |
| `DEFAULT_UPLOAD` | `rc` | `gd` = Google Drive, giá trị khác = Rclone |
| `GDRIVE_ID` / `RCLONE_PATH` | `""` | Đích mặc định cho mirror |
| `USER_SESSION_STRING` | `""` | Session user (Premium → leech file 4 GB). Tạo bằng `pixi run gen-session-str` |
| `LEECH_DUMP_CHAT` | `""` | Chat nhận file leech |
| `QUEUE_ALL` / `QUEUE_DOWNLOAD` / `QUEUE_UPLOAD` | `0` | Giới hạn task song song (0 = không giới hạn) |
| `PROXY_URL` | `""` | Proxy cho aria2c, qBittorrent, yt-dlp, JDownloader, direct HTTP. Không áp dụng Telegram, GDrive, Rclone, SABnzbd |
| `TG_PROXY` | `{}` | Proxy riêng cho Telegram client (dict Pyrogram) |
| `BASE_URL` / `BASE_URL_PORT` | `""` / `80` | Bật web chọn file torrent (FastAPI + Gunicorn) |
| `CMD_SUFFIX` | `""` | Hậu tố lệnh, để chạy nhiều bot chung một group |

### 4.3. Bật / tắt engine — `ENABLED_MODULES`

| Giá trị | Engine | Mặc định |
|---|---|---|
| `aria2c` | aria2c (direct, torrent) | Bật |
| `tgLeech` | Upload Telegram | Luôn bật (tự thêm vào) |
| `ytDlp` | yt-dlp | Bật — hiện không có code nào kiểm tra giá trị này |
| `qBit` | qBittorrent + torrent search | Tắt |
| `nZB` | SABnzbd | Tắt |
| `jD` | JDownloader | Tắt |
| `rclone` | `rclone serve` | Tắt |

```bash
ENABLED_MODULES="aria2c tgLeech ytDlp qBit rclone" pixi run bot
```

> [!NOTE]
> `ENABLED_MODULES` đọc từ `.env` hoặc env var lúc import [@bot/\_\_init\_\_.py](bot/__init__.py) — đặt trong `config.py` KHÔNG có tác dụng.

## 5. Chạy bot

| Cách | Lệnh | Log |
|---|---|---|
| **Foreground (dev)** | `pixi run bot` | stdout + `log.txt` |
| **Script** | `./run.sh` | `log-<yyyy-mm-dd>.log` |
| **systemd** | `sudo ./install-service.sh` | `/home/telebot/logs/teleleech.log` |
| **Supervisor** | copy [@supervisor.conf](supervisor.conf), sửa `directory` / `user` | `/home/web/logs/telebot_stdout.log` |

- **Kiểm tra:** log có dòng `Bot Started! @<bot_username>`, gửi `/start` cho bot thấy phản hồi.

<details><summary>Chi tiết install-service.sh</summary>

- Tạo user hệ thống `telebot` (group `www-data`), cài Pixi cho user đó, chạy `pixi install`.
- Ghi `/etc/systemd/system/teleleech.service` với `ExecStart=<pixi> run bot`, `Restart=always`, `KillSignal=SIGINT`.
- Quản lý: `systemctl status teleleech`, `journalctl -u teleleech -f`.

</details>

## 6. Sử dụng

### 6.1. Phân quyền

| Cấp | Ai | Được làm |
|---|---|---|
| **Owner** | `OWNER_ID` | Mọi lệnh, gồm `/shell`, `/exec`, `/aexec`, `/addsudo` |
| **Sudo** | `SUDO_USERS` + `/addsudo` | Cấu hình bot `/bsetting`, `/auth`, `/restart`, `/log`, `/users` |
| **Authorized** | `AUTHORIZED_CHATS` + `/auth` | Mirror, leech, status, huỷ task của mình, `/usetting` |

> [!WARNING]
> **Chỉ authorize người tin cậy.** Authorized user điều khiển được tải gì về server, gửi file đi đâu (Rclone/GDrive của họ qua `/usetting`) và tiêu tài nguyên máy.
> Input dạng dict/list (`-opt`, `-ff [...]`, `/usetting`) được parse bằng `safe_literal()` — không thực thi code. Chỉ `/exec`, `/aexec`, `/shell` (owner) chạy code.

| Bảo vệ | Hành vi |
|---|---|
| **Link** | Mọi link đi qua URL guard trước: link trỏ về `localhost`, IP nội bộ / private, hoặc scheme lạ bị từ chối ngay, bot mention user kèm lý do |
| **Option `-opt` (yt-dlp), `-rcf` (rclone)** | Chỉ nhận option mà bản yt-dlp / rclone đang cài export, trừ nhóm chạy lệnh hoặc đọc/ghi file tuỳ ý (`netrc_cmd`, `outtmpl`, `--password-command`, `--log-file`…). Option khác → từ chối cả task |
| **Rclone config của user** | Không được có remote `local` hay alias / union trỏ vào đường dẫn trên server (super user được miễn) |
| **Link Telegram** | Chỉ đọc message trong chat có ở `AUTHORIZED_CHATS` |
| **Daemon local** | aria2c, qBittorrent, SABnzbd chỉ nghe `127.0.0.1`, mật khẩu / API key / secret sinh ngẫu nhiên ở lần chạy đầu |

- Chi tiết: [@01-architecture.md §7.1](docs/01-architecture.md#71-lớp-bảo-vệ-input).

### 6.2. Lệnh

- Mỗi lệnh dài có alias ngắn (`/mirror` = `/m`). `/help` trong bot liệt kê đầy đủ kèm giải thích từng cờ.

| Nhóm | Lệnh | Việc |
|---|---|---|
| **Mirror** (upload lên Drive/Rclone) | `/mirror` `/qbmirror` `/jdmirror` `/nzbmirror` `/ytdl` | Tải bằng aria2c / qBittorrent / JDownloader / SABnzbd / yt-dlp |
| **Leech** (upload lên Telegram) | `/leech` `/qbleech` `/jdleech` `/nzbleech` `/ytdlleech` | Như trên, đích là Telegram |
| **Task** | `/status` `/cancel` `/cancelall` `/forcestart` `/sel` | Theo dõi, huỷ, bỏ qua queue, chọn file |
| **Google Drive** | `/clone` `/count` `/del` `/list` | Copy, đếm, xoá, tìm |
| **Tìm kiếm / RSS** | `/search` `/nzbsearch` `/rss` | Torrent, NZB, feed tự động |
| **Cài đặt** | `/usetting` (user) `/bsetting` (sudo) | Thumbnail, Rclone config, token GDrive, split size… |
| **Quản trị** | `/auth` `/unauth` `/addsudo` `/rmsudo` `/users` `/restart` `/log` `/stats` `/ping` | — |
| **Owner** | `/shell` `/exec` `/aexec` `/clearlocals` | Chạy lệnh shell / Python |

### 6.3. Cờ hay dùng

| Cờ | Việc | Ví dụ |
|---|---|---|
| `-n` | Đặt tên mới | `/m <link> -n Movie.mkv` |
| `-up` | Đích upload: `gd`, `rc`, `gdl`/`rcl` (chọn qua menu), GDrive id, Rclone path | `/m <link> -up remote:folder` |
| `-e` / `-z` | Giải nén / nén zip (kèm mật khẩu) | `/l <link> -z pass123` |
| `-s` | Chọn file trước khi tải (torrent, JD, NZB) | `/qm <magnet> -s` |
| `-d` | Seed torrent `ratio:time` (time tính bằng phút) | `/qm <magnet> -d 0.7:10` |
| `-i` / `-b` / `-m` | Nhiều link liên tiếp / bulk / gom chung thư mục | `/m -i 3 -m Album` (reply link đầu) |
| `-sp` / `-doc` / `-med` | Kích thước chia / leech dạng document / media | `/l <link> -doc` |
| `-f` `-fd` `-fu` | Bỏ qua queue (cả hai / tải / upload) | `/m <link> -f` |
| `-px` | Tắt proxy cho task này, hoặc dùng proxy khác | `/m <link> -px socks5://host:1080` |

## 7. Tài liệu khác

| Tài liệu | Dành cho | Trả lời câu hỏi |
|---|---|---|
| [@01-architecture.md](docs/01-architecture.md) | Dev | Bot gồm những gì, task chạy qua đâu, config nạp thế nào? |
| [@02-pixi-guide.md](docs/02-pixi-guide.md) | Dev / vận hành | Môi trường, task, thêm dependency? |
| [@03-testing-guide.md](docs/03-testing-guide.md) | Dev | Chạy và viết test thế nào? |
| [@CLAUDE.md](CLAUDE.md) | AI agent | Convention, lệnh, quy trình làm việc |
| `docs/agent-plans/` | Dev | Plan doc-first của từng thay đổi |

## 8. Khắc phục sự cố

<details><summary><code>ValueError: BOT_TOKEN variable is missing!</code></summary>

- **Nguyên nhân:** `.env` thiếu key hoặc nằm sai thư mục. Bot đọc `.env` ở repo root (cạnh `config.py`).
- **Sửa:** kiểm tra `.env` ở repo root, đủ 4 key ở [§4.1](#41-key-bắt-buộc).

</details>

<details><summary>Đổi <code>.env</code> nhưng bot vẫn dùng giá trị cũ</summary>

- **Nguyên nhân 1:** cùng key được set bằng env var thật (systemd / supervisor) — env var thắng `.env`.
- **Nguyên nhân 2:** giá trị trống (`KEY=""`) = unset, không xoá được default khác rỗng trong `config.py`.
- **Sửa:** kiểm tra `systemctl show teleleech -p Environment`, hoặc sửa default trong `config.py`.

</details>

<details><summary>Lệnh <code>/qbmirror</code>, <code>/jdmirror</code>, <code>/nzbmirror</code> báo lỗi <code>NoneType</code></summary>

- **Nguyên nhân:** engine tương ứng chưa bật. Lệnh luôn được đăng ký nhưng client chỉ khởi tạo khi module có trong `ENABLED_MODULES`.
- **Sửa:** thêm `qBit` / `jD` / `nZB` vào `ENABLED_MODULES` (env var thật) rồi khởi động lại.

</details>

<details><summary>Leech file > 2 GB bị chia nhỏ</summary>

- **Nguyên nhân:** bot account giới hạn 2 GB. Chỉ khi `USER_SESSION_STRING` là tài khoản Premium thì giới hạn lên 4 GB.
- **Sửa:** thêm session Premium và bật `USER_TRANSMISSION`.

</details>

<details><summary>Bot trả lời <code>Link rejected: …</code></summary>

- **Nguyên nhân:** link trỏ về máy chủ bot / mạng nội bộ, host không resolve được, hoặc scheme không hỗ trợ.
- **Sửa:** dùng link công khai. Link nội bộ không được hỗ trợ có chủ đích (chống SSRF).

</details>

<details><summary>Bot báo <code>yt-dlp options not allowed</code> / <code>Rclone flags not allowed</code></summary>

- **Nguyên nhân:** option không có trong bản đang cài, hoặc thuộc nhóm bị chặn (chạy lệnh, đọc/ghi file tuỳ ý, proxy).
- **Sửa:** bỏ option đó. Proxy dùng cờ `-px`. Danh sách nhóm bị chặn: [@option_guard.py](bot/helper/ext_utils/option_guard.py).

</details>

<details><summary>Link <code>t.me/…</code> báo <code>not in AUTHORIZED_CHATS</code></summary>

- **Nguyên nhân:** bot chỉ đọc message từ chat có trong `AUTHORIZED_CHATS`.
- **Sửa:** thêm chat id vào `AUTHORIZED_CHATS` trong `.env` rồi restart.

</details>

<details><summary>Cập nhật code bot</summary>

- Bot KHÔNG tự update và không thao tác git. Chạy `git pull` rồi restart service.

</details>

## 9. Điểm cần xử lý

| Marker | Vấn đề | Chi tiết |
|---|---|---|
| **CẦN XÁC NHẬN** | Chạy non-root có thể không khởi động daemon | [§2](#2-điều-kiện-tiên-quyết) |

- Tài liệu cũ lệch code: [@code-doc-missmatch.md](docs/need-reviews/code-doc-missmatch.md).

## 10. License

- GPL-3.0 — xem [@LICENSE](LICENSE).
