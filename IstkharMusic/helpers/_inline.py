from pyrogram import types

from IstkharMusic import app, config, db, lang
from IstkharMusic.helpers._helpui import INDEX_PAGES, SECTION_PAGE


class Inline:
    def __init__(self):
        self.ikm = types.InlineKeyboardMarkup
        self.ikb = types.InlineKeyboardButton

    def gb(self, **kw) -> types.InlineKeyboardButton:
        """Normal button (koi color nahi)."""
        return self.ikb(**kw)

    def progress_bar(self, played: int = 0, duration: int = 0, bar_len: int = 10) -> str:
        def _fmt(sec: int) -> str:
            sec = max(0, int(sec or 0))
            h, rem = divmod(sec, 3600)
            m, s = divmod(rem, 60)
            return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

        if not duration or duration <= 0:
            return f"{_fmt(played)} ▷{'─' * bar_len} Live"

        ratio = min(max(played / duration, 0.0), 1.0)
        pos = int(ratio * bar_len)
        bar = "─" * pos + "▷" + "─" * (bar_len - pos)
        return f"{_fmt(played)} {bar} {_fmt(duration)}"

    def cancel_dl(self, text) -> types.InlineKeyboardMarkup:
        return self.ikm([[self.ikb(text=text, callback_data="cancel_dl")]])

    def controls(
        self,
        chat_id: int,
        status: str = None,
        timer: str = None,
        remove: bool = False,
        is_playing: bool = True,
    ) -> types.InlineKeyboardMarkup:
        keyboard = []
        if status:
            keyboard.append(
                [self.ikb(
                    text=status, callback_data=f"controls status {chat_id}")]
            )
        elif timer:
            keyboard.append(
                [self.ikb(
                    text=timer, callback_data=f"controls status {chat_id}")]
            )

        if not remove:
            # Seek buttons row
            keyboard.append(
                [
                    self.ikb(
                        text="« 30", callback_data=f"controls seek_back_30 {chat_id}"),
                    self.ikb(
                        text="« 10", callback_data=f"controls seek_back_10 {chat_id}"),
                    self.ikb(
                        text="10 »", callback_data=f"controls seek_forward_10 {chat_id}"),
                    self.ikb(
                        text="30 »", callback_data=f"controls seek_forward_30 {chat_id}"),
                ]
            )
            # Main control buttons row
            keyboard.append(
                [
                    self.ikb(
                        text="II" if is_playing else "▷",
                        callback_data=f"controls {'pause' if is_playing else 'resume'} {chat_id}"
                    ),
                    self.ikb(
                        text="I◁", callback_data=f"controls previous {chat_id}"),
                    self.ikb(
                        text="↻", callback_data=f"controls replay {chat_id}"),
                    self.ikb(
                        text="▷I", callback_data=f"controls skip {chat_id}"),
                    self.ikb(
                        text="▢", callback_data=f"controls stop {chat_id}"),
                ]
            )
            # Delete button
            keyboard.append(
                [
                    self.ikb(
                        text="ᴅᴇʟᴇᴛᴇ", callback_data=f"controls close {chat_id}"),
                ]
            )
            # Autoplay toggle (Delete ke niche)
            ap_on = db.autoplay_state.get(chat_id, False)
            keyboard.append(
                [
                    self.ikb(
                        text="🔁 ᴀᴜᴛᴏᴘʟᴀʏ: ᴏɴ ✅" if ap_on else "🔁 ᴀᴜᴛᴏᴘʟᴀʏ: ᴏғғ",
                        callback_data=f"controls autoplay {chat_id}"),
                ]
            )
        return self.ikm(keyboard)

    def help_markup(
        self, _lang: dict = None, back: bool = False, page: int = 1, section: str = None
    ) -> types.InlineKeyboardMarkup:
        """back=True -> section screen (sirf BACK TO INDEX, usi page par).
        back=False -> Command Index grid ka page 1 ya 2."""
        if back:
            to = "help_page2" if SECTION_PAGE.get(section) == 2 else "help_main"
            return self.ikm([[self.gb(text="‹ ʙᴀᴄᴋ ᴛᴏ ɪɴᴅᴇx", callback_data=to)]])
        page = 2 if page == 2 else 1
        rows = [
            [self.gb(text=label, callback_data=f"help_{key}") for key, label in row]
            for row in INDEX_PAGES[page - 1]
        ]
        if page == 1:
            rows.append([self.gb(text="ɴᴇxᴛ ›", callback_data="help_page2")])
            rows.append([self.gb(text="‹ ʙᴀᴄᴋ", callback_data="start")])
        else:
            rows.append([self.gb(text="‹ ᴘʀᴇᴠ", callback_data="help_main")])
        return self.ikm(rows)

    def ping_markup(self, text: str) -> types.InlineKeyboardMarkup:
        return self.ikm([
            [
                self.ikb(text="📢 ᴄʜᴀɴɴᴇʟ", url=config.SUPPORT_CHANNEL),
                self.ikb(text="🆘 sᴜᴘᴘᴏʀᴛ", url=config.SUPPORT_CHAT),
            ],
            [
                self.ikb(text="➕ ᴀᴅᴅ ᴍᴇ ᴛᴏ ʏᴏᴜʀ ɢʀᴏᴜᴘ", url=f"https://t.me/{app.username}?startgroup=true"),
            ]
        ])

    def play_queued(
        self, chat_id: int, item_id: str, _text: str
    ) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(
                        text="▷", callback_data=f"controls resume {chat_id}"),
                    self.ikb(
                        text="∣ ∣", callback_data=f"controls pause {chat_id}"),
                    self.ikb(
                        text=">>", callback_data=f"controls skip {chat_id}"),
                    self.ikb(
                        text="▣", callback_data=f"controls stop {chat_id}"),
                ],
                [
                    self.ikb(
                        text="ᴅᴇʟᴇᴛᴇ", callback_data=f"controls close {chat_id}"),
                ]
            ]
        )

    def queue_markup(
        self, chat_id: int, _text: str, playing: bool
    ) -> types.InlineKeyboardMarkup:
        _action = "pause" if playing else "resume"
        return self.ikm(
            [[self.ikb(
                text=_text, callback_data=f"controls {_action} {chat_id} q")]]
        )

    def settings_markup(
        self, lang: dict, admin_only: bool, language: str, chat_id: int
    ) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(
                        text=lang["play_mode"] + " ➜",
                        callback_data=f"controls status {chat_id}",
                    ),
                    self.ikb(text=admin_only, callback_data="playmode"),
                ],
            ]
        )

    def start_key(
        self, lang: dict = None, private: bool = False
    ) -> types.InlineKeyboardMarkup:
        rows = [
            [self.gb(text="+ ᴀᴅᴅ ᴛᴏ ɢʀᴏᴜᴘ",
                     url=f"https://t.me/{app.username}?startgroup=true")],
            [self.gb(text="⌘ ʜᴇʟᴘ & ᴄᴏᴍᴍᴀɴᴅs", callback_data="help")],
        ]
        link_row = []
        if config.SUPPORT_CHAT:
            link_row.append(self.gb(text="💬 sᴜᴘᴘᴏʀᴛ", url=config.SUPPORT_CHAT))
        if config.SUPPORT_CHANNEL:
            link_row.append(self.gb(text="📣 ᴜᴘᴅᴀᴛᴇs", url=config.SUPPORT_CHANNEL))
        if link_row:
            rows.append(link_row)
        if config.DEV_LINK:
            rows.append([self.gb(text="🧑‍💻 ᴅᴇᴠᴇʟᴏᴘᴇʀ", url=config.DEV_LINK)])
        return self.ikm(rows)

    def yt_key(self, link: str) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(text="ᴄᴏᴘʏ ʟɪɴᴋ", copy_text=link),
                    self.ikb(text="ᴏᴘᴇɴ ɪɴ ʏᴏᴜᴛᴜʙᴇ", url=link),
                ],
            ]
        )
