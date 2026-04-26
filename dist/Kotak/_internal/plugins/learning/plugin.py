"""
Learning plugin — catches unrecognized voice commands and asks the user
what to bind them to. Stores learned associations in config.learned_commands.

Config structure:
  "learned_commands": [
    {
      "id": "lc_1234567890",
      "phrase": "включи стрим",
      "action_type": "launch" | "macro" | "event",
      "action_data": "C:\\...\\obs.exe" | "вечерний режим" | "app.close_all",
      "action_label": "OBS Studio",
      "uses": 3,
      "created_at": "2026-04-11T22:00:00"
    }
  ]
"""

import json
import datetime
from core.plugin_base import PluginBase


class Plugin(PluginBase):
    name = 'learning'
    version = '1.0.0'
    description = 'Learns new voice commands from unrecognized phrases'

    def on_load(self):
        self.subscribe('voice.unrecognized', self._on_unrecognized)
        self.logger.info('Learning plugin loaded.')

    def on_unload(self):
        self.bus.unsubscribe('voice.unrecognized', self._on_unrecognized)

    def _on_unrecognized(self, text: str):
        self.logger.info(f'Unrecognized phrase for learning: "{text}"')
        try:
            import api as api_module
            if api_module._window is None:
                return

            config = self.engine.config
            options = self._build_options(config)

            js = (
                "window.kotakUnrecognized && window.kotakUnrecognized("
                + json.dumps(text, ensure_ascii=False)
                + ", "
                + json.dumps(options, ensure_ascii=False)
                + ")"
            )
            api_module._window.evaluate_js(js)
        except Exception as e:
            self.logger.error(f'Failed to push unrecognized event: {e}')

    def _build_options(self, config: dict) -> list:
        """Build list of bindable actions for the frontend modal."""
        options = []

        # All programs from hotkeys
        for item in config.get('hotkeys', []):
            if item.get('path') and item.get('name'):
                options.append({
                    'type': 'launch',
                    'data': item['path'],
                    'label': item['name'],
                    'group': 'Программы',
                })

        # Voice programs
        for item in config.get('voice', []):
            if item.get('path') and item.get('name') and not item.get('isClass'):
                options.append({
                    'type': 'launch',
                    'data': item['path'],
                    'label': item['name'],
                    'group': 'Программы',
                })

        # Classes
        for cls in config.get('classes', []):
            options.append({
                'type': 'launch',
                'data': '__class__' + cls['id'],
                'label': f'Класс: {cls["name"]}',
                'group': 'Классы',
            })

        # Macros
        for macro in config.get('macros', []):
            if macro.get('name'):
                options.append({
                    'type': 'macro',
                    'data': macro['name'],
                    'label': f'Макрос: {macro["name"]}',
                    'group': 'Макросы',
                })

        # Search actions
        search = [
            ('search.google',  'Найти в Google'),
        ]
        for event, label in search:
            options.append({
                'type': 'search',
                'data': event,
                'label': label,
                'group': 'Поиск в интернете',
            })

        # Window management
        window = [
            ('window.close',    'Закрыть окно'),
            ('window.minimize', 'Свернуть окно'),
            ('window.maximize', 'Полный экран'),
        ]
        for event, label in window:
            options.append({
                'type': 'voice_command',
                'data': event,
                'label': label,
                'group': 'Управление окнами',
            })

        # Media
        media = [
            ('media.play_pause', 'Пауза / Продолжить'),
            ('media.next',       'Следующий трек'),
            ('media.prev',       'Предыдущий трек'),
            ('media.stop',       'Стоп'),
        ]
        for event, label in media:
            options.append({
                'type': 'voice_command',
                'data': event,
                'label': label,
                'group': 'Музыка',
            })

        # Timer
        timer = [
            ('timer.5min',  'Таймер 5 минут'),
            ('timer.10min', 'Таймер 10 минут'),
            ('timer.30min', 'Таймер 30 минут'),
        ]
        for event, label in timer:
            options.append({
                'type': 'voice_command',
                'data': event,
                'label': label,
                'group': 'Таймеры',
            })

        # System
        system = [
            ('app.close_all',    'Закрыть все программы'),
            ('system.empty_trash', 'Очистить корзину'),
            ('system.disk_space',  'Свободное место на диске'),
            ('system.view_startup','Автозагрузка'),
        ]
        for event, label in system:
            options.append({
                'type': 'event',
                'data': event,
                'label': label,
                'group': 'Система',
            })

        return options

    # ── API methods (called from frontend via api.emit_event) ─────────────────

    def save_learned_command(self, phrase: str, action_type: str, action_data: str, action_label: str):
        """Save a new learned command to config."""
        config = self.engine.config
        learned = config.get('learned_commands', [])

        # Check if phrase already exists — update instead of duplicate
        for cmd in learned:
            if cmd.get('phrase', '').lower().strip() == phrase.lower().strip():
                cmd['action_type']  = action_type
                cmd['action_data']  = action_data
                cmd['action_label'] = action_label
                self.engine.update_config(config)
                self.logger.info(f'Updated learned command: "{phrase}"')
                self.emit('log.entry', level='success', message=f'Обновлена команда: {phrase}', plugin=self.name)
                return True

        # New command
        new_cmd = {
            'id':           'lc_' + str(int(__import__('time').time() * 1000)),
            'phrase':       phrase.strip(),
            'action_type':  action_type,
            'action_data':  action_data,
            'action_label': action_label,
            'uses':         0,
            'created_at':   datetime.datetime.now().isoformat(timespec='seconds'),
        }
        learned.append(new_cmd)
        config['learned_commands'] = learned
        self.engine.update_config(config)
        self.logger.info(f'Saved learned command: "{phrase}" -> {action_type}:{action_data}')
        self.emit('log.entry', level='success', message=f'Выучена команда: {phrase} → {action_label}', plugin=self.name)
        self.emit('learning.saved', phrase=phrase, action_label=action_label)
        return True

    def delete_learned_command(self, cmd_id: str):
        """Delete a learned command by ID."""
        config = self.engine.config
        before = len(config.get('learned_commands', []))
        config['learned_commands'] = [c for c in config.get('learned_commands', []) if c.get('id') != cmd_id]
        if len(config['learned_commands']) < before:
            self.engine.update_config(config)
            self.emit('log.entry', level='warning', message=f'Удалена выученная команда', plugin=self.name)
            return True
        return False

    def update_learned_command(self, cmd_id: str, phrase: str, action_label: str):
        """Edit phrase or label of an existing learned command."""
        config = self.engine.config
        for cmd in config.get('learned_commands', []):
            if cmd.get('id') == cmd_id:
                cmd['phrase']       = phrase.strip()
                cmd['action_label'] = action_label.strip()
                self.engine.update_config(config)
                self.emit('log.entry', level='info', message=f'Изменена команда: {phrase}', plugin=self.name)
                return True
        return False
