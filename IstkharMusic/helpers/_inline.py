# ==============================================================================
# _inline.py - Keyboard Buttons
# ==============================================================================
# Helper methods to generate all the inline keyboards (play controls, help menus, etc).
# ==============================================================================

import random

from pyrogram import enums, types

from IstkharMusic import app, config, db, lang



from IstkharMusic.helpers._helpui import INDEX_PAGES, SECTION_PAGE, sc


class Inline:
    def __init__(self):
        self.ikm = types.InlineKeyboardMarkup
        self.ikb = types.InlineKeyboardButton

    def gb(self, **kw) -> types.InlineKeyboardButton:
        """Normal button (koi color nahi)."""
        return self.ikb(**kw)

    # ---- Hindi/Shivi bot jaisa random-colour play panel ---------------------
    @staticmethod
    def _styles() -> list:
        names = ("PRIMARY", "SUCCESS", "DANGER")
        style_enum = getattr(enums, "ButtonStyle", None)
        if not style_enum:
            return []
        return [getattr(style_enum, n) for n in names if hasattr(style_enum, n)]

    def _rand_style(self):
        """Har baar naya random colour (blue / green / red). Purani library me None."""
        styles = self._styles()
        return random.choice(styles) if styles else None

    def cb(self, text: str, style=None, **kw) -> types.InlineKeyboardButton:
        """Coloured button. Library 'style' na samjhe to normal button bana deta hai."""
        if style is not None:
            try:
                return self.ikb(text=text, style=style, **kw)
            except TypeError:
                pass
        return self.ikb(text=text, **kw)

    @staticmethod
    def progress_bar(played: int, duration: int, size: int = 12) -> str:
        """Hindi bot ka bar:  ───▷─────────"""
        ratio = (played / duration) if duration else 0
        pos = min(size - 1, max(0, int(ratio * size)))
        return "─" * pos + "▷" + "─" * (size - 1 - pos)

    def cancel_dl(self, text) -> types.InlineKeyboardMarkup:
        return self.ikm([[self.ikb(text=text, callback_data=f"cancel_dl")]])

    def controls(
        self,
        chat_id: int,
        status: str = None,
        timer: str = None,
        remove: bool = False,
        is_playing: bool = True,
    ) -> types.InlineKeyboardMarkup:
        """Play panel (Hindi/Shivi bot ka layout). Har render par random colour -
        timer har 20 sec me panel edit karta hai, isliye colour badalta rehta hai.

            [ 00:42 ───▷───────── 03:30 ]
            [ ▷ ][ II ][ ➕ ][ ‣‣I ][ ▢ ]
            [        • ᴄʟᴏsє •        ]
        """
        style = self._rand_style()
        keyboard = []
        if status:
            keyboard.append(
                [self.cb(status, style, callback_data=f"controls status {chat_id}")]
            )
        elif timer:
            keyboard.append(
                [self.cb(timer, style, callback_data=f"controls status {chat_id}")]
            )

        if not remove:
            keyboard.append(
                [
                    self.cb("▷", style, callback_data=f"controls resume {chat_id}"),
                    self.cb("II", style, callback_data=f"controls pause {chat_id}"),
                    self.cb(
                        "➕", style,
                        url=f"https://t.me/{app.username}?startgroup=true",
                    ),
                    self.cb("‣‣I", style, callback_data=f"controls skip {chat_id}"),
                    self.cb("▢", style, callback_data=f"controls stop {chat_id}"),
                ]
            )
            keyboard.append(
                [self.cb("• ᴄʟᴏsє •", style, callback_data=f"controls close {chat_id}")]
            )
        return self.ikm(keyboard)

    def help_markup(
        self, _lang: dict = None, back: bool = False, page: int = 1, section: str = None
    ) -> types.InlineKeyboardMarkup:
        """back=True -> section screen (sirf BACK TO INDEX, usi page par).
        back=False -> Command Index grid ka page 1 ya 2."""
        if back:
            to = "help_page2" if SECTION_PAGE.get(section) == 2 else "help_main"
            return self.ikm([[self.gb(text=sc("‹ Back to index"), callback_data=to)]])
        page = 2 if page == 2 else 1
        rows = [
            [self.gb(text=sc(label), callback_data=f"help_{key}") for key, label in row]
            for row in INDEX_PAGES[page - 1]
        ]
        if page == 1:
            rows.append([self.gb(text=sc("Next ›"), callback_data="help_page2")])
            rows.append([self.gb(text=sc("‹ Back"), callback_data="start")])
        else:
            rows.append([self.gb(text=sc("‹ Prev"), callback_data="help_main")])
        return self.ikm(rows)

    def ping_markup(self, text: str) -> types.InlineKeyboardMarkup:
        return self.ikm([
            [
                self.ikb(text="📢 " + sc("Channel"), url=config.SUPPORT_CHANNEL),
                self.ikb(text="🆘 " + sc("Support"), url=config.SUPPORT_CHAT),
            ],
            [
                self.ikb(text="➕ " + sc("Add me to your group"), url=f"https://t.me/{app.username}?startgroup=true"),
            ]
        ])

    def play_queued(
        self, chat_id: int, item_id: str, _text: str
    ) -> types.InlineKeyboardMarkup:
        style = self._rand_style()
        return self.ikm(
            [
                [
                    self.cb("▷", style, callback_data=f"controls resume {chat_id}"),
                    self.cb("II", style, callback_data=f"controls pause {chat_id}"),
                    self.cb("‣‣I", style, callback_data=f"controls skip {chat_id}"),
                    self.cb("▢", style, callback_data=f"controls stop {chat_id}"),
                ],
                [
                    self.cb("• ᴄʟᴏsє •", style, callback_data=f"controls close {chat_id}"),
                ],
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
                    self.ikb(
                        text=("✅ " + sc("On")) if admin_only else ("❌ " + sc("Off")),
                        callback_data="playmode",
                    ),
                ],
            ]
        )

    def start_key(
        self, lang: dict = None, private: bool = False
    ) -> types.InlineKeyboardMarkup:
        rows = [
            [self.gb(text="＋ " + sc("Add to group"),
                     url=f"https://t.me/{app.username}?startgroup=true")],
            [self.gb(text="⌘ " + sc("Help & commands"), callback_data="help")],
        ]
        link_row = []
        if config.SUPPORT_CHAT:
            link_row.append(self.gb(text="💬 " + sc("Support"), url=config.SUPPORT_CHAT))
        if config.SUPPORT_CHANNEL:
            link_row.append(self.gb(text="📣 " + sc("Updates"), url=config.SUPPORT_CHANNEL))
        if link_row:
            rows.append(link_row)
        if config.DEV_LINK:
            rows.append([self.gb(text="🧑‍💻 " + sc("Developer"), url=config.DEV_LINK)])
        return self.ikm(rows)

    def yt_key(self, link: str) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(text="📋 " + sc("Copy link"), copy_text=link),
                    self.ikb(text="▶️ " + sc("Open in YouTube"), url=link),
                ],
            ]
        )
