"""
Hotkeys plugin — registers global keyboard shortcuts.
Win+0 always closes all apps except whitelist.
"""

import json
import threading
from core.plugin_base import PluginBase


class Plugin(PluginBase):
    name = 'hotkeys'
    version = '1.0.0'
    description = 'Global hotkey manager'

    def __init__(self, engine):
        super().__init__(engine)
        self._lock = threading.Lock()
        self._registered = []

    def on_load(self):
        self.subscribe('config.updated', self._on_config_updated)
        self._register_all()
        self.logger.info('Hotkeys plugin loaded.')

    def on_unload(self):
        self.bus.unsubscribe('config.updated', self._on_config_updated)
        self._unregister_all()

    def _on_config_updated(self, config: dict):
        with self._lock:
            self._unregister_all()
            self._register_all()

    def _unregister_all(self):
        try:
            import keyboard
            for trigger in self._registered:
                try:
                    keyboard.remove_hotkey(trigger)
                except Exception:
                    pass
        except ImportError:
            pass
        self._registered.clear()

    def _register_all(self):
        try:
            import keyboard
        except ImportError:
            self.logger.error('keyboard library not installed.')
            return

        # Win+0 — close all except whitelist
        try:
            keyboard.add_hotkey('win+0', lambda: self.emit('app.close_all'))
            self._registered.append('win+0')
            self.logger.info('Registered: Win+0 -> close all')
        except Exception as e:
            self.logger.error(f'Failed to register Win+0: {e}')

        config = self.engine.config

        # Individual hotkeys
        for item in config.get('hotkeys', []):
            path    = item.get('path', '').strip()
            trigger = item.get('trigger', '').strip()
            if not path or not trigger:
                continue
            try:
                keyboard.add_hotkey(trigger, lambda p=path: self.emit('app.launch', path=p))
                self._registered.append(trigger)
                self.logger.info(f'Registered: "{trigger}" -> {path}')
            except Exception as e:
                self.logger.error(f'Failed to register "{trigger}": {e}')

        # Class hotkeys
        for cls in config.get('classes', []):
            trigger  = cls.get('trigger', '').strip()
            class_id = cls.get('id', '').strip()
            if not trigger or not class_id:
                continue
            try:
                keyboard.add_hotkey(trigger, lambda cid=class_id: self.emit('app.launch', path='__class__' + cid))
                self._registered.append(trigger)
                self.logger.info(f'Registered class: "{trigger}" -> {class_id}')
            except Exception as e:
                self.logger.error(f'Failed to register class hotkey "{trigger}": {e}')

        # Macro hotkeys
        for macro in config.get('macros', []):
            trigger = macro.get('trigger', '').strip()
            name    = macro.get('name', '').strip()
            if not trigger or not name:
                continue
            try:
                keyboard.add_hotkey(trigger, lambda n=name: self.emit('macro.run', name=n))
                self._registered.append(trigger)
                self.logger.info(f'Registered macro: "{trigger}" -> {name}')
            except Exception as e:
                self.logger.error(f'Failed to register macro hotkey "{trigger}": {e}')
