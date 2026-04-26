"""
Simple synchronous event bus.
Plugins communicate exclusively through events — never by importing each other.

Built-in events:
  config.updated        payload: config (dict)
  voice.heard           payload: text (str)
  voice.wake_detected   payload: -
  hotkey.triggered      payload: combo (str)
  app.launch            payload: path (str)
  app.close_all         payload: -
  macro.run             payload: name (str)
  system.volume         payload: value (int 0-100)
  log.entry             payload: level (str), message (str), plugin (str)
"""

import threading
import logging

logger = logging.getLogger('event_bus')


class EventBus:
    def __init__(self):
        self._subscribers: dict[str, list] = {}
        self._lock = threading.Lock()

    def subscribe(self, event: str, handler):
        """Register a handler for an event. handler(payload) will be called."""
        with self._lock:
            self._subscribers.setdefault(event, []).append(handler)

    def unsubscribe(self, event: str, handler):
        """Remove a previously registered handler."""
        with self._lock:
            handlers = self._subscribers.get(event, [])
            if handler in handlers:
                handlers.remove(handler)

    def emit(self, event: str, **kwargs):
        """
        Fire an event. All subscribed handlers are called synchronously
        in the order they were registered.
        """
        with self._lock:
            handlers = list(self._subscribers.get(event, []))

        for handler in handlers:
            try:
                handler(**kwargs)
            except Exception as e:
                logger.error(f'Error in handler for "{event}": {e}', exc_info=True)

    def clear(self):
        """Remove all subscriptions (used on full restart)."""
        with self._lock:
            self._subscribers.clear()
