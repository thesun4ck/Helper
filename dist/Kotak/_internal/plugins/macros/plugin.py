"""
Macros plugin — executes chains of actions.

A macro in config.json looks like:
{
  "name": "вечерний режим",
  "trigger": "ctrl+alt+e",
  "voice_trigger": "вечерний режим",
  "steps": [
    { "action": "launch", "path": "C:\\...\\Discord.exe" },
    { "action": "launch", "path": "C:\\...\\Spotify.exe" },
    { "action": "volume", "value": 30 },
    { "action": "close_all" }
  ]
}
"""

import time
import threading
from core.plugin_base import PluginBase


class Plugin(PluginBase):
    name = 'macros'
    version = '1.0.0'
    description = 'Macro chains — execute multiple actions in sequence'

    def on_load(self):
        self.subscribe('macro.run', self._on_macro_run)
        self.logger.info('Macros plugin loaded.')

    def on_unload(self):
        self.bus.unsubscribe('macro.run', self._on_macro_run)

    def _on_macro_run(self, name: str):
        macros = self.engine.config.get('macros', [])
        macro = next((m for m in macros if m.get('name') == name), None)
        if not macro:
            self.logger.error(f'Macro not found: "{name}"')
            return
        # Run in a thread so it doesn't block event bus
        threading.Thread(
            target=self._execute, args=(macro,), daemon=True
        ).start()

    def _execute(self, macro: dict):
        name = macro.get('name', 'unnamed')
        steps = macro.get('steps', [])
        self.logger.info(f'Running macro "{name}" ({len(steps)} steps)')
        self.emit('log.entry', level='info', message=f'Macro started: {name}', plugin=self.name)

        for i, step in enumerate(steps):
            action = step.get('action', '')
            try:
                if action == 'launch':
                    self.emit('app.launch', path=step.get('path', ''))

                elif action == 'close_all':
                    self.emit('app.close_all')

                elif action == 'volume':
                    self.emit('system.volume', value=int(step.get('value', 50)))

                elif action == 'wait':
                    time.sleep(float(step.get('seconds', 1)))

                elif action == 'hotkey':
                    import keyboard
                    keyboard.send(step.get('keys', ''))

                else:
                    self.logger.warning(f'Unknown macro action: "{action}"')

                # Small delay between steps unless it's a wait step
                if action != 'wait':
                    time.sleep(0.3)

            except Exception as e:
                self.logger.error(f'Macro "{name}" step {i} failed: {e}')
                self.emit('log.entry', level='error', message=f'Macro step failed: {e}', plugin=self.name)

        self.logger.info(f'Macro "{name}" completed.')
        self.emit('log.entry', level='info', message=f'Macro done: {name}', plugin=self.name)
