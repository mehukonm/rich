# ==============================================================================
# assistant_join.py - /assistant
# ==============================================================================
# /assistant         : is chat ko kaunsa assistant serve kar raha hai
# /assistant change  : dusre assistant par switch (sirf admins, jab kuch play na ho raha ho)
# /assistantjoin     : is group ka assistant group me join ho jaye
# /assistantleave    : is group ka assistant group chhod de
# Teeno sirf group ke owner/admins (aur bot ke owner/sudo). Auth users NAHI.
# ==============================================================================

import asyncio

from pyrogram import enums, errors, filters, types

from IstkharMusic import app, db, lang, userbot
from IstkharMusic.helpers import admin_check


def _label(client) -> str:
    name = getattr(client, "name", "Assistant")
    uname = getattr(client, "username", None)
    return f"{name} (@{uname})" if uname else name


@app.on_message(filters.command(["assistant"]) & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def _assistant(_, m: types.Message):
    try:
        await m.delete()  # command message pehle delete
    except Exception:
        pass

    if not userbot.clients:
        return await m.reply_text("<blockquote>Nᴏ ᴀssɪsᴛᴀɴᴛ ɪs ʀᴜɴɴɪɴɢ.</blockquote>")

    chat_id = m.chat.id
    sub = m.command[1].lower() if len(m.command) > 1 else ""

    if sub == "change":
        if len(userbot.clients) < 2:
            return await m.reply_text(
                "<blockquote>Oɴʟʏ ᴏɴᴇ ᴀssɪsᴛᴀɴᴛ ɪs ᴄᴏɴꜰɪɢᴜʀᴇᴅ. Aᴅᴅ STRING_SESSION2 ᴛᴏ sᴡɪᴛᴄʜ.</blockquote>"
            )
        if await db.get_call(chat_id):
            return await m.reply_text(
                "<blockquote>Sᴛᴏᴘ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ sᴛʀᴇᴀᴍ ꜰɪʀsᴛ, ᴛʜᴇɴ ᴄʜᴀɴɢᴇ ᴛʜᴇ ᴀssɪsᴛᴀɴᴛ.</blockquote>"
            )
        old = await db.get_client(chat_id)
        for _ in range(10):
            await db.set_assistant(chat_id)
            if await db.get_client(chat_id) is not old:
                break
        new = await db.get_client(chat_id)
        return await m.reply_text(
            f"<blockquote>Assɪsᴛᴀɴᴛ ᴄʜᴀɴɢᴇᴅ ᴛᴏ {_label(new)}.</blockquote>"
        )

    current = await db.get_client(chat_id)
    await m.reply_text(
        f"<blockquote><b>Assɪsᴛᴀɴᴛ ᴏꜰ ᴛʜɪs ᴄʜᴀᴛ:</b> {_label(current)}\n"
        f"Usᴇ <code>/assistant change</code> ᴛᴏ sᴡɪᴛᴄʜ (ᴀᴅᴍɪɴs ᴏɴʟʏ).</blockquote>"
    )


BOT_ADMIN_NEEDED = (
    "<blockquote><b>🔐 I need admin rights here.</b>\n"
    "Please make me admin with <b>Invite Users via Link</b> and <b>Ban Users</b>, then try again.</blockquote>"
)


async def _del(m: types.Message) -> None:
    try:
        await m.delete()  # command message pehle delete
    except Exception:
        pass


@app.on_message(filters.command(["assistantjoin"]) & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def _assistant_join(_, m: types.Message):
    await _del(m)
    if not userbot.clients:
        return await m.reply_text("<blockquote>Nᴏ ᴀssɪsᴛᴀɴᴛ ɪs ʀᴜɴɴɪɴɢ.</blockquote>")

    chat_id = m.chat.id
    client = await db.get_client(chat_id)
    who = _label(client)

    # pehle se group me hai? ban hai to unban
    try:
        member = await app.get_chat_member(chat_id, client.id)
        if member.status in (enums.ChatMemberStatus.BANNED, enums.ChatMemberStatus.RESTRICTED):
            try:
                await app.unban_chat_member(chat_id, client.id)
            except errors.ChatAdminRequired:
                return await m.reply_text(BOT_ADMIN_NEEDED)
        else:
            return await m.reply_text(f"<blockquote>✅ {who} ɪs ᴀʟʀᴇᴀᴅʏ ɪɴ ᴛʜɪs ɢʀᴏᴜᴘ.</blockquote>")
    except errors.UserNotParticipant:
        pass
    except errors.ChatAdminRequired:
        return await m.reply_text(BOT_ADMIN_NEEDED)
    except Exception:
        pass

    # invite link: public group ka username, warna bot link banata hai
    try:
        if m.chat.username:
            link = m.chat.username
        else:
            link = (await app.get_chat(chat_id)).invite_link or await app.export_chat_invite_link(chat_id)
    except errors.ChatAdminRequired:
        return await m.reply_text(BOT_ADMIN_NEEDED)
    except Exception as ex:
        return await m.reply_text(f"<blockquote>❌ Cᴏᴜʟᴅ ɴᴏᴛ ɢᴇᴛ ᴀɴ ɪɴᴠɪᴛᴇ ʟɪɴᴋ: {type(ex).__name__}</blockquote>")

    sent = await m.reply_text(f"<blockquote>⏳ Aᴅᴅɪɴɢ {who} ᴛᴏ ᴛʜɪs ɢʀᴏᴜᴘ...</blockquote>")
    try:
        await client.join_chat(link)
    except errors.UserAlreadyParticipant:
        pass
    except errors.InviteRequestSent:
        # group me "approve new members" on hai -> bot khud approve kare
        try:
            await app.approve_chat_join_request(chat_id, client.id)
        except errors.ChatAdminRequired:
            return await sent.edit_text(BOT_ADMIN_NEEDED)
        except Exception as ex:
            return await sent.edit_text(f"<blockquote>❌ Jᴏɪɴ ʀᴇǫᴜᴇsᴛ ᴄᴏᴜʟᴅ ɴᴏᴛ ʙᴇ ᴀᴘᴘʀᴏᴠᴇᴅ: {type(ex).__name__}</blockquote>")
    except errors.ChatAdminRequired:
        return await sent.edit_text(BOT_ADMIN_NEEDED)
    except errors.FloodWait as fw:
        return await sent.edit_text(f"<blockquote>⏳ Tᴇʟᴇɢʀᴀᴍ ʟɪᴍɪᴛ ʜɪᴛ. Tʀʏ ᴀɢᴀɪɴ ᴀꜰᴛᴇʀ {fw.value} sᴇᴄᴏɴᴅs.</blockquote>")
    except Exception as ex:
        return await sent.edit_text(f"<blockquote>❌ Assɪsᴛᴀɴᴛ ᴄᴏᴜʟᴅ ɴᴏᴛ ᴊᴏɪɴ: {type(ex).__name__}</blockquote>")

    try:
        await client.resolve_peer(chat_id)
    except Exception:
        pass
    await sent.edit_text(f"<blockquote>✅ {who} ᴊᴏɪɴᴇᴅ ᴛʜɪs ɢʀᴏᴜᴘ.</blockquote>")


@app.on_message(filters.command(["assistantleave"]) & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def _assistant_leave(_, m: types.Message):
    await _del(m)
    if not userbot.clients:
        return await m.reply_text("<blockquote>Nᴏ ᴀssɪsᴛᴀɴᴛ ɪs ʀᴜɴɴɪɴɢ.</blockquote>")

    chat_id = m.chat.id
    if await db.get_call(chat_id):
        return await m.reply_text(
            "<blockquote>A sᴏɴɢ ɪs ᴘʟᴀʏɪɴɢ. Sᴛᴏᴘ ɪᴛ ꜰɪʀsᴛ ᴡɪᴛʜ /stop, ᴛʜᴇɴ ᴜsᴇ /assistantleave.</blockquote>"
        )

    client = await db.get_client(chat_id)
    who = _label(client)
    try:
        await client.leave_chat(chat_id)
    except errors.UserNotParticipant:
        return await m.reply_text(f"<blockquote>{who} ɪs ɴᴏᴛ ɪɴ ᴛʜɪs ɢʀᴏᴜᴘ.</blockquote>")
    except Exception as ex:
        return await m.reply_text(f"<blockquote>❌ Assɪsᴛᴀɴᴛ ᴄᴏᴜʟᴅ ɴᴏᴛ ʟᴇᴀᴠᴇ: {type(ex).__name__}</blockquote>")
    await m.reply_text(
        f"<blockquote>👋 {who} ʟᴇꜰᴛ ᴛʜɪs ɢʀᴏᴜᴘ.\nIᴛ ᴡɪʟʟ ᴊᴏɪɴ ᴀɢᴀɪɴ ᴀᴜᴛᴏᴍᴀᴛɪᴄᴀʟʟʏ ᴡʜᴇɴ sᴏᴍᴇᴏɴᴇ ᴜsᴇs /play.</blockquote>"
    )
