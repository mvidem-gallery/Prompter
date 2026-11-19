import custom_speech_recognition as sr
import pyaudiowpatch as pyaudio
from datetime import datetime
from AppLogger import log_error, log_info, set_status

RECORD_TIMEOUT = 2.5
ENERGY_THRESHOLD = 1000
DYNAMIC_ENERGY_THRESHOLD = False
PAUSE_THRESHOLD = 0.5
NON_SPEAKING_DURATION = 0.3


class BaseRecorder:
    def __init__(self, source):
        self.recorder = sr.Recognizer()
        self.recorder.energy_threshold = ENERGY_THRESHOLD
        self.recorder.dynamic_energy_threshold = DYNAMIC_ENERGY_THRESHOLD
        self.recorder.pause_threshold = PAUSE_THRESHOLD
        self.recorder.non_speaking_duration = NON_SPEAKING_DURATION

        if source is None:
            raise ValueError("Джерело аудіо не може бути None")

        self.source = source
        self._stop_listening = None

    def adjust_for_noise(self, device_name, msg):
        log_info("Аудіо", f"Калібрування фонового шуму для «{device_name}». {msg}")
        set_status("audio", "Калібрування шуму...", "busy")
        with self.source:
            self.recorder.adjust_for_ambient_noise(self.source, duration=0.5)
        log_info("Аудіо", f"Калібрування шуму для «{device_name}» завершено.")

    def record_into_queue(self, audio_queue):
        def record_callback(_, audio: sr.AudioData) -> None:
            data = audio.get_raw_data()
            audio_queue.put((data, datetime.utcnow()))

        self._stop_listening = self.recorder.listen_in_background(
            self.source,
            record_callback,
            phrase_time_limit=RECORD_TIMEOUT,
        )
        log_info("Аудіо", "Фоновий запис аудіопотоку запущено.")

    def stop(self):
        if self._stop_listening is not None:
            self._stop_listening(wait_for_stop=False)
            self._stop_listening = None
            log_info("Аудіо", "Запис аудіопотоку зупинено.")


class DefaultMicRecorder(BaseRecorder):
    def __init__(self):
        super().__init__(source=sr.Microphone(sample_rate=16000))
        self.adjust_for_noise("Мікрофон за замовчуванням", "Будь ласка, скажіть щось у мікрофон...")


class DefaultSpeakerRecorder(BaseRecorder):
    def __init__(self):
        set_status("audio", "Пошук динаміків...", "busy")
        with pyaudio.PyAudio() as p:
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])

            if not default_speakers["isLoopbackDevice"]:
                for loopback in p.get_loopback_device_info_generator():
                    if default_speakers["name"] in loopback["name"]:
                        default_speakers = loopback
                        break
                else:
                    log_error("Аудіо", "Не знайдено loopback-пристрій для системних динаміків.")
                    set_status("audio", "Loopback не знайдено", "error")
                    raise RuntimeError("Не знайдено loopback-пристрій для системних динаміків.")

        sample_rate = int(default_speakers["defaultSampleRate"])
        channels = default_speakers["maxInputChannels"]
        self.device_name = default_speakers["name"]
        log_info(
            "Аудіо",
            f"Обрано пристрій: {self.device_name} ({sample_rate} Гц, {channels} кан.).",
        )

        source = sr.Microphone(
            speaker=True,
            device_index=default_speakers["index"],
            sample_rate=sample_rate,
            chunk_size=pyaudio.get_sample_size(pyaudio.paInt16),
            channels=channels,
        )
        super().__init__(source=source)
        self.adjust_for_noise("Динаміки за замовчуванням", "Очікую фоновий рівень звуку...")
        set_status("audio", f"Слухає ({sample_rate // 1000} кГц)", "ok")
