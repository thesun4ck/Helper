"""
Base class for all Kotak plugins.
Every plugin must inherit from PluginBase and implement the methods it needs.
"""


class PluginBase:
    # Override these in your plugin
    name: str = 'unnamed_plugin'
    version: str = '1.0.0'
    description: str = ''

    def __init__(self, engine):
        """
        engine: reference to the core Engine instance.
        Use engine.bus to emit/subscribe to events.
        Use engine.config to read/write config.
        """
        self.engine = engine
        self.bus = engine.bus
        self.logger = engine.get_logger(self.name)

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def on_load(self):
        """Called once when the plugin is loaded. Subscribe to events here."""
        pass

    def on_unload(self):
        """Called when the plugin is unloaded (app shutdown or hot-reload)."""
        pass

    def on_config_updated(self, config: dict):
        """Called whenever config.json is saved. Re-read your settings here."""
        pass

    # ── Convenience helpers ───────────────────────────────────────────────────

    def emit(self, event: str, **kwargs):
        """Shortcut: publish an event on the bus."""
        self.bus.emit(event, **kwargs)

    def subscribe(self, event: str, handler):
        """Shortcut: subscribe to an event on the bus."""
        self.bus.subscribe(event, handler)
