# 20261203 — Telegram Topic (thread_id) reply: verification (no code change)

> Status: Verified — **no code change required**
> Decision (owner): *"Để nguyên, chỉ làm ipdbv2"*.

## 1. Requirement

Khi incoming update đến từ 1 forum **Topic**, reply của bot phải nằm **cùng topic** đó.

## 2. Finding — kurigram đã xử lý sẵn

Mọi reply của bot trong repo này đi qua `bot/helper/telegram_helper/message_utils.py`:
`send_message` → `message.reply(...)`, `send_rich_message` → `message.reply_rich(...)`,
`send_file` → `message.reply_document(...)`. Tất cả `Message.reply*()` của kurigram đều
**tự động điền** `message_thread_id` từ chính message gốc.

Xác minh trên wheel `kurigram-2.2.25` (bản trong `pixi.lock`), file
`pyrogram/types/messages_and_media/message.py`:

- `reply()` / `reply_text` (`reply_text = reply`):
  ```python
  if message_thread_id is None:
      message_thread_id = self.message_thread_id       # ~line 5121-5122
  return await self._client.send_message(..., message_thread_id=message_thread_id,
                                         reply_parameters=ReplyParameters(message_id=self.id), ...)
  ```
- `reply_document`, `reply_animation`, `reply_audio`, ... : cùng pattern `message_thread_id = self.message_thread_id`.
- `reply_rich()` (`~line 9170`): `message_thread_id=self.message_thread_id` truyền thẳng.
- Parser set thread **chỉ** cho forum topic (`~line 2227-2235`):
  ```python
  if message.reply_to.forum_topic:
      parsed_message.topic_message = True
      parsed_message.message_thread_id = (reply_to_top_id or reply_to_msg_id or 1)
  ```
  Chat không-forum ⇒ `message_thread_id = None` ⇒ `reply*()` truyền `None` ⇒ không lỗi.

⇒ Lệnh gõ trong topic nào thì status message, completion message, error message... của bot
đều nằm đúng topic đó. **Không cần sửa gì** cho scope "reply cùng topic".

## 3. Ngoài phạm vi (không đụng lần này)

- `bot/modules/restart.py:43` — restart notification gửi qua `TgClient.bot.send_message(chat_id=...)`
  dựng lại từ `.restartmsg` (chỉ lưu `chat_id, msg_id`, không có thread). Đây không phải reply tới
  incoming update nên ngoài scope.
- `send_status_message` key `status_dict` theo `chat.id` (`user_id or msg.chat.id`): 2 topic cùng 1 chat
  dùng chung 1 status message — hạn chế multi-topic, thuộc "full topic support" cho lần sau.
- Upload-dump theo topic đã có cơ chế riêng qua `up_dest` → `chat_thread_id` (`bot/helper/common.py:376`,
  `telegram_uploader.py`).

## 4. Companion

Repo `telebot-ipdbv2`: `docs/agent-plans/20261203_telegram-topic-threadid-reply-support.md`.
