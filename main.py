import queue
import sys
import threading
import customtkinter as ctk

import AudioRecorder
import TranscriberModels
from AppLogger import (
    clear_logs,
    get_all_logs_text,
    get_logs_since,
    get_statuses,
    log_error,
    log_info,
    set_status,
)
from AudioTranscriber import AudioTranscriber
from GeminiResponder import GeminiResponder

STATUS_STYLES = {
    "idle": ("#2B2F36", "#9AA5B4"),
    "busy": ("#1C3554", "#7CC6FE"),
    "ok": ("#183B2B", "#6EE7B7"),
    "warn": ("#4A3512", "#FCD34D"),
    "error": ("#521B1B", "#FCA5A5"),
    "info": ("#2B2F36", "#D1D5DB"),
}


class EcouteApp:
    def __init__(self, root: ctk.CTk, mode: str):
        self.root = root
        self.mode = mode
        self.speaker_queue = queue.Queue()
        self.speaker_recorder = None
        self.transcriber = None
        self.responder = None

        self.paused = False
        self.logs_visible = False
        self.auto_scroll_logs = ctk.BooleanVar(value=True)
        self.auto_respond_var = ctk.BooleanVar(value=True)
        self.response_interval = 1.0

        self._last_transcript = None
        self._last_response = None
        self._last_log_seq = 0
        self._total_log_count = 0
        self._error_log_count = 0
        self._copy_reset_after_id = None

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        log_info("Система", f"Запуск Ecoute (режим розпізнавання: {self.mode}).")
        threading.Thread(target=self._initialize_pipeline, daemon=True).start()
        self._schedule_ui_refresh()

    def _build_ui(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")
        self.root.title("Ecoute — Помічник співбесіди (UA)")
        self.root.geometry("1320x780")
        self.root.minsize(980, 600)

        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(0, weight=0)
        self.root.grid_rowconfigure(1, weight=0)
        self.root.grid_rowconfigure(2, weight=1)
        self.root.grid_rowconfigure(3, weight=0)

        # 1. Верхній рядок: назва та індикатори стану процесів
        header_frame = ctk.CTkFrame(self.root, corner_radius=10)
        header_frame.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 6))
        header_frame.grid_columnconfigure(0, weight=1)

        title_box = ctk.CTkFrame(header_frame, fg_color="transparent")
        title_box.grid(row=0, column=0, sticky="w", padx=14, pady=8)

        ctk.CTkLabel(
            title_box,
            text="Ecoute — Помічник співбесіди",
            font=("Arial", 18, "bold"),
        ).pack(side="left")

        ctk.CTkLabel(
            title_box,
            text="  •  лише потік співрозмовника",
            font=("Arial", 13),
            text_color="#9AA5B4",
        ).pack(side="left", padx=(6, 0))

        pills_frame = ctk.CTkFrame(header_frame, fg_color="transparent")
        pills_frame.grid(row=0, column=1, sticky="e", padx=12, pady=8)

        self.status_pills = {}
        for idx, (key, title) in enumerate(
            [
                ("audio", "Динаміки"),
                ("whisper", "Whisper"),
                ("gemini", "Gemini"),
            ]
        ):
            pill = ctk.CTkFrame(pills_frame, corner_radius=8, fg_color="#2B2F36")
            pill.grid(row=0, column=idx, padx=4)
            lbl = ctk.CTkLabel(
                pill,
                text=f"{title}: Ініціалізація...",
                font=("Arial", 12, "bold"),
                text_color="#9AA5B4",
                padx=10,
                pady=5,
            )
            lbl.pack()
            self.status_pills[key] = (pill, lbl, title)

        # 2. Панель швидких дій
        toolbar = ctk.CTkFrame(self.root, corner_radius=10)
        toolbar.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 8))
        toolbar.grid_columnconfigure(5, weight=1)

        self.pause_button = ctk.CTkButton(
            toolbar,
            text="Пауза",
            width=120,
            state="disabled",
            command=self.toggle_pause,
        )
        self.pause_button.grid(row=0, column=0, padx=(10, 6), pady=8)

        self.respond_button = ctk.CTkButton(
            toolbar,
            text="Відповісти зараз",
            width=155,
            state="disabled",
            command=self.request_manual_response,
        )
        self.respond_button.grid(row=0, column=1, padx=6, pady=8)

        self.copy_answer_button = ctk.CTkButton(
            toolbar,
            text="Копіювати відповідь",
            width=160,
            fg_color="#2F3B4C",
            hover_color="#3B4B61",
            command=self.copy_response,
        )
        self.copy_answer_button.grid(row=0, column=2, padx=6, pady=8)

        self.clear_button = ctk.CTkButton(
            toolbar,
            text="Очистити",
            width=105,
            fg_color="#3A2D2D",
            hover_color="#523C3C",
            command=self.clear_context,
        )
        self.clear_button.grid(row=0, column=3, padx=6, pady=8)

        auto_box = ctk.CTkCheckBox(
            toolbar,
            text="Авто-відповідь",
            variable=self.auto_respond_var,
            command=self.on_auto_toggle,
        )
        auto_box.grid(row=0, column=4, padx=(14, 8), pady=8)

        interval_box = ctk.CTkFrame(toolbar, fg_color="transparent")
        interval_box.grid(row=0, column=5, sticky="w", padx=6, pady=8)

        self.interval_label = ctk.CTkLabel(
            interval_box,
            text="Затримка: 1 с",
            font=("Arial", 12),
            text_color="#C7D0DC",
        )
        self.interval_label.pack(side="left", padx=(0, 8))

        self.interval_slider = ctk.CTkSlider(
            interval_box,
            from_=0,
            to=5,
            number_of_steps=5,
            width=120,
            command=self.on_interval_change,
        )
        self.interval_slider.set(self.response_interval)
        self.interval_slider.pack(side="left")

        self.logs_button = ctk.CTkButton(
            toolbar,
            text="Логи (0)",
            width=130,
            fg_color="#2A2F38",
            hover_color="#38404D",
            command=self.toggle_logs,
        )
        self.logs_button.grid(row=0, column=6, padx=(6, 10), pady=8, sticky="e")

        # 3. Основна робоча область (ліворуч: транскрипт, праворуч: відповідь Gemini)
        workspace = ctk.CTkFrame(self.root, fg_color="transparent")
        workspace.grid(row=2, column=0, sticky="nsew", padx=14, pady=(0, 10))
        workspace.grid_columnconfigure(0, weight=4)
        workspace.grid_columnconfigure(1, weight=6)
        workspace.grid_rowconfigure(0, weight=1)

        # Ліва картка: почуте від співрозмовника
        transcript_card = ctk.CTkFrame(workspace, corner_radius=10)
        transcript_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        transcript_card.grid_columnconfigure(0, weight=1)
        transcript_card.grid_rowconfigure(1, weight=1)

        transcript_header = ctk.CTkFrame(transcript_card, fg_color="transparent")
        transcript_header.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        transcript_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            transcript_header,
            text="Почуте (Співрозмовник)",
            font=("Arial", 15, "bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            transcript_header,
            text="Копіювати",
            width=86,
            height=26,
            font=("Arial", 12),
            fg_color="#2F3B4C",
            hover_color="#3B4B61",
            command=self.copy_transcript,
        ).grid(row=0, column=1, sticky="e")

        self.transcript_textbox = ctk.CTkTextbox(
            transcript_card,
            font=("Arial", 17),
            text_color="#FFFCF2",
            wrap="word",
        )
        self.transcript_textbox.grid(row=1, column=0, sticky="nsew", padx=10, pady=(2, 10))

        # Права картка: підказка Gemini
        response_card = ctk.CTkFrame(workspace, corner_radius=10)
        response_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        response_card.grid_columnconfigure(0, weight=1)
        response_card.grid_rowconfigure(1, weight=1)

        response_header = ctk.CTkFrame(response_card, fg_color="transparent")
        response_header.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        response_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            response_header,
            text="Підказка Gemini",
            font=("Arial", 15, "bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self.gemini_detail_label = ctk.CTkLabel(
            response_header,
            text="Ініціалізація...",
            font=("Arial", 12),
            text_color="#9AA5B4",
            anchor="e",
        )
        self.gemini_detail_label.grid(row=0, column=1, sticky="e")

        self.response_textbox = ctk.CTkTextbox(
            response_card,
            font=("Arial", 18),
            text_color="#89B4FA",
            wrap="word",
        )
        self.response_textbox.grid(row=1, column=0, sticky="nsew", padx=10, pady=(2, 10))

        # 4. Висувна панель логів у реальному часі (прихована за замовчуванням)
        self.log_drawer = ctk.CTkFrame(self.root, corner_radius=10)
        self.log_drawer.grid(row=3, column=0, sticky="ew", padx=14, pady=(0, 12))
        self.log_drawer.grid_columnconfigure(0, weight=1)
        self.log_drawer.grid_rowconfigure(1, weight=1)

        log_header = ctk.CTkFrame(self.log_drawer, fg_color="transparent")
        log_header.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))
        log_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            log_header,
            text="Логи процесів у реальному часі",
            font=("Arial", 13, "bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkCheckBox(
            log_header,
            text="Автопрокрутка",
            variable=self.auto_scroll_logs,
            font=("Arial", 12),
        ).grid(row=0, column=1, padx=10)

        ctk.CTkButton(
            log_header,
            text="Копіювати логи",
            width=120,
            height=26,
            font=("Arial", 12),
            fg_color="#2F3B4C",
            hover_color="#3B4B61",
            command=self.copy_logs,
        ).grid(row=0, column=2, padx=4)

        ctk.CTkButton(
            log_header,
            text="Очистити логи",
            width=115,
            height=26,
            font=("Arial", 12),
            fg_color="#3A2D2D",
            hover_color="#523C3C",
            command=self.clear_log_view,
        ).grid(row=0, column=3, padx=(4, 0))

        self.log_textbox = ctk.CTkTextbox(
            self.log_drawer,
            height=170,
            font=("Consolas", 12),
            text_color="#D1D5DB",
            wrap="none",
        )
        self.log_textbox.grid(row=1, column=0, sticky="nsew", padx=10, pady=(2, 10))
        self.log_textbox.tag_config("WARNING", foreground="#FCD34D")
        self.log_textbox.tag_config("ERROR", foreground="#FCA5A5")
        self.log_textbox.tag_config("INFO", foreground="#D1D5DB")
        self.log_drawer.grid_remove()

        self._set_textbox_text(self.transcript_textbox, "Триває запуск аудіо та локальної моделі Whisper...")
        self._set_textbox_text(self.response_textbox, "Очікую на завершення ініціалізації та першу фразу співрозмовника...")

    def _initialize_pipeline(self):
        try:
            speaker_recorder = AudioRecorder.DefaultSpeakerRecorder()
            speaker_recorder.record_into_queue(self.speaker_queue)
            self.speaker_recorder = speaker_recorder

            model = TranscriberModels.get_model(self.mode)
            transcriber = AudioTranscriber(None, speaker_recorder.source, model)
            self.transcriber = transcriber

            set_status("gemini", "Підключення...", "busy")
            responder = GeminiResponder(response_interval=self.response_interval)
            responder.set_auto_respond(self.auto_respond_var.get())
            self.responder = responder

            threading.Thread(
                target=transcriber.transcribe_audio_queue,
                args=(self.speaker_queue,),
                daemon=True,
            ).start()

            threading.Thread(
                target=responder.respond_to_transcriber,
                args=(transcriber,),
                daemon=True,
            ).start()

            log_info("Система", "Усі модулі готові до роботи.")
            self.root.after(0, self._on_pipeline_ready)
        except Exception as e:
            log_error("Система", f"Критична помилка ініціалізації: {e}")
            set_status("whisper", "Помилка запуску", "error")

    def _on_pipeline_ready(self):
        self.pause_button.configure(state="normal")
        self.respond_button.configure(state="normal")
        if self._last_transcript is None:
            self._set_textbox_text(self.transcript_textbox, "Очікую мовлення співрозмовника...")

    def _set_textbox_text(self, textbox: ctk.CTkTextbox, text: str):
        textbox.delete("0.0", "end")
        textbox.insert("0.0", text)

    def _schedule_ui_refresh(self):
        self._refresh_ui()
        self.root.after(100, self._schedule_ui_refresh)

    def _refresh_ui(self):
        # Оновлення індикаторів процесів
        statuses = get_statuses()
        for key, (pill, lbl, title) in self.status_pills.items():
            st = statuses.get(key, {"text": "—", "kind": "idle"})
            bg, fg = STATUS_STYLES.get(st["kind"], STATUS_STYLES["idle"])
            pill.configure(fg_color=bg)
            lbl.configure(text=f"{title}: {st['text']}", text_color=fg)

        # Оновлення транскрипту
        if self.transcriber is not None:
            transcript_string = self.transcriber.get_transcript()
            display_transcript = transcript_string if transcript_string else "Очікую мовлення співрозмовника..."
            if display_transcript != self._last_transcript:
                self._set_textbox_text(self.transcript_textbox, display_transcript)
                self._last_transcript = display_transcript

        # Оновлення потокової відповіді та статусу Gemini
        if self.responder is not None:
            response_string = self.responder.get_response()
            if response_string != self._last_response:
                self._set_textbox_text(self.response_textbox, response_string)
                self._last_response = response_string
            self.gemini_detail_label.configure(text=self.responder.get_status())

        # Оновлення логів у реальному часі
        new_logs, latest_seq = get_logs_since(self._last_log_seq)
        if new_logs:
            self._last_log_seq = latest_seq
            self._total_log_count += len(new_logs)
            for _, level, line in new_logs:
                if level == "ERROR":
                    self._error_log_count += 1
                self.log_textbox.insert("end", line + "\n", level)
            if self.auto_scroll_logs.get():
                self.log_textbox.see("end")
            self._update_logs_button_label()

    def _update_logs_button_label(self):
        prefix = "Сховати логи" if self.logs_visible else "Логи"
        if self._error_log_count > 0:
            self.logs_button.configure(
                text=f"{prefix} ({self._total_log_count} • !{self._error_log_count})",
                fg_color="#521B1B",
                hover_color="#6B2424",
            )
        else:
            self.logs_button.configure(
                text=f"{prefix} ({self._total_log_count})",
                fg_color="#2A2F38",
                hover_color="#38404D",
            )

    def toggle_pause(self):
        if self.transcriber is None:
            return
        self.paused = not self.paused
        self.transcriber.set_paused(self.paused)
        self.pause_button.configure(
            text="Продовжити" if self.paused else "Пауза",
            fg_color="#5C4415" if self.paused else ctk.ThemeManager.theme["CTkButton"]["fg_color"],
        )

    def request_manual_response(self):
        if self.responder is not None:
            self.responder.request_manual_response()

    def clear_context(self):
        if self.transcriber is not None:
            self.transcriber.clear_transcript_data()
        if self.responder is not None:
            self.responder.clear_response()
        with self.speaker_queue.mutex:
            self.speaker_queue.queue.clear()
        self._last_transcript = None
        self._last_response = None
        self._set_textbox_text(self.transcript_textbox, "Очікую мовлення співрозмовника...")
        self._set_textbox_text(self.response_textbox, "Очікую на репліку співрозмовника для підказки...")

    def on_auto_toggle(self):
        if self.responder is not None:
            self.responder.set_auto_respond(self.auto_respond_var.get())

    def on_interval_change(self, value):
        seconds = int(round(value))
        self.response_interval = float(seconds)
        self.interval_label.configure(text=f"Затримка: {seconds} с")
        if self.responder is not None:
            self.responder.update_response_interval(seconds)

    def toggle_logs(self):
        self.logs_visible = not self.logs_visible
        if self.logs_visible:
            self.log_drawer.grid()
            self.log_textbox.see("end")
        else:
            self.log_drawer.grid_remove()
        self._update_logs_button_label()

    def copy_response(self):
        text = self.response_textbox.get("0.0", "end").strip()
        if text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.copy_answer_button.configure(text="Скопійовано ✓")
            if self._copy_reset_after_id is not None:
                self.root.after_cancel(self._copy_reset_after_id)
            self._copy_reset_after_id = self.root.after(
                1500,
                lambda: self.copy_answer_button.configure(text="Копіювати відповідь"),
            )

    def copy_transcript(self):
        text = self.transcript_textbox.get("0.0", "end").strip()
        if text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            log_info("UI", "Транскрипт скопійовано до буфера обміну.")

    def copy_logs(self):
        text = get_all_logs_text()
        if text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            log_info("UI", "Логи скопійовано до буфера обміну.")

    def clear_log_view(self):
        clear_logs()
        self.log_textbox.delete("0.0", "end")
        self._total_log_count = 0
        self._error_log_count = 0
        self._update_logs_button_label()

    def on_close(self):
        if self.speaker_recorder is not None:
            self.speaker_recorder.stop()
        self.root.destroy()


def resolve_model_mode(argv):
    if "--gemini" in argv or "--api" in argv:
        return "gemini"
    if "--openai" in argv:
        return "openai"
    if "--local" in argv:
        return "local"
    return "local"


def main():
    mode = resolve_model_mode(sys.argv)
    root = ctk.CTk()
    EcouteApp(root, mode)
    root.mainloop()


if __name__ == "__main__":
    main()
