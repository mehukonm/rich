# ==============================================================================
# autoplay.py - /autoplay, /aplay  (Hindi/Shivi bot wala settings panel)
# ==============================================================================
# /autoplay            : panel (Enable / Disable / Close)
# /autoplay on|off     : seedha chalu / band (sirf admins)
# ==============================================================================

from pyrogram import filters, types

from IstkharMusic import app, db
from IstkharMusic.helpers import buttons, is_admin


def _text(chat: types.Chat, status: bool) -> str:
    status_text = "🟢 ᴇɴᴀʙʟᴇ" if status else "🔴 ᴅɪsᴀʙʟᴇ"
    return (
        "❖ **ᴀᴜᴛᴏ ᴘʟᴀʏ sᴇᴛᴛɪɴɢ ᴘᴀɴᴇʟ**\n\n"
        f"🌼 **ɪᴅ :** `{chat.id}`\n"
        f"🍂 **sᴛᴀᴛᴜs :** {status_text}\n"
        f"🏖 **ɢʀᴏᴜᴘ :** **{chat.title or 'Unknown'}**\n\n"
        "▣ **ᴛᴀᴘ ᴛᴏ ᴍᴀɴᴀɢᴇ**\n"
        "**ᴄʜᴀɴɢᴇ ᴀᴜᴛᴏᴘʟᴀʏ sᴇᴛᴛɪɴɢ.**"
    )


def _markup(chat_id: int) -> types.InlineKeyboardMarkup:
    style = buttons._rand_style()
    return types.InlineKeyboardMarkup(
        [
            [
                buttons.cb("🟢 ᴇɴᴀʙʟᴇ", style, callback_data=f"autoplay_enable:{chat_id}"),
                buttons.cb("🔴 ᴅɪsᴀʙʟᴇ", style, callback_data=f"autoplay_disable:{chat_id}"),
            ],
            [buttons.cb("⌯ ᴄʟᴏsᴇ ⌯", style, callback_data=f"autoplay_close:{chat_id}")],
        ]
    )


@app.on_message(filters.command(["autoplay", "aplay"]) & filters.group & ~app.bl_users)
async def autoplay_cmd(_, m: types.Message):
    chat_id = m.chat.id

    if len(m.command) > 1:
        if not m.from_user or not await is_admin(chat_id, m.from_user.id):
            return await m.reply_text("❌ **sɪʀꜰ ᴀᴅᴍɪɴs ʜɪ ᴀᴜᴛᴏᴘʟᴀʏ ᴍᴀɴᴀɢᴇ ᴋᴀʀ sᴀᴋᴛᴇ ʜᴀɪɴ.**")
        mode = m.command[1].lower()
        if mode in ("on", "enable"):
            await db.set_autoplay(chat_id, True)
            return await m.reply_text("🟢 **ᴀᴜᴛᴏᴘʟᴀʏ ᴇɴᴀʙʟᴇᴅ sᴜᴄᴄᴇssꜰᴜʟʟʏ.**")
        if mode in ("off", "disable"):
            await db.set_autoplay(chat_id, False)
            return await m.reply_text("🔴 **ᴀᴜᴛᴏᴘʟᴀʏ ᴅɪsᴀʙʟᴇᴅ sᴜᴄᴄᴇssꜰᴜʟʟʏ.**")
        return await m.reply_text(
            "❖ **ᴜsᴀɢᴇ**\n\n"
            "➤ `/autoplay` — **ᴏᴘᴇɴ sᴇᴛᴛɪɴɢs**\n"
            "➤ `/autoplay on` — **ᴇɴᴀʙʟᴇ**\n"
            "➤ `/autoplay off` — **ᴅɪsᴀʙʟᴇ**"
        )

    status = await db.get_autoplay(chat_id)
    await m.reply_text(_text(m.chat, status), reply_markup=_markup(chat_id))


@app.on_callback_query(filters.regex(r"^autoplay_(enable|disable):(-?\d+)$") & ~app.bl_users)
async def autoplay_toggle_cb(_, q: types.CallbackQuery):
    action = q.matches[0].group(1)
    chat_id = int(q.matches[0].group(2))

    if not q.message:
        return await q.answer("❌ ᴍᴇssᴀɢᴇ ɴᴏᴛ ꜰᴏᴜɴᴅ.", show_alert=True)
    if q.message.chat.id != chat_id:
        return await q.answer("❌ ᴛʜɪs ʙᴜᴛᴛᴏɴ ɪs ɴᴏᴛ ꜰᴏʀ ᴛʜɪs ᴄʜᴀᴛ.", show_alert=True)
    if not await is_admin(chat_id, q.from_user.id):
        return await q.answer("❌ ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ ᴄʜᴀɴɢᴇ ᴀᴜᴛᴏᴘʟᴀʏ.", show_alert=True)

    status = action == "enable"
    await db.set_autoplay(chat_id, status)
    await q.answer("🟢 ᴀᴜᴛᴏᴘʟᴀʏ ᴇɴᴀʙʟᴇᴅ" if status else "🔴 ᴀᴜᴛᴏᴘʟᴀʏ ᴅɪsᴀʙʟᴇᴅ")
    try:
        await q.message.edit_text(_text(q.message.chat, status), reply_markup=_markup(chat_id))
    except Exception:
        pass


@app.on_callback_query(filters.regex(r"^autoplay_close:(-?\d+)$") & ~app.bl_users)
async def autoplay_close_cb(_, q: types.CallbackQuery):
    chat_id = int(q.matches[0].group(1))
    if not q.message:
        return
    if q.message.chat.id != chat_id:
        return await q.answer("❌ ᴛʜɪs ʙᴜᴛᴛᴏɴ ɪs ɴᴏᴛ ꜰᴏʀ ᴛʜɪs ᴄʜᴀᴛ.", show_alert=True)
    try:
        await q.message.delete()
    except Exception:
        await q.answer("❌ ɪ ᴄᴀɴ'ᴛ ᴄʟᴏsᴇ ᴛʜɪs ᴘᴀɴᴇʟ.", show_alert=True)
