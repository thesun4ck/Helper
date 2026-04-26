"""
Voice plugin — listens to microphone, emits voice.heard and voice.unrecognized events.
"""

import os
import sys
import threading
import difflib
from core.plugin_base import PluginBase

WAKE_WORDS = [
    'котак', 'ко так', 'кот так', 'негр', 'плебей',
    'джарвис', 'по туго', 'залупа', 'братуха', 'об чехлах'
]
SAMPLE_RATE = 16000
CHUNK = 4000
MATCH_THRESHOLD = 0.6

SYSTEM_VOICE_COMMANDS = {
    'закрой всё':    'app.close_all',
    'закрыть всё':   'app.close_all',
    'выключи всё':   'app.close_all',
}

KNOWN_SYSTEM_KEYWORDS = {
    'стоп', 'пауз', 'продолж', 'играй', 'дальше', 'громче', 'тише',
    'громкость', 'процент', 'закрой', 'сверн', 'разверни', 'полный экран',
    'следующ', 'предыдущ', 'прокрут', 'скролл', 'клик',
    'корзин', 'автозагрузк', 'автозапуск',
    'выключи', 'перезагрузи', 'таймер',
    'найди', 'найти', 'открой', 'открыть',
    'ушёл', 'ушел', 'уходи', 'пришёл', 'пришел', 'вернулся',
}


def get_model_path():
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, 'model')
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'model')


def get_vosk_path():
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, 'vosk')
    return None


def find_real_mic(pa):
    skip = ['cable', 'vb-audio', 'virtual', 'steam streaming']
    for i in range(pa.get_device_count()):
        try:
            info = pa.get_device_info_by_index(i)
            if info.get('maxInputChannels', 0) < 1:
                continue
            if any(k in info['name'].lower() for k in skip):
                continue
            return i
        except Exception:
            continue
    return None


