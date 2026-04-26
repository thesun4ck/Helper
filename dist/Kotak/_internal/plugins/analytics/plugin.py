"""
Analytics plugin — tracks command usage and recognition errors.
Stores data in analytics.json next to config.json.

Tracked events:
  - command used (which phrase, what action, timestamp)
  - unrecognized phrase (what was heard, timestamp)
  - wake word detected (count)

Provides:
  - top commands
  - error patterns
  - usage over time
  - auto-suggestions based on frequency
"""

import os
import sys
import json
import threading
import datetime
from collections import Counter
from core.plugin_base import PluginBase


def _get_analytics_path():
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(os.path.dirname(sys.executable), 'analytics.json')
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'analytics.json')


def _load_analytics() -> dict:
    path = _get_analytics_path()
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {
            'commands': [],
            'errors': [],
            'wake_detections': 0,
            'total_sessions': 0,
            'session_start': None,
        }


def _save_analytics(data: dict):
    path = _get_analytics_path()
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


class Plugin(PluginBase):
    name = 'analytics'
    version = '1.0.0'
    description = 'Usage analytics: command frequency, errors, auto-suggestions'

    def __init__(self, engine):
        super().__init__(engine)
        self._data = _load_analytics()
        self._lock = threading.Lock()
        self._save_timer = None
        self._dirty = False

    def on_load(self):
        self.subscribe('voice.heard', self._on_voice)
        self.subscribe('voice.unrecognized', self._on_unrecognized)
        self.subscribe('voice.wake_detected', self._on_wake)
        self.subscribe('log.entry', self._on_log)

        self._data['total_sessions'] = self._data.get('total_sessions', 0) + 1
        self._data['session_start'] = datetime.datetime.now().isoformat(timespec='seconds')
        self._mark_dirty()
        self.logger.info('Analytics plugin loaded.')

    def on_unload(self):
        self.bus.unsubscribe('voice.heard', self._on_voice)
        self.bus.unsubscribe('voice.unrecognized', self._on_unrecognized)
        self.bus.unsubscribe('voice.wake_detected', self._on_wake)
        self.bus.unsubscribe('log.entry', self._on_log)
        self._flush()

    def _mark_dirty(self):
        self._dirty = True
        if self._save_timer and self._save_timer.is_alive():
            return
        self._save_timer = threading.Timer(5.0, self._flush)
        self._save_timer.daemon = True
        self._save_timer.start()

    def _flush(self):
        if not self._dirty:
            return
        with self._lock:
            _save_analytics(self._data)
            self._dirty = False

    def _on_voice(self, text: str):
        entry = {
            'phrase': text.lower().strip(),
            'timestamp': datetime.datetime.now().isoformat(timespec='seconds'),
        }
        with self._lock:
            self._data.setdefault('commands', []).append(entry)
            if len(self._data['commands']) > 5000:
                self._data['commands'] = self._data['commands'][-3000:]
        self._mark_dirty()

    def _on_unrecognized(self, text: str):
        entry = {
            'phrase': text.lower().strip(),
            'timestamp': datetime.datetime.now().isoformat(timespec='seconds'),
        }
        with self._lock:
            self._data.setdefault('errors', []).append(entry)
            if len(self._data['errors']) > 2000:
                self._data['errors'] = self._data['errors'][-1000:]
        self._mark_dirty()

    def _on_wake(self):
        with self._lock:
            self._data['wake_detections'] = self._data.get('wake_detections', 0) + 1
        self._mark_dirty()

    def _on_log(self, level: str, message: str, plugin: str = ''):
        if 'match' in message.lower() or 'выучена команда' in message.lower() or 'learned match' in message.lower():
            with self._lock:
                last = self._data['commands'][-1] if self._data.get('commands') else None
                if last:
                    last['matched'] = True
                    last['action'] = message
            self._mark_dirty()

    # ── API methods ────────────────────────────────────────────────────────────

    def get_stats(self) -> dict:
        with self._lock:
            data = self._data

        commands = data.get('commands', [])
        errors = data.get('errors', [])

        phrase_counts = Counter(c['phrase'] for c in commands)
        error_counts = Counter(e['phrase'] for e in errors)

        matched = [c for c in commands if c.get('matched')]
        unmatched = [c for c in commands if not c.get('matched')]

        today = datetime.datetime.now().strftime('%Y-%m-%d')
        today_cmds = [c for c in commands if c.get('timestamp', '').startswith(today)]
        today_errs = [e for e in errors if e.get('timestamp', '').startswith(today)]

        last_7_days = []
        for i in range(6, -1, -1):
            d = (datetime.datetime.now() - datetime.timedelta(days=i)).strftime('%Y-%m-%d')
            day_cmds = [c for c in commands if c.get('timestamp', '').startswith(d)]
            day_errs = [e for e in errors if e.get('timestamp', '').startswith(d)]
            last_7_days.append({
                'date': d,
                'commands': len(day_cmds),
                'errors': len(day_errs),
            })

        suggestions = self._build_suggestions(phrase_counts, error_counts)

        return {
            'total_commands': len(commands),
            'total_matched': len(matched),
            'total_unmatched': len(unmatched),
            'total_errors': len(errors),
            'today_commands': len(today_cmds),
            'today_errors': len(today_errs),
            'wake_detections': data.get('wake_detections', 0),
            'total_sessions': data.get('total_sessions', 0),
            'top_commands': phrase_counts.most_common(20),
            'top_errors': error_counts.most_common(10),
            'last_7_days': last_7_days,
            'suggestions': suggestions,
        }

    @staticmethod
    def _build_suggestions(phrase_counts: Counter, error_counts: Counter) -> list:
        suggestions = []
        for phrase, count in error_counts.most_common(5):
            if count >= 2:
                suggestions.append({
                    'type': 'bind_error',
                    'phrase': phrase,
                    'reason': f'Фраза "{phrase}" не распознана {count} раз — привяжите к действию',
                })

        for phrase, count in phrase_counts.most_common(10):
            if count >= 5:
                suggestions.append({
                    'type': 'hotkey_suggestion',
                    'phrase': phrase,
                    'reason': f'Команда "{phrase}" используется часто ({count} раз) — добавьте горячую клавишу',
                })

        return suggestions

    def clear_stats(self):
        with self._lock:
            self._data = {
                'commands': [],
                'errors': [],
                'wake_detections': 0,
                'total_sessions': 0,
                'session_start': None,
            }
        self._mark_dirty()
        self._flush()
