import random
from pyrogram import types

from IstkharMusic import app, config, db, lang
from IstkharMusic.helpers._helpui import INDEX_PAGES, SECTION_PAGE

_STYLES = ("primary", "success", "danger")


def _btn(text: str, style: str = None, **kw) -> types.InlineKeyboardButton:
    if style:
        try:
            return types.InlineKeyboardButton(text=text, style=style, **kw)
        except TypeError:
            pass
    return types.InlineKeyboardButton(text=text, **kw)


class Inline:
    def __init__(self):
        self.ikm = types.InlineKeyboardMarkup
        self.ikb = types.InlineKeyboardButton

    def gb(self, **kw) -> types.InlineKeyboardButton:
        """Normal button (koi color nahi)."""
        return self.ikb(**kw)

    def progress_bar(self, played: int = 0, duration: int = 0, bar_len: int = 10) -> str:
        if not duration or duration <= 0:
            return "▷" + "─" * bar_len
        ratio = min(max(played / duration, 0.0), 1.0)
        pos = int(ratio * bar_len)
        return "─" * pos + "▷" + "─" * (bar_len - pos)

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
        c = random.choice(_STYLES)
        keyboard = []
        if status:
            keyboard.append(
                [_btn(status, style=c, callback_data=f"controls status {chat_id}")]
            )
        elif timer:
            keyboard.append(
                [_btn(timer, style=c, callback_data=f"controls status {chat_id}")]
            )

        if not remove:
            keyboard.append(
                [
                    _btn("▷", style=c, callback_data=f"controls resume {chat_id}"),
                    _btn("II", style=c, callback_data=f"controls pause {chat_id}"),
                    _btn("↻", style=c, callback_data=f"controls replay {chat_id}"),
                    _btn("⏭", style=c, callback_data=f"controls skip {chat_id}"),
                    _btn("□", style=c, callback_data=f"controls stop {chat_id}"),
                ]
            )
            ap_on = db.autoplay_state.get(chat_id, False)
            keyboard.append(
                [
                    _btn(
                        "🔁 Autoplay: ON ✅" if ap_on else "🔁 Autoplay: OFF",
                        style=random.choice(_STYLES),
                        callback_data=f"controls autoplay {chat_id}",
                    )
                ]
            )
            keyboard.append(
                [
                    _btn("• CLOSE •", style=c, callback_data=f"controls close {chat_id}"),
                ]
            )
        return self.ikm(keyboard)

    def help_markup(
        self, _lang: dict = None, back: bool = False, page: int = 1, section: str = None
    ) -> types.InlineKeyboardMarkup:
        if back:
            to = "help_page2" if SECTION_PAGE.get(section) == 2 else "help_main"
            return self.ikm([[self.gb(text="‹ BACK TO INDEX", callback_data=to)]])
        page = 2 if page == 2 else 1
        rows = [
            [self.gb(text=label, callback_data=f"help_{key}") for key, label in row]
            for row in INDEX_PAGES[page - 1]
        ]
        if page == 1:
            rows.append([self.gb(text="NEXT ›", callback_data="help_page2")])
            rows.append([self.gb(text="‹ BACK", callback_data="start")])
        else:
            rows.append([self.gb(text="‹ PREV", callback_data="help_main")])
        return self.ikm(rows)

    def ping_markup(self, text: str) -> types.InlineKeyboardMarkup:
        return self.ikm([
            [
                self.ikb(text="📢 Channel", url=config.SUPPORT_CHANNEL),
                self.ikb(text="🆘 Support", url=config.SUPPORT_CHAT),
            ],
            [
                self.ikb(text="➕ Add Me to Your Group", url=f"https://t.me/{app.username}?startgroup=true"),
            ]
        ])

    def play_queued(
        self, chat_id: int, item_id: str, _text: str
    ) -> types.InlineKeyboardMarkup:
        c = random.choice(_STYLES)
        return self.ikm(
            [
                [
                    _btn("▷", style=c, callback_data=f"controls resume {chat_id}"),
                    _btn("II", style=c, callback_data=f"controls pause {chat_id}"),
                    _btn("⏭", style=c, callback_data=f"controls skip {chat_id}"),
                    _btn("□", style=c, callback_data=f"controls stop {chat_id}"),
                ],
                [
                    _btn("• CLOSE •", style=c, callback_data=f"controls close {chat_id}"),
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
            [self.gb(text="+ Add to Group",
                     url=f"https://t.me/{app.username}?startgroup=true")],
            [self.gb(text="⌘ Help & Commands", callback_data="help")],
        ]
        link_row = []
        if config.SUPPORT_CHAT:
            link_row.append(self.gb(text="💬 Support", url=config.SUPPORT_CHAT))
        if config.SUPPORT_CHANNEL:
            link_row.append(self.gb(text="📣 Updates", url=config.SUPPORT_CHANNEL))
        if link_row:
            rows.append(link_row)
        if config.DEV_LINK:
            rows.append([self.gb(text="🧑‍💻 Developer", url=config.DEV_LINK)])
        return self.ikm(rows)

    def yt_key(self, link: str) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(text="Copy Link", copy_text=link),
                    self.ikb(text="Open in Youtube", url=link),
                ],
            ]
        )
