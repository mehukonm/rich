# ==============================================================================
# channelplay.py - /channelplay
# ==============================================================================
# /channelplay [channel username ya id] : channel ko is group se connect karo
# /channelplay disable                  : connection hatao
# Connect hone ke baad group me /cplay, /cvplay, /cplayforce, /cvplayforce se
# gaana channel ke voice chat me chalta hai.
# ==============================================================================

from pyrogram import enums, filters, types

from IstkharMusic import app, db, lang
from IstkharMusic.helpers import admin_check


@app.on_message(filters.command(["channelplay"]) & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def _channelplay(_, m: types.Message):
    try:
        await m.delete()  # command message pehle delete
    except Exception:
        pass

    group_id = m.chat.id
    if len(m.command) < 2:
        current = await db.get_cplay(group_id)
        status = f"<code>{current}</code>" if current else "not connected"
        return await m.reply_text(
            f"<blockquote><b>Cʜᴀɴɴᴇʟ ᴘʟᴀʏ:</b> {status}\n\n"
            f"<code>/channelplay [channel username or id]</code> - ᴄᴏɴɴᴇᴄᴛ\n"
            f"<code>/channelplay disable</code> - ᴅɪsᴄᴏɴɴᴇᴄᴛ</blockquote>"
        )

    arg = m.command[1].strip()

    if arg.lower() in ("disable", "off", "none"):
        await db.set_cplay(group_id, None)
        return await m.reply_text("<blockquote>Cʜᴀɴɴᴇʟ ᴘʟᴀʏ ᴅɪsᴀʙʟᴇᴅ ꜰᴏʀ ᴛʜɪs ɢʀᴏᴜᴘ.</blockquote>")

    try:
        target = arg if not arg.lstrip("-").isdigit() else int(arg)
        chat = await app.get_chat(target)
    except Exception:
        return await m.reply_text(
            "<blockquote>I ᴄᴀɴ'ᴛ ꜰɪɴᴅ ᴛʜᴀᴛ ᴄʜᴀɴɴᴇʟ. Aᴅᴅ ᴍᴇ ᴀs ᴀɴ ᴀᴅᴍɪɴ ᴛʜᴇʀᴇ ᴀɴᴅ ᴛʀʏ ᴀɢᴀɪɴ.</blockquote>"
        )

    if chat.type != enums.ChatType.CHANNEL:
        return await m.reply_text("<blockquote>Tʜᴀᴛ ᴄʜᴀᴛ ɪs ɴᴏᴛ ᴀ ᴄʜᴀɴɴᴇʟ.</blockquote>")

    # banda khud us channel ka admin/owner hona chahiye (sudo ko chhoot)
    if m.from_user.id not in app.sudoers:
        try:
            member = await app.get_chat_member(chat.id, m.from_user.id)
            if member.status not in (
                enums.ChatMemberStatus.OWNER, enums.ChatMemberStatus.ADMINISTRATOR
            ):
                raise PermissionError
        except Exception:
            return await m.reply_text(
                "<blockquote>Yᴏᴜ ᴍᴜsᴛ ʙᴇ ᴀɴ ᴀᴅᴍɪɴ ᴏꜰ ᴛʜᴀᴛ ᴄʜᴀɴɴᴇʟ ᴛᴏ ᴄᴏɴɴᴇᴄᴛ ɪᴛ.</blockquote>"
            )

    await db.set_cplay(group_id, chat.id)
    await m.reply_text(
        f"<blockquote>Cᴏɴɴᴇᴄᴛᴇᴅ ᴛᴏ <b>{chat.title}</b>.\n"
        f"Nᴏᴡ ᴜsᴇ /cplay ᴏʀ /cvplay ɪɴ ᴛʜɪs ɢʀᴏᴜᴘ ᴛᴏ sᴛʀᴇᴀᴍ ɪɴ ᴛʜᴇ ᴄʜᴀɴɴᴇʟ's ᴠᴏɪᴄᴇ ᴄʜᴀᴛ.</blockquote>"
    )
