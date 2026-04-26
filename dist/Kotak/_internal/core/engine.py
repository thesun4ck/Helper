"""
Core engine — discovers, loads and manages all plugins.
"""

import os
import sys
import json
import logging
import importlib.util
from .event_bus import EventBus
from .plugin_base import PluginBase

logger = logging.getLogger('engine')


def get_config_path():
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(os.path.dirname(sys.executable), 'config.json')
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config.json')


def get_plugins_dir():
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, 'plugins')
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'plugins')


DEFAULT_CONFIG = {
    'hotkeys': [],
    'classes': [],
    'voice': [],
    'whitelist': [],
    'macros': [],
    'plugins_enabled': {},   # { plugin_name: bool }
}


class Engine:
    def __init__(self):
        self.bus = EventBus()
        self._plugins: dict[str, PluginBase] = {}
        self._config: dict = {}
        self._load_config()

    # ── Logging ───────────────────────────────────────────────────────────────

    def get_logger(self, name: str):
        return logging.getLogger(f'plugin.{name}')

    # ── Config ────────────────────────────────────────────────────────────────

    def _load_config(self):
        path = get_config_path()
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self._config = {**DEFAULT_CONFIG, **data}
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info('Config not found, creating default.')
            self._config = dict(DEFAULT_CONFIG)
            self._save_config_to_disk()

    def _save_config_to_disk(self):
        path = get_config_path()
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self._config, f, ensure_ascii=False, indent=2)

    @property
    def config(self) -> dict:
        return self._config

    def update_config(self, new_config: dict):
        """Called by the API when the frontend saves settings."""
        self._config = {**DEFAULT_CONFIG, **new_config}
        self._save_config_to_disk()
        # Notify all plugins
        self.bus.emit('config.updated', config=self._config)
        logger.info('Config updated, plugins notified.')

    # ── Plugin discovery & loading ────────────────────────────────────────────

    def load_all_plugins(self):
        """Scan the plugins/ directory and load every plugin found."""
        plugins_dir = get_plugins_dir()
        if not os.path.isdir(plugins_dir):
            logger.warning(f'Plugins directory not found: {plugins_dir}')
            return

        for entry in sorted(os.listdir(plugins_dir)):
            plugin_path = os.path.join(plugins_dir, entry)
            plugin_file = os.path.join(plugin_path, 'plugin.py')
            if os.path.isdir(plugin_path) and os.path.isfile(plugin_file):
                self._load_plugin(entry, plugin_file)

    def _load_plugin(self, folder_name: str, plugin_file: str):
        """Dynamically import a plugin module and instantiate its Plugin class."""
        # Check if disabled in config
        enabled_map = self._config.get('plugins_enabled', {})
        if enabled_map.get(folder_name) is False:
            logger.info(f'Plugin "{folder_name}" is disabled, skipping.')
            return

        try:
            spec = importlib.util.spec_from_file_location(
                f'plugins.{folder_name}', plugin_file
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            # Every plugin file must define a class named Plugin
            if not hasattr(module, 'Plugin'):
                logger.error(f'Plugin "{folder_name}" has no Plugin class, skipping.')
                return

            instance: PluginBase = module.Plugin(self)
            instance.on_load()
            self._plugins[instance.name] = instance
            logger.info(f'Loaded plugin: {instance.name} v{instance.version}')

        except Exception as e:
            logger.error(f'Failed to load plugin "{folder_name}": {e}', exc_info=True)

    def unload_all_plugins(self):
        """Call on_unload for every plugin and clear the registry."""
        for name, plugin in list(self._plugins.items()):
            try:
                plugin.on_unload()
                logger.info(f'Unloaded plugin: {name}')
            except Exception as e:
                logger.error(f'Error unloading plugin "{name}": {e}')
        self._plugins.clear()

    def get_plugin(self, name: str) -> PluginBase | None:
        return self._plugins.get(name)

    def list_plugins(self) -> list[dict]:
        return [
            {
                'name': p.name,
                'version': p.version,
                'description': p.description,
            }
            for p in self._plugins.values()
        ]

    # ── Startup / Shutdown ────────────────────────────────────────────────────

    def start(self):
        logger.info('Engine starting...')
        self.load_all_plugins()
        logger.info(f'Engine started with {len(self._plugins)} plugin(s).')

    def stop(self):
        logger.info('Engine stopping...')
        self.unload_all_plugins()
        self.bus.clear()
        logger.info('Engine stopped.')