class Plugin(PluginBase):
    name = 'voice'
    version = '2.0.0'
    description = 'Voice recognition via Vosk + command dispatch'

    def __init__(self, engine):
        super().__init__(engine)
        self._running = False
        self._thread = None
        self._lock = threading.Lock()

    def on_load(self):
        self.subscribe('config.updated', self._on_config_updated)
        self.subscribe('voice.heard', self._dispatch)
        self._start()
        self.logger.info('Voice plugin loaded.')

    def on_unload(self):
        self.bus.unsubscribe('config.updated', self._on_config_updated)
        self.bus.unsubscribe('voice.heard', self._dispatch)
        self._stop()

    def _on_config_updated(self, config: dict):
        self._stop()
        self._start()

    # ── Command dispatch ──────────────────────────────────────────────────────

    def _dispatch(self, text: str):
        """
        Try to match text against:
        1. Learned commands (highest priority)
        2. Config voice commands
        3. Config macros (voice_trigger)
        4. System built-in commands
        If nothing matches → emit voice.unrecognized
        """
        config = self.engine.config

        # 1 — Learned commands
        best, best_item = self._best_match(text, config.get('learned_commands', []), key='phrase')
        if best >= MATCH_THRESHOLD and best_item:
            action_type = best_item.get('action_type')
            action_data = best_item.get('action_data', '')
            self.logger.info(f'Learned match: "{text}" -> {action_type}:{action_data}')
            self.emit('log.entry', level='success', message=f'Выучена команда: {text}', plugin=self.name)
            # Update usage counter
            self._increment_usage(best_item.get('id'))
            if action_type == 'launch':
                self.emit('app.launch', path=action_data)
            elif action_type == 'macro':
                self.emit('macro.run', name=action_data)
            elif action_type == 'event':
                self.emit(action_data)
            elif action_type == 'search':
                self.emit('voice.heard', text=f'найди {action_data}')
            elif action_type == 'voice_command':
                cmd_map = {
                    'window.close':    'закрой',
                    'window.minimize': 'сверни',
                    'window.maximize': 'полный экран',
                    'media.play_pause': 'пауза',
                    'media.next':      'дальше',
                    'media.prev':      'предыдущий трек',
                    'media.stop':      'стоп музыку',
                    'timer.5min':      'поставь таймер на пять минут',
                    'timer.10min':     'поставь таймер на десять минут',
                    'timer.30min':     'поставь таймер на тридцать минут',
                }
                voice_cmd = cmd_map.get(action_data, '')
                if voice_cmd:
                    self.emit('voice.heard', text=voice_cmd)
            return

        # 2 — Config voice commands
        best, best_item = self._best_match(text, config.get('voice', []), key='trigger')
        if best >= MATCH_THRESHOLD and best_item:
            path = best_item.get('path', '')
            self.logger.info(f'Voice match: "{text}" -> {path} ({best:.2f})')
            self.emit('log.entry', level='info', message=f'Голос: {text}', plugin=self.name)
            self.emit('app.launch', path=path)
            return

        # 3 — Macro voice triggers
        for macro in config.get('macros', []):
            trigger = macro.get('voice_trigger', '').lower().strip()
            if not trigger:
                continue
            if difflib.SequenceMatcher(None, text, trigger).ratio() >= MATCH_THRESHOLD:
                self.emit('macro.run', name=macro.get('name', ''))
                return

        # 4 — System built-in
        for phrase, event in SYSTEM_VOICE_COMMANDS.items():
            if difflib.SequenceMatcher(None, text, phrase).ratio() >= MATCH_THRESHOLD:
                self.emit(event)
                return

        # Nothing matched → check if a system plugin might handle it
        text_words = set(text.lower().split())
        if text_words & KNOWN_SYSTEM_KEYWORDS:
            return

        # Truly unrecognized
        self.logger.info(f'Unrecognized: "{text}"')
        self.emit('log.entry', level='warning', message=f'Не распознано: {text}', plugin=self.name)
        self.emit('voice.unrecognized', text=text)

    def _best_match(self, text, items, key='trigger'):
        best_ratio = 0.0
        best_item = None
        text = text.lower().strip()
        for item in items:
            trigger = item.get(key, '').lower().strip()
            if not trigger:
                continue
            ratio = difflib.SequenceMatcher(None, text, trigger).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_item = item
        return best_ratio, best_item

    def _increment_usage(self, cmd_id: str):
        if not cmd_id:
            return
        config = self.engine.config
        for cmd in config.get('learned_commands', []):
            if cmd.get('id') == cmd_id:
                cmd['uses'] = cmd.get('uses', 0) + 1
                self.engine.update_config(config)
                break

    # ── Mic listener ──────────────────────────────────────────────────────────

    def _start(self):
        with self._lock:
            if self._running:
                return
            if not os.path.isdir(get_model_path()):
                self.logger.warning('Vosk model not found. Voice disabled.')
                return
            self._running = True
            self._thread = threading.Thread(target=self._listen_loop, daemon=True, name='VoiceThread')
            self._thread.start()

    def _stop(self):
        with self._lock:
            self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)
        self._thread = None

    def _listen_loop(self):
        vosk_path = get_vosk_path()
        if vosk_path and os.path.isdir(vosk_path):
            try:
                os.add_dll_directory(vosk_path)
            except Exception as e:
                self.logger.error(f'vosk DLL error: {e}')

        try:
            import vosk
            import pyaudio
            import json as _json
        except ImportError as e:
            self.logger.error(f'Missing dependency: {e}')
            self._running = False
            return

        try:
            model = vosk.Model(get_model_path())
        except Exception as e:
            self.logger.error(f'Failed to load vosk model: {e}')
            self._running = False
            return

        recognizer = vosk.KaldiRecognizer(model, SAMPLE_RATE)
        pa = pyaudio.PyAudio()
        device_index = find_real_mic(pa)

        try:
            stream = pa.open(
                format=pyaudio.paInt16, channels=1, rate=SAMPLE_RATE,
                input=True, input_device_index=device_index,
                frames_per_buffer=CHUNK
            )
            stream.start_stream()
        except Exception as e:
            self.logger.error(f'Microphone error: {e}')
            pa.terminate()
            self._running = False
            return

        wake_detected = False
        self.logger.info(f'Listening for wake words: {WAKE_WORDS}')
        self.emit('log.entry', level='success', message='Голосовой ввод активен', plugin=self.name)

        while self._running:
            try:
                data = stream.read(CHUNK, exception_on_overflow=False)
            except Exception:
                continue

            if not recognizer.AcceptWaveform(data):
                continue

            result = _json.loads(recognizer.Result())
            text = result.get('text', '').lower().strip()
            if not text:
                continue

            self.logger.info(f'Heard: "{text}"')

            detected_wake = next((w for w in WAKE_WORDS if w in text), None)
            if detected_wake:
                wake_detected = True
                command_text = text.replace(detected_wake, '').strip()
                if command_text:
                    self.emit('voice.heard', text=command_text)
                    wake_detected = False
                else:
                    self.emit('voice.wake_detected')
                    self.emit('log.entry', level='info', message='Жду команду...', plugin=self.name)
            elif wake_detected:
                self.emit('voice.heard', text=text)
                wake_detected = False

        stream.stop_stream()
        stream.close()
        pa.terminate()
        self.logger.info('Voice listener stopped.')
