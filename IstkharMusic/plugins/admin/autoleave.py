# ==============================================================================
# autoleave.py - Auto-Leave
# ==============================================================================
# Sudo command to toggle the auto-leave feature on or off. 
# If on, the assistant drops out of VC after 20 minutes of inactivity.
# ==============================================================================

from pyrogram import filters
from pyrogram.types import Message

from IstkharMusic import app, db


@app.on_message(
    filters.command(["autoleave"])
    & filters.group
    & ~app.bl_users
)
async def autoleave_command(_, m: Message) -> None:
    try:
        await m.delete()  # command message pehle delete
    except Exception:
        pass

    # Check if user is sudo user
    if not m.from_user or m.from_user.id not in app.sudoers:
        return await m.reply_text(
            "❌ Oɴʟʏ sᴜᴅᴏ ᴜsᴇʀs ᴄᴀɴ ᴜsᴇ ᴛʜɪs ᴄᴏᴍᴍᴀɴᴅ."
        )
    
    # Check if subcommand is provided
    if len(m.command) < 2:
        current_status = await db.get_autoleave(m.chat.id)
        status_text = "Enabled" if current_status else "Disabled"
        return await m.reply_text(
            f"<blockquote>🔧 Aᴜᴛᴏ ʟᴇᴀᴠᴇ sᴛᴀᴛᴜs: {status_text}</blockquote>\n\n"
            "<blockquote><b>Usage:</b>\n"
            "• `/autoleave enable` - Enable auto leave\n"
            "• `/autoleave disable` - Disable auto leave</blockquote>\n\n"
            "<blockquote><i>When enabled, assistant will leave voice chat after 20 minutes "
            "If no users are listening.</i></blockquote>"
        )
    
    subcommand = m.command[1].lower()
    
    if subcommand in ("enable", "on"):
        await db.set_autoleave(m.chat.id, True)
        await m.reply_text(
            "✅ <blockquote>Aᴜᴛᴏ ʟᴇᴀᴠᴇ ᴇɴᴀʙʟᴇᴅ!</blockquote>\n\n"
            "<blockquote>Assɪsᴛᴀɴᴛ ᴡɪʟʟ ʟᴇᴀᴠᴇ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ ᴀꜰᴛᴇʀ <b>20 ᴍɪɴᴜᴛᴇs</b> "
            "Iꜰ ɴᴏ ᴜsᴇʀs ᴀʀᴇ ʟɪsᴛᴇɴɪɴɢ.</blockquote>"
        )
    elif subcommand in ("disable", "off"):
        await db.set_autoleave(m.chat.id, False)
        await m.reply_text(
            "✅ <blockquote>Aᴜᴛᴏ ʟᴇᴀᴠᴇ ᴅɪsᴀʙʟᴇᴅ!</blockquote>\n\n"
            "<blockquote>Assɪsᴛᴀɴᴛ ᴡɪʟʟ sᴛᴀʏ ɪɴ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ ᴇᴠᴇɴ ᴡʜᴇɴ ɴᴏ ᴏɴᴇ ɪs ʟɪsᴛᴇɴɪɴɢ.</blockquote>"
        )
    else:
        await m.reply_text(
            "❌ <blockquote>Iɴᴠᴀʟɪᴅ sᴜʙᴄᴏᴍᴍᴀɴᴅ!</blockquote>\n\n"
            "<blockquote><b>Usᴀɢᴇ:</b>\n"
            "• `/autoleave enable`\n"
            "• `/autoleave disable`</blockquote>"
        )
