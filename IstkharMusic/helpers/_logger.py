# ==============================================================================
# _logger.py - LOG GROUP logger (Hindi/Shivi bot wala)
# ==============================================================================
# /logger on  -> har play / autoplay ka log LOG_GROUP_ID me jata hai.
#   play_logs(message, streamtype)           : user ke /play ka log
#   track_logs(chat_id, title, vidid, src)   : autoplay se chale gaane ka log
# ==============================================================================

import html

from pyrogram.enums import ChatMemberStatus, ChatMembersFilter, ParseMode

from IstkharMusic import app, db


async def _enabled() -> bool:
    try:
        return bool(await db.get_logger())
    except Exception:
        return False


async def get_group_extra(chat_id):
    """Group ke members count aur owner ka log block."""
    count = "Unknown"
    owner_name = "Unknown"

    try:
        count = await app.get_chat_members_count(chat_id)
    except Exception:
        pass

    try:
        async for adm in app.get_chat_members(
            chat_id, filter=ChatMembersFilter.ADMINISTRATORS
        ):
            if adm.status == ChatMemberStatus.OWNER and adm.user:
                ou = adm.user
                owner_name = html.escape(
                    f"{ou.first_name or ''} {ou.last_name or ''}".strip() or "Unknown"
                )
                break
    except Exception:
        pass

    return (
        f"<b>● ɢʀᴏᴜᴘ ᴍᴇᴍʙᴇʀs ➠</b> {count}\n"
        f"<b>● ᴏᴡɴᴇʀ ɴᴀᴍᴇ ➠</b> {owner_name}\n"
    )


async def play_logs(message, streamtype):
    try:
        if not await _enabled() or not app.logger:
            return

        if message.text:
            parts = message.text.split(None, 1)
            query = parts[1] if len(parts) > 1 else "No Query"
        else:
            query = "No Query"

        chat_id = message.chat.id
        if chat_id == app.logger:
            return

        chat_title = html.escape(message.chat.title or "Private Chat")
        chat_username = f"@{message.chat.username}" if message.chat.username else "None"

        user = message.from_user
        user_id = user.id if user else "Unknown"
        user_mention = user.mention if user else "Unknown"
        user_username = f"@{user.username}" if user and user.username else "None"

        group_extra = await get_group_extra(chat_id)

        text = f"""
<b>❖ {app.mention} ᴘʟᴀʏ ʟᴏɢ</b>

<b>● ᴄʜᴀᴛ ɪᴅ ➠</b> <code>{chat_id}</code>
<b>● ᴄʜᴀᴛ ɴᴀᴍᴇ ➠</b> {chat_title}
<b>● ᴄʜᴀᴛ ᴜsᴇʀɴᴀᴍᴇ ➠</b> {chat_username}
{group_extra}
<b>● ᴜsᴇʀ ɪᴅ ➠</b> <code>{user_id}</code>
<b>● ɴᴀᴍᴇ ➠</b> {user_mention}
<b>● ᴜsᴇʀɴᴀᴍᴇ ➠</b> {user_username}

<b>● ǫᴜᴇʀʏ ➠</b> {html.escape(str(query))}
<b>● sᴛʀᴇᴀᴍᴛʏᴘᴇ ➠</b> {streamtype}"""

        await app.send_message(
            chat_id=app.logger,
            text=text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
    except Exception:
        pass


async def track_logs(chat_id, title, vidid, source, user=None):
    """Autoplay se gaana chalne par LOG GROUP me log. Title YouTube link ke saath clickable."""
    try:
        if not await _enabled() or not app.logger:
            return
        if chat_id == app.logger:
            return

        try:
            chat = await app.get_chat(chat_id)
            chat_title = html.escape(chat.title or "Private Chat")
            chat_username = f"@{chat.username}" if chat.username else "None"
        except Exception:
            chat_title, chat_username = "Unknown", "None"

        group_extra = await get_group_extra(chat_id)

        link = f"https://www.youtube.com/watch?v={vidid}"
        if user:
            user_block = (
                f"<b>● ᴜsᴇʀ ɪᴅ ➠</b> <code>{user.id}</code>\n"
                f"<b>● ɴᴀᴍᴇ ➠</b> {user.mention}\n"
                f"<b>● ᴜsᴇʀɴᴀᴍᴇ ➠</b> "
                f"{'@' + user.username if user.username else 'None'}\n\n"
            )
        else:
            user_block = "<b>● ᴜsᴇʀ ➠</b> ᴀᴜᴛᴏᴘʟᴀʏ (ʙᴏᴛ)\n\n"

        text = (
            f"<b>❖ {app.mention} ᴘʟᴀʏ ʟᴏɢ</b>\n\n"
            f"<b>● ᴄʜᴀᴛ ɪᴅ ➠</b> <code>{chat_id}</code>\n"
            f"<b>● ᴄʜᴀᴛ ɴᴀᴍᴇ ➠</b> {chat_title}\n"
            f"<b>● ᴄʜᴀᴛ ᴜsᴇʀɴᴀᴍᴇ ➠</b> {chat_username}\n"
            f"{group_extra}\n"
            f"{user_block}"
            f"<b>● ᴛɪᴛʟᴇ ➠</b> <a href=\"{link}\">{html.escape(title or 'Unknown')}</a>\n"
            f"<b>● sᴛʀᴇᴀᴍᴛʏᴘᴇ ➠</b> {source}"
        )
        await app.send_message(
            chat_id=app.logger,
            text=text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
    except Exception:
        pass
