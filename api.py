import os
import logging

logger = logging.getLogger('api')

_window = None

def set_window(window):
    global _window
    _window = window


def push_log(message: str, level: str = 'info'):
    if _window is None:
        return
    try:
        safe_msg = message.replace("'", "\\'").replace('\n', ' ')
        safe_lvl = level.replace("'", "\\'")
        _window.evaluate_js(
            f"window.kotakAddLog && window.kotakAddLog('{safe_msg}', '{safe_lvl}')"
        )
    except Exception as e:
        logger.debug(f'push_log failed: {e}')


class Api:
    def __init__(self, engine):
        self.engine = engine
        self.engine.bus.subscribe('log.entry', self._on_log_entry)

    def _on_log_entry(self, level: str, message: str, plugin: str = ''):
        prefix = f'[{plugin}] ' if plugin else ''
        push_log(prefix + message, level)

    # ── File dialog ───────────────────────────────────────────────────────────

    def open_file_dialog(self):
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.wm_attributes('-topmost', True)
        path = filedialog.askopenfilename(
            title='Выберите программу',
            filetypes=[('Исполняемые файлы', '*.exe'), ('Все файлы', '*.*')]
        )
        root.destroy()
        if not path:
            return None
        path = os.path.normpath(path)
        filename = os.path.basename(path)
        raw = os.path.splitext(filename)[0].replace('-', ' ').replace('_', ' ')
        name = raw[0].upper() + raw[1:] if raw else filename
        return {'name': name, 'path': path}

    # ── Config ────────────────────────────────────────────────────────────────

    def get_config(self):
        return self.engine.config

    def save_config(self, config):
        try:
            self.engine.update_config(config)
            return True
        except Exception as e:
            logger.error(f'save_config failed: {e}')
            return False

    # ── Plugins ───────────────────────────────────────────────────────────────

    def get_plugins(self):
        return self.engine.list_plugins()

    def emit_event(self, event: str, payload: dict = None):
        try:
            self.engine.bus.emit(event, **(payload or {}))
            return True
        except Exception as e:
            logger.error(f'emit_event error: {e}')
            return False

    # ── Learning ──────────────────────────────────────────────────────────────

    def save_learned_command(self, phrase: str, action_type: str, action_data: str, action_label: str):
        """Called from frontend when user binds an unrecognized phrase to an action."""
        plugin = self.engine.get_plugin('learning')
        if plugin:
            return plugin.save_learned_command(phrase, action_type, action_data, action_label)
        return False

    def delete_learned_command(self, cmd_id: str):
        plugin = self.engine.get_plugin('learning')
        if plugin:
            return plugin.delete_learned_command(cmd_id)
        return False

    def update_learned_command(self, cmd_id: str, phrase: str, action_label: str):
        plugin = self.engine.get_plugin('learning')
        if plugin:
            return plugin.update_learned_command(cmd_id, phrase, action_label)
        return False

    def get_binding_options(self):
        """Get all available actions the user can bind a phrase to."""
        plugin = self.engine.get_plugin('learning')
        if plugin:
            return plugin._build_options(self.engine.config)
        return []

    # ── Analytics ──────────────────────────────────────────────────────────────

    def get_analytics(self):
        plugin = self.engine.get_plugin('analytics')
        if plugin:
            return plugin.get_stats()
        return {}

    def clear_analytics(self):
        plugin = self.engine.get_plugin('analytics')
        if plugin:
            plugin.clear_stats()
            return True
        return False
