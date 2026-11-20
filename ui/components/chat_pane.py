"""Gemini-style chat message feed with formula rendering and code block actions."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any, Callable, Literal

import customtkinter as ctk

from ui.rendering.formula_renderer import ContentSegment, FormulaRenderer, SegmentKind
from ui.theme import COLORS, FONTS, SPACING, clamp_widget_scale, scale_font


@dataclass
class ChatMessageVM:
    """View-model representing a single turn in the Gemini chat feed."""

    id: str
    role: Literal["user", "assistant", "voice"]
    content: str
    timestamp: str = ""
    is_streaming: bool = False
    speaker: str = ""


def format_streaming_status(is_streaming: bool) -> str:
    """Return human-readable streaming status text for the chat header."""
    return "✦ Gemini генерує відповідь..." if is_streaming else ""


def format_message_role_label(role: str, speaker: str = "") -> str:
    """Return display badge text for a message role."""
    if role == "assistant":
        return "✦ Gemini"
    if role == "voice":
        cleaned = (speaker or "").strip()
        return f"🎙 {cleaned}" if cleaned else "🎙 Співрозмовник"
    return "Ви"


class ChatPane(ctk.CTkFrame):
    """Gemini-style scrollable chat feed supporting formulas, code blocks, and streaming."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        title: str = "✦ Gemini Chat",
        formula_renderer: FormulaRenderer | None = None,
        on_copy_message: Callable[[str], None] | None = None,
        on_copy_code: Callable[[str], None] | None = None,
        on_regenerate: Callable[[str], None] | None = None,
        on_new_chat: Callable[[], None] | None = None,
        **kwargs,
    ) -> None:
        kwargs.setdefault("corner_radius", SPACING["card_radius"])
        kwargs.setdefault("fg_color", COLORS["bg_surface"])
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", COLORS["border_subtle"])
        super().__init__(master, **kwargs)

        self.formula_renderer = formula_renderer or FormulaRenderer()
        self._on_copy_message = on_copy_message
        self._on_copy_code = on_copy_code
        self._on_regenerate = on_regenerate
        self._on_new_chat = on_new_chat

        self._messages: list[ChatMessageVM] = []
        self._card_widgets: dict[str, dict[str, Any]] = {}
        self._active_streaming_id: str | None = None
        self._empty_label: ctk.CTkLabel | None = None
        self._scale = 1.0

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        header.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=SPACING["card_pad"],
            pady=(SPACING["lg"], SPACING["xs"]),
        )
        header.grid_columnconfigure(0, weight=1)

        title_box = ctk.CTkFrame(header, fg_color=COLORS["bg_transparent"])
        title_box.grid(row=0, column=0, sticky="w")

        self.title_label = ctk.CTkLabel(
            title_box,
            text=title,
            font=FONTS["section_title"],
            text_color=COLORS["accent_gemini"],
            anchor="w",
        )
        self.title_label.pack(side="left")

        self.streaming_label = ctk.CTkLabel(
            title_box,
            text="",
            font=FONTS["caption"],
            text_color=COLORS["accent_sparkle"],
        )
        self.streaming_label.pack(side="left", padx=(SPACING["md"], 0))

        self.new_chat_button: ctk.CTkButton | None = None
        if on_new_chat is not None:
            self.new_chat_button = ctk.CTkButton(
                header,
                text="Новий чат",
                width=96,
                height=28,
                font=FONTS["label"],
                fg_color=COLORS["btn_secondary"],
                hover_color=COLORS["btn_secondary_hover"],
                command=self._handle_new_chat,
            )
            self.new_chat_button.grid(row=0, column=1, sticky="e")

        scrollable_cls = getattr(ctk, "CTkScrollableFrame", ctk.CTkFrame)
        self.feed = scrollable_cls(
            self,
            fg_color=COLORS["bg_app"],
            corner_radius=SPACING["corner_radius"],
        )
        self.feed.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=SPACING["lg"],
            pady=(SPACING["xs"], SPACING["lg"]),
        )
        self.feed.grid_columnconfigure(0, weight=1)

        self._show_empty_state()

    def _handle_new_chat(self) -> None:
        if self._on_new_chat is not None:
            self._on_new_chat()

    def _handle_copy_message(self, content: str) -> None:
        if self._on_copy_message is not None:
            self._on_copy_message(content)

    def _handle_copy_code(self, code: str) -> None:
        if self._on_copy_code is not None:
            self._on_copy_code(code)
        elif self._on_copy_message is not None:
            self._on_copy_message(code)

    def _handle_regenerate(self, message_id: str) -> None:
        if self._on_regenerate is not None:
            self._on_regenerate(message_id)

    def _show_empty_state(self) -> None:
        if self._empty_label is not None:
            return
        self._empty_label = ctk.CTkLabel(
            self.feed,
            text=(
                "Поставте запитання Gemini або скористайтеся швидкими діями нижче.\n"
                "Підтримуються формули LaTeX ($...$, $$...$$) та блоки коду."
            ),
            font=scale_font(FONTS["body"], self._scale),
            text_color=COLORS["text_muted"],
            justify="center",
        )
        self._empty_label.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=SPACING["card_pad"],
            pady=SPACING["section_gap"] * 2,
        )

    def _hide_empty_state(self) -> None:
        if self._empty_label is not None:
            self._empty_label.destroy()
            self._empty_label = None

    @property
    def scale(self) -> float:
        """Return the current UI scale factor."""
        return self._scale

    def set_scale(self, scale: float) -> float:
        """Scale chat typography, formula renderer, and re-render existing cards."""
        clamped = clamp_widget_scale(scale)
        self._scale = clamped
        self.title_label.configure(font=scale_font(FONTS["section_title"], clamped))
        self.streaming_label.configure(font=scale_font(FONTS["caption"], clamped))
        if self.new_chat_button is not None:
            self.new_chat_button.configure(font=scale_font(FONTS["label"], clamped))
        if self._empty_label is not None:
            self._empty_label.configure(font=scale_font(FONTS["body"], clamped))

        self.formula_renderer.set_scale(clamped)

        badge_font = scale_font(FONTS["badge"], clamped)
        caption_font = scale_font(FONTS["caption"], clamped)
        for msg in self._messages:
            info = self._card_widgets.get(msg.id)
            if info:
                if info.get("badge") is not None:
                    info["badge"].configure(font=badge_font)
                if info.get("status") is not None:
                    info["status"].configure(font=caption_font)
                for btn in info.get("buttons", ()):
                    btn.configure(font=caption_font)
            self._refresh_message_body(msg)
        return clamped

    def add_user_message(
        self,
        text: str,
        *,
        message_id: str | None = None,
        timestamp: str = "",
    ) -> ChatMessageVM:
        """Append a user prompt bubble to the chat feed."""
        self._hide_empty_state()
        msg = ChatMessageVM(
            id=message_id or f"msg-{uuid.uuid4().hex[:8]}",
            role="user",
            content=text,
            timestamp=timestamp,
            is_streaming=False,
        )
        self._messages.append(msg)
        self._mount_message_card(msg, row=len(self._messages) - 1)
        return msg

    def add_voice_message(
        self,
        text: str,
        *,
        speaker: str = "Співрозмовник",
        message_id: str | None = None,
        timestamp: str = "",
    ) -> ChatMessageVM:
        """Append a voice-recognized transcript message card to the unified chat feed."""
        self._hide_empty_state()
        msg = ChatMessageVM(
            id=message_id or f"msg-{uuid.uuid4().hex[:8]}",
            role="voice",
            content=text,
            timestamp=timestamp,
            is_streaming=False,
            speaker=speaker,
        )
        self._messages.append(msg)
        self._mount_message_card(msg, row=len(self._messages) - 1)
        return msg

    def begin_assistant_message(
        self,
        *,
        message_id: str | None = None,
        initial_text: str = "",
        timestamp: str = "",
    ) -> ChatMessageVM:
        """Create a new streaming assistant message card."""
        self._hide_empty_state()
        msg = ChatMessageVM(
            id=message_id or f"msg-{uuid.uuid4().hex[:8]}",
            role="assistant",
            content=initial_text,
            timestamp=timestamp,
            is_streaming=True,
        )
        self._messages.append(msg)
        self._active_streaming_id = msg.id
        self.streaming_label.configure(text=format_streaming_status(True))
        self._mount_message_card(msg, row=len(self._messages) - 1)
        return msg

    def _find_message(self, message_id: str | None) -> ChatMessageVM | None:
        target_id = message_id or self._active_streaming_id
        if target_id is None:
            return None
        for msg in reversed(self._messages):
            if msg.id == target_id:
                return msg
        return None

    def append_assistant_chunk(
        self,
        chunk: str,
        *,
        message_id: str | None = None,
    ) -> ChatMessageVM | None:
        """Append a streaming text chunk to the active assistant message."""
        msg = self._find_message(message_id)
        if msg is None:
            return None
        msg.content += chunk
        self._refresh_message_body(msg)
        return msg

    def set_assistant_message(
        self,
        text: str,
        *,
        message_id: str | None = None,
        streaming: bool = False,
    ) -> ChatMessageVM:
        """Set or replace the content of an assistant message, creating one if needed."""
        msg = self._find_message(message_id)
        if msg is None:
            msg = self.begin_assistant_message(message_id=message_id, initial_text=text)
            if not streaming:
                self.finish_streaming(message_id=msg.id)
            return msg

        msg.content = text
        msg.is_streaming = streaming
        if not streaming and self._active_streaming_id == msg.id:
            self._active_streaming_id = None
            self.streaming_label.configure(text=format_streaming_status(False))
        self._refresh_message_body(msg)
        return msg

    def finish_streaming(self, *, message_id: str | None = None) -> ChatMessageVM | None:
        """Mark the active assistant message as finished streaming."""
        msg = self._find_message(message_id)
        if msg is None:
            return None
        msg.is_streaming = False
        if self._active_streaming_id == msg.id:
            self._active_streaming_id = None
        self.streaming_label.configure(text=format_streaming_status(False))
        self._refresh_message_body(msg)
        return msg

    def get_messages(self) -> list[ChatMessageVM]:
        """Return a shallow copy of current chat message view-models."""
        return list(self._messages)

    def get_last_assistant_text(self) -> str:
        """Return the content of the most recent assistant message, or empty string."""
        for msg in reversed(self._messages):
            if msg.role == "assistant":
                return msg.content
        return ""

    def clear(self) -> None:
        """Remove all messages from the feed and restore the empty state."""
        for info in self._card_widgets.values():
            card = info.get("card")
            if card is not None:
                card.destroy()
        self._card_widgets.clear()
        self._messages.clear()
        self._active_streaming_id = None
        self.streaming_label.configure(text=format_streaming_status(False))
        self._show_empty_state()

    def _mount_message_card(self, msg: ChatMessageVM, *, row: int) -> None:
        if msg.role == "user":
            card = ctk.CTkFrame(
                self.feed,
                fg_color=COLORS["bg_bubble_user"],
                corner_radius=SPACING["bubble_radius"],
            )
            card.grid(
                row=row,
                column=0,
                sticky="e",
                padx=(SPACING["section_gap"] * 3, SPACING["sm"]),
                pady=(SPACING["xs"], SPACING["message_gap"]),
            )
            card.grid_columnconfigure(0, weight=1)

            body = ctk.CTkFrame(card, fg_color=COLORS["bg_transparent"])
            body.grid(
                row=0,
                column=0,
                sticky="nsew",
                padx=SPACING["bubble_padx"],
                pady=SPACING["bubble_pady"],
            )
            body.grid_columnconfigure(0, weight=1)

            self._card_widgets[msg.id] = {"card": card, "body": body, "status": None}
            self._render_user_body(body, msg)
            return

        if msg.role == "voice":
            card = ctk.CTkFrame(
                self.feed,
                fg_color=COLORS["bg_bubble_voice"],
                corner_radius=SPACING["bubble_radius"],
                border_width=1,
                border_color=COLORS["border_subtle"],
            )
            card.grid(
                row=row,
                column=0,
                sticky="ew",
                padx=SPACING["sm"],
                pady=(SPACING["xs"], SPACING["message_gap"]),
            )
            card.grid_columnconfigure(0, weight=1)

            meta = ctk.CTkFrame(card, fg_color=COLORS["bg_transparent"])
            meta.grid(
                row=0,
                column=0,
                sticky="ew",
                padx=SPACING["bubble_padx"],
                pady=(SPACING["md"], SPACING["xs"]),
            )
            meta.grid_columnconfigure(1, weight=1)

            badge_label = ctk.CTkLabel(
                meta,
                text=format_message_role_label("voice", msg.speaker),
                font=scale_font(FONTS["badge"], self._scale),
                text_color=COLORS["accent_voice"],
                anchor="w",
            )
            badge_label.grid(row=0, column=0, sticky="w")

            status_label = ctk.CTkLabel(
                meta,
                text=msg.timestamp,
                font=scale_font(FONTS["caption"], self._scale),
                text_color=COLORS["text_muted"],
                anchor="w",
            )
            status_label.grid(row=0, column=1, sticky="w", padx=(SPACING["md"], 0))

            copy_btn = ctk.CTkButton(
                meta,
                text="Копіювати",
                width=82,
                height=24,
                font=scale_font(FONTS["caption"], self._scale),
                fg_color=COLORS["btn_secondary"],
                hover_color=COLORS["btn_secondary_hover"],
                command=lambda m=msg: self._handle_copy_message(m.content),
            )
            copy_btn.grid(row=0, column=2, sticky="e")

            body = ctk.CTkFrame(card, fg_color=COLORS["bg_transparent"])
            body.grid(
                row=1,
                column=0,
                sticky="nsew",
                padx=SPACING["bubble_padx"],
                pady=(0, SPACING["bubble_pady"]),
            )
            body.grid_columnconfigure(0, weight=1)

            self._card_widgets[msg.id] = {
                "card": card,
                "body": body,
                "status": status_label,
                "badge": badge_label,
                "buttons": [copy_btn],
            }
            self._render_voice_body(body, msg)
            return

        card = ctk.CTkFrame(
            self.feed,
            fg_color=COLORS["bg_bubble_assistant"],
            corner_radius=SPACING["bubble_radius"],
            border_width=1,
            border_color=COLORS["border_subtle"],
        )
        card.grid(
            row=row,
            column=0,
            sticky="ew",
            padx=SPACING["sm"],
            pady=(SPACING["xs"], SPACING["message_gap"]),
        )
        card.grid_columnconfigure(0, weight=1)

        meta = ctk.CTkFrame(card, fg_color=COLORS["bg_transparent"])
        meta.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=SPACING["bubble_padx"],
            pady=(SPACING["md"], SPACING["xs"]),
        )
        meta.grid_columnconfigure(1, weight=1)

        badge_label = ctk.CTkLabel(
            meta,
            text=format_message_role_label("assistant"),
            font=scale_font(FONTS["badge"], self._scale),
            text_color=COLORS["accent_sparkle"],
            anchor="w",
        )
        badge_label.grid(row=0, column=0, sticky="w")

        status_label = ctk.CTkLabel(
            meta,
            text="Друкує..." if msg.is_streaming else msg.timestamp,
            font=scale_font(FONTS["caption"], self._scale),
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        status_label.grid(row=0, column=1, sticky="w", padx=(SPACING["md"], 0))

        actions = ctk.CTkFrame(meta, fg_color=COLORS["bg_transparent"])
        actions.grid(row=0, column=2, sticky="e")

        copy_btn = ctk.CTkButton(
            actions,
            text="Копіювати",
            width=82,
            height=24,
            font=scale_font(FONTS["caption"], self._scale),
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            command=lambda m=msg: self._handle_copy_message(m.content),
        )
        copy_btn.pack(side="left", padx=(0, SPACING["xs"]))

        regen_btn = ctk.CTkButton(
            actions,
            text="Оновити",
            width=76,
            height=24,
            font=scale_font(FONTS["caption"], self._scale),
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            command=lambda mid=msg.id: self._handle_regenerate(mid),
        )
        regen_btn.pack(side="left")

        body = ctk.CTkFrame(card, fg_color=COLORS["bg_transparent"])
        body.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=SPACING["bubble_padx"],
            pady=(0, SPACING["bubble_pady"]),
        )
        body.grid_columnconfigure(0, weight=1)

        self._card_widgets[msg.id] = {
            "card": card,
            "body": body,
            "status": status_label,
            "badge": badge_label,
            "buttons": [copy_btn, regen_btn],
        }
        self._render_assistant_body(body, msg)

    def _refresh_message_body(self, msg: ChatMessageVM) -> None:
        info = self._card_widgets.get(msg.id)
        if not info:
            return
        body = info["body"]
        for child in list(getattr(body, "winfo_children", lambda: [])()):
            child.destroy()

        status_label = info.get("status")
        if status_label is not None:
            status_label.configure(text="Друкує..." if msg.is_streaming else msg.timestamp)

        if msg.role == "user":
            self._render_user_body(body, msg)
        elif msg.role == "voice":
            self._render_voice_body(body, msg)
        else:
            self._render_assistant_body(body, msg)

    def _render_user_body(self, body: ctk.CTkFrame, msg: ChatMessageVM) -> None:
        ctk.CTkLabel(
            body,
            text=msg.content,
            font=scale_font(FONTS["chat_user"], self._scale),
            text_color=COLORS["text_primary"],
            wraplength=540,
            justify="left",
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

    def _render_voice_body(self, body: ctk.CTkFrame, msg: ChatMessageVM) -> None:
        ctk.CTkLabel(
            body,
            text=msg.content,
            font=scale_font(FONTS["chat_voice"], self._scale),
            text_color=COLORS["text_transcript"],
            wraplength=600,
            justify="left",
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

    def _render_assistant_body(self, body: ctk.CTkFrame, msg: ChatMessageVM) -> None:
        if not msg.content and msg.is_streaming:
            ctk.CTkLabel(
                body,
                text="Gemini аналізує запит...",
                font=scale_font(FONTS["body"], self._scale),
                text_color=COLORS["text_muted"],
                anchor="w",
            ).grid(row=0, column=0, sticky="w")
            return

        segments = self.formula_renderer.segment(msg.content)
        if not segments:
            return

        for idx, segment in enumerate(segments):
            self._render_segment(body, segment, row=idx)

    def _render_segment(
        self,
        parent: ctk.CTkFrame,
        segment: ContentSegment,
        *,
        row: int,
    ) -> None:
        if segment.kind == SegmentKind.PROSE:
            ctk.CTkLabel(
                parent,
                text=segment.content.strip("\n"),
                font=scale_font(FONTS["chat_assistant"], self._scale),
                text_color=COLORS["text_primary"],
                wraplength=600,
                justify="left",
                anchor="w",
            ).grid(row=row, column=0, sticky="ew", pady=(0, SPACING["xs"]))
            return

        if segment.kind == SegmentKind.CODE_BLOCK:
            code_box = ctk.CTkFrame(
                parent,
                fg_color=COLORS["bg_code"],
                corner_radius=SPACING["code_radius"],
                border_width=1,
                border_color=COLORS["border_subtle"],
            )
            code_box.grid(row=row, column=0, sticky="ew", pady=SPACING["xs"])
            code_box.grid_columnconfigure(0, weight=1)

            code_header = ctk.CTkFrame(code_box, fg_color=COLORS["bg_transparent"])
            code_header.grid(
                row=0,
                column=0,
                sticky="ew",
                padx=SPACING["lg"],
                pady=(SPACING["sm"], SPACING["xs"]),
            )
            code_header.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                code_header,
                text=segment.language or "code",
                font=scale_font(FONTS["caption"], self._scale),
                text_color=COLORS["text_muted"],
                anchor="w",
            ).grid(row=0, column=0, sticky="w")

            ctk.CTkButton(
                code_header,
                text="Копіювати код",
                width=104,
                height=22,
                font=scale_font(FONTS["caption"], self._scale),
                fg_color=COLORS["btn_secondary"],
                hover_color=COLORS["btn_secondary_hover"],
                command=lambda code=segment.content: self._handle_copy_code(code),
            ).grid(row=0, column=1, sticky="e")

            ctk.CTkLabel(
                code_box,
                text=segment.content,
                font=scale_font(FONTS["code"], self._scale),
                text_color=COLORS["text_code"],
                wraplength=580,
                justify="left",
                anchor="w",
            ).grid(
                row=1,
                column=0,
                sticky="ew",
                padx=SPACING["lg"],
                pady=(0, SPACING["md"]),
            )
            return

        is_block = segment.kind == SegmentKind.BLOCK_MATH
        rendered = self.formula_renderer.render(segment.content, display_mode=is_block)
        sticky = "ew" if is_block else "w"
        if rendered.ctk_image is not None:
            ctk.CTkLabel(
                parent,
                text="",
                image=rendered.ctk_image,
                anchor="center" if is_block else "w",
            ).grid(row=row, column=0, sticky=sticky, pady=SPACING["xs"])
        else:
            ctk.CTkLabel(
                parent,
                text=rendered.fallback_text,
                font=scale_font(FONTS["code"], self._scale),
                text_color=COLORS["text_math"],
                fg_color=COLORS["bg_code"],
                corner_radius=SPACING["xs"],
                padx=SPACING["sm"],
                pady=SPACING["xs"],
                anchor="center" if is_block else "w",
            ).grid(row=row, column=0, sticky=sticky, pady=SPACING["xs"])
