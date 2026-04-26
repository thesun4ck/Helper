"""
Timer plugin — voice timers and delayed command execution.

Voice commands:
  "поставь таймер на десять минут" / "таймер на пять минут" / "заведи таймер на два часа"
  "через тридцать минут выключи компьютер"  — delayed command execution
  "отмени таймер" / "отмена таймера"         — cancel active timer
"""

import re
import subprocess
import threading
import winsound
from core.plugin_base import PluginBase
from core.numparse import parse_time_phrase


def _toast(title: str, body: str):
    try:
        ps = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$n = New-Object System.Windows.Forms.NotifyIcon; "
            "$n.Icon = [System.Drawing.SystemIcons]::Information; "
            f"$n.Visible = $true; "
            f"$n.ShowBalloonTip(5000, '{title}', '{body}', 'Info'); "
            "Start-Sleep -Seconds 6; "
            "$n.Dispose()"
        )
        subprocess.Popen(
            ['powershell', '-NoProfile', '-WindowStyle', 'Hidden', '-Command', ps],
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW
        )
    except Exception:
        pass


def format_seconds(seconds: int) -> str:
    if seconds < 60:
        return f'{seconds} сек'
    if seconds < 3600:
        return f'{seconds // 60} мин'
    h = seconds // 3600
    m = (seconds % 3600) // 60
    if m:
        return f'{h} ч {m} мин'
    return f'{h} ч'


_TIME_WORDS = {
    'минут', 'минута', 'минуту', 'минуты', 'мин',
    'час', 'часа', 'часов',
    'секунд', 'секунда', 'секунды', 'сек',
}

_NUM_WORDS = {
    'ноль', 'нуль',
    'один', 'одна', 'одно', 'одну',
    'два', 'две',
    'три', 'четыре', 'пять', 'шесть', 'семь', 'восемь', 'девять',
    'десять', 'одиннадцать', 'одинадцать', 'двенадцать', 'тринадцать',
    'четырнадцать', 'пятнадцать', 'шестнадцать', 'семнадцать',
    'восемнадцать', 'девятнадцать',
    'двадцать', 'тридцать', 'сорок', 'пятьдесят', 'шестьдесят',
    'семьдесят', 'восемьдесят', 'девяносто',
    'сто', 'двести', 'триста', 'четыреста', 'пятьсот', 'шестьсот',
    'семьсот', 'восемьсот', 'девятьсот',
    'тысяч', 'тысяча', 'тысячи',
    'полчаса', 'полчасика', 'полтора',
}


def _extract_delayed_command(text: str) -> str | None:
    """
    Extract the command after the time expression.
    "через тридцать минут выключи компьютер" -> "выключи компьютер"
    "через пять минут закрой всё" -> "закрой всё"
    """
    words = text.split()
    start = None

    if 'через' in words:
        idx = words.index('через')
        i = idx + 1

        while i < len(words):
            w = words[i].lower()
            if w in _NUM_WORDS or w in _TIME_WORDS or w.isdigit():
                i += 1
            else:
                start = i
                break

    if start is not None and start < len(words):
        return ' '.join(words[start:])

    for pattern in [
        r'через\s+\d+\s*(?:минут|мин|минуты|час|часа|часов|секунд|секунды|сек)\s+(.+)',
        r'через\s+\d+\s+(.+)',
    ]:
        m = re.search(pattern, text)
        if m:
            return m.group(1).strip()

    return None


class Plugin(PluginBase):
    name = 'timer'
    version = '1.1.0'
    description = 'Timers and delayed command execution'

    def __init__(self, engine):
        super().__init__(engine)
        self._timers: list[dict] = []
        self._lock = threading.Lock()
        self._counter = 0

    def on_load(self):
        self.subscribe('voice.heard', self._on_voice)
        self.logger.info('Timer plugin loaded.')

    def on_unload(self):
        self.bus.unsubscribe('voice.heard', self._on_voice)
        with self._lock:
            for t in self._timers:
                if t.get('timer') and t['timer'].is_alive():
                    t['timer'].cancel()
            self._timers.clear()

    def _on_voice(self, text: str):
        text_lower = text.lower().strip()

        if 'отмени' in text_lower and 'таймер' in text_lower:
            self._cancel_all()
            return

        if 'через' in text_lower:
            seconds = parse_time_phrase(text_lower)
            if seconds:
                command = _extract_delayed_command(text_lower)
                if command:
                    self._schedule_delayed(seconds, command)
                    return

        if 'таймер' in text_lower:
            seconds = parse_time_phrase(text_lower)
            if seconds:
                self._schedule_timer(seconds)
                return

    def _schedule_timer(self, seconds: int):
        self._counter += 1
        tid = self._counter
        label = format_seconds(seconds)

        def fire():
            with self._lock:
                self._timers = [t for t in self._timers if t['id'] != tid]
            winsound.PlaySound('SystemExclamation', winsound.SND_ALIAS)
            winsound.PlaySound('SystemExclamation', winsound.SND_ALIAS)
            winsound.PlaySound('SystemExclamation', winsound.SND_ALIAS)
            _toast('Kotak — Таймер', f'Время вышло! ({label})')
            self.logger.info(f'Timer {tid} fired!')
            self.emit('log.entry', level='info', message=f'Таймер на {label} завершён!', plugin=self.name)

        t = threading.Timer(seconds, fire)
        t.daemon = True
        t.start()
        with self._lock:
            self._timers.append({'id': tid, 'timer': t, 'label': label, 'type': 'timer'})
        self.logger.info(f'Timer set: {label}')
        self.emit('log.entry', level='info', message=f'Таймер на {label} поставлен', plugin=self.name)
        _toast('Kotak — Таймер', f'Поставлен на {label}')

    def _schedule_delayed(self, seconds: int, command: str):
        self._counter += 1
        tid = self._counter
        label = format_seconds(seconds)

        def fire():
            with self._lock:
                self._timers = [t for t in self._timers if t['id'] != tid]
            winsound.PlaySound('SystemExclamation', winsound.SND_ALIAS)
            _toast('Kotak — Отложенная команда', f'Выполняю: {command}')
            self.logger.info(f'Delayed command firing: "{command}"')
            self.emit('log.entry', level='info', message=f'Выполняю: {command}', plugin=self.name)
            self.emit('voice.heard', text=command)

        t = threading.Timer(seconds, fire)
        t.daemon = True
        t.start()
        with self._lock:
            self._timers.append({'id': tid, 'timer': t, 'label': label, 'type': 'delayed', 'command': command})
        self.logger.info(f'Delayed command set: {label} -> "{command}"')
        self.emit('log.entry', level='info', message=f'Через {label}: {command}', plugin=self.name)
        _toast('Kotak — Отложенная команда', f'Через {label}: {command}')

    def _cancel_all(self):
        with self._lock:
            count = len(self._timers)
            for t in self._timers:
                if t.get('timer') and t['timer'].is_alive():
                    t['timer'].cancel()
            self._timers.clear()
        if count:
            self.logger.info(f'Cancelled {count} timer(s)')
            self.emit('log.entry', level='info', message=f'Отменено таймеров: {count}', plugin=self.name)
        else:
            self.emit('log.entry', level='info', message='Нет активных таймеров', plugin=self.name)
