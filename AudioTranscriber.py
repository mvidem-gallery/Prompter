import wave
import os
import threading
import tempfile
import time
import custom_speech_recognition as sr
import io
from datetime import timedelta
import pyaudiowpatch as pyaudio
from heapq import merge
from AppLogger import log_error, log_info, set_status

PHRASE_TIMEOUT = 2.2
MAX_PHRASES = 20
MAX_PHRASE_SECONDS = 12
MIC_SPEAKER_LABEL = "Ви"
REMOTE_SPEAKER_LABEL = "Співрозмовник"


class AudioTranscriber:
    def __init__(self, mic_source, speaker_source, model):
        self._lock = threading.Lock()
        self.transcript_data = {MIC_SPEAKER_LABEL: [], REMOTE_SPEAKER_LABEL: []}
        self.transcript_changed_event = threading.Event()
        self.audio_model = model
        self.paused = False
        self.audio_sources = {}

        if mic_source is not None:
            self.audio_sources[MIC_SPEAKER_LABEL] = {
                "sample_rate": mic_source.SAMPLE_RATE,
                "sample_width": mic_source.SAMPLE_WIDTH,
                "channels": mic_source.channels,
                "last_sample": bytes(),
                "last_spoken": None,
                "new_phrase": True,
                "process_data_func": self.process_mic_data,
            }

        if speaker_source is not None:
            self.audio_sources[REMOTE_SPEAKER_LABEL] = {
                "sample_rate": speaker_source.SAMPLE_RATE,
                "sample_width": speaker_source.SAMPLE_WIDTH,
                "channels": speaker_source.channels,
                "last_sample": bytes(),
                "last_spoken": None,
                "new_phrase": True,
                "process_data_func": self.process_speaker_data,
            }

    def set_paused(self, paused: bool):
        with self._lock:
            self.paused = bool(paused)
        if self.paused:
            set_status("audio", "На паузі", "warn")
            set_status("whisper", "На паузі", "warn")
            log_info("Система", "Прослуховування та розпізнавання призупинено.")
        else:
            set_status("audio", "Слухає динаміки", "ok")
            set_status("whisper", "Очікує мовлення", "ok")
            log_info("Система", "Прослуховування та розпізнавання відновлено.")

    def _drain_queue(self, q):
        import queue
        items = []
        if q is None:
            return items
        while True:
            try:
                items.append(q.get_nowait())
            except queue.Empty:
                break
        return items

    def transcribe_audio_queue(self, speaker_queue, mic_queue=None):
        log_info("Транскрибатор", "Потік розпізнавання аудіо запущено.")

        while True:
            with self._lock:
                is_paused = self.paused

            if is_paused:
                self._drain_queue(mic_queue)
                self._drain_queue(speaker_queue)
                threading.Event().wait(0.15)
                continue

            pending_transcriptions = []

            mic_data = []
            if mic_queue is not None and MIC_SPEAKER_LABEL in self.audio_sources:
                for data, time_spoken in self._drain_queue(mic_queue):
                    self.update_last_sample_and_phrase_status(MIC_SPEAKER_LABEL, data, time_spoken)
                    mic_data.append((data, time_spoken))

            speaker_data = []
            if speaker_queue is not None and REMOTE_SPEAKER_LABEL in self.audio_sources:
                for data, time_spoken in self._drain_queue(speaker_queue):
                    self.update_last_sample_and_phrase_status(REMOTE_SPEAKER_LABEL, data, time_spoken)
                    speaker_data.append((data, time_spoken))

            if mic_data:
                self._process_source_batch(MIC_SPEAKER_LABEL, mic_data, pending_transcriptions)

            if speaker_data:
                self._process_source_batch(REMOTE_SPEAKER_LABEL, speaker_data, pending_transcriptions)

            if pending_transcriptions:
                pending_transcriptions.sort(key=lambda x: x[2])
                for who_spoke, text, time_spoken in pending_transcriptions:
                    self.update_transcript(who_spoke, text, time_spoken)

                self.transcript_changed_event.set()

            threading.Event().wait(0.05)

    def _process_source_batch(self, label, batch_data, pending_transcriptions):
        source_info = self.audio_sources[label]
        path = None
        try:
            set_status("whisper", "Розпізнавання...", "busy")
            t0 = time.time()
            if hasattr(self.audio_model, "transcribe_pcm"):
                text = self.audio_model.transcribe_pcm(
                    source_info["last_sample"],
                    source_info["sample_rate"],
                    source_info["sample_width"],
                    source_info["channels"],
                )
            else:
                fd, path = tempfile.mkstemp(suffix=".wav")
                os.close(fd)
                source_info["process_data_func"](source_info["last_sample"], path)
                text = self.audio_model.get_transcription(path)

            elapsed = time.time() - t0
            if text and text.lower() != "you":
                latest_time = max(time for _, time in batch_data)
                pending_transcriptions.append((label, text, latest_time))
                preview = text if len(text) <= 80 else text[:77] + "..."
                log_info("Whisper", f"Розпізнано ({elapsed:.2f} с): «{preview}»")
                set_status("whisper", f"Готово ({elapsed:.1f} с)", "ok")
            else:
                set_status("whisper", "Очікує мовлення", "ok")
        except Exception as e:
            log_error("Транскрибатор", f"Помилка обробки для «{label}»: {e}")
            set_status("whisper", "Помилка розпізнавання", "error")
        finally:
            if path and os.path.exists(path):
                os.unlink(path)

    def update_last_sample_and_phrase_status(self, who_spoke, data, time_spoken):
        source_info = self.audio_sources[who_spoke]
        max_bytes = (
            source_info["sample_rate"]
            * source_info["sample_width"]
            * source_info["channels"]
            * MAX_PHRASE_SECONDS
        )
        if (
            (source_info["last_spoken"] and time_spoken - source_info["last_spoken"] > timedelta(seconds=PHRASE_TIMEOUT))
            or len(source_info["last_sample"]) >= max_bytes
        ):
            source_info["last_sample"] = bytes()
            source_info["new_phrase"] = True
        else:
            source_info["new_phrase"] = False

        source_info["last_sample"] += data
        source_info["last_spoken"] = time_spoken

    def process_mic_data(self, data, temp_file_name):
        audio_data = sr.AudioData(
            data,
            self.audio_sources[MIC_SPEAKER_LABEL]["sample_rate"],
            self.audio_sources[MIC_SPEAKER_LABEL]["sample_width"],
        )
        wav_data = io.BytesIO(audio_data.get_wav_data())
        with open(temp_file_name, "w+b") as f:
            f.write(wav_data.read())

    def process_speaker_data(self, data, temp_file_name):
        with wave.open(temp_file_name, "wb") as wf:
            wf.setnchannels(self.audio_sources[REMOTE_SPEAKER_LABEL]["channels"])
            p = pyaudio.PyAudio()
            try:
                wf.setsampwidth(p.get_sample_size(pyaudio.paInt16))
            finally:
                p.terminate()
            wf.setframerate(self.audio_sources[REMOTE_SPEAKER_LABEL]["sample_rate"])
            wf.writeframes(data)

    def update_transcript(self, who_spoke, text, time_spoken):
        with self._lock:
            source_info = self.audio_sources[who_spoke]
            transcript = self.transcript_data[who_spoke]

            if source_info["new_phrase"] or len(transcript) == 0:
                if len(transcript) > MAX_PHRASES:
                    transcript.pop(-1)
                transcript.insert(0, (f"{who_spoke}: [{text}]\n\n", time_spoken))
            else:
                transcript[0] = (f"{who_spoke}: [{text}]\n\n", time_spoken)

    def get_transcript(self):
        with self._lock:
            combined_transcript = list(
                merge(
                    self.transcript_data[MIC_SPEAKER_LABEL],
                    self.transcript_data[REMOTE_SPEAKER_LABEL],
                    key=lambda x: x[1],
                    reverse=True,
                )
            )
            combined_transcript = combined_transcript[:MAX_PHRASES]
            return "".join([t[0] for t in combined_transcript])

    def get_chronological_transcript(self, max_phrases=MAX_PHRASES):
        with self._lock:
            combined_transcript = list(
                merge(
                    self.transcript_data[MIC_SPEAKER_LABEL],
                    self.transcript_data[REMOTE_SPEAKER_LABEL],
                    key=lambda x: x[1],
                    reverse=True,
                )
            )
            combined_transcript = combined_transcript[:max_phrases]
            combined_transcript.reverse()
            return "".join([t[0] for t in combined_transcript])

    def clear_transcript_data(self):
        with self._lock:
            self.transcript_data[MIC_SPEAKER_LABEL].clear()
            self.transcript_data[REMOTE_SPEAKER_LABEL].clear()

            for source_info in self.audio_sources.values():
                source_info["last_sample"] = bytes()
                source_info["last_spoken"] = None
                source_info["new_phrase"] = True

            self.transcript_changed_event.clear()
        log_info("Транскрибатор", "Контекст транскрипту очищено.")
