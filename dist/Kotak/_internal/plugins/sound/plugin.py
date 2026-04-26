"""
Sound plugin — plays OGG sounds on system events.
Uses Windows Media Player COM object (no pygame, no ffmpeg needed).
Non-blocking, does not conflict with PyAudio/Vosk microphone.

Sound files (in sound/ folder):
  Ok.ogg, Launch.ogg, Save.ogg, replay.ogg, Excusatus_esse_vult.ogg
"""

import os
import sys
import threading
import time
import logging
import subprocess
from core.plugin_base import PluginBase


def get_sound_dir():
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, 'sound')
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'sound')


_PS_PLAY_SCRIPT = r'''
param([string]$File)
Add-Type -AssemblyName presentationCore
$player = [System.Windows.Media.MediaPlayer]::new()
$player.Open([System.Uri]::new($File))
Start-Sleep -Milliseconds 300
$player.Play()
Start-Sleep -Seconds 2
$player.Close()
[Console]::Out.Close()
'''


class Plugin(PluginBase):
    name = 'sound'
    version = '1.3.0'
    description = 'Plays sound effects on system events (WMP COM)'

    def __init__(self, engine):
        super().__init__(engine)
        self._sound_dir = get_sound_dir()
        self._enabled = True
        self._last_play = 0
        self._cooldown = 0.8
        self._ps_script = os.path.join(self._sound_dir, '_play.ps1')
        self._write_ps_script()

    def _write_ps_script(self):
        try:
            with open(self._ps_script, 'w', encoding='utf-8') as f:
                f.write(_PS_PLAY_SCRIPT)
        except Exception:
            pass

    def _path(self, filename: str) -> str:
        return os.path.join(self._sound_dir, filename)

    def _play(self, filename: str):
        if not self._enabled:
            return
        now = time.monotonic()
        if now - self._last_play < self._cooldown:
            return
        self._last_play = now
        filepath = self._path(filename)
        if not os.path.isfile(filepath):
            return
        threading.Thread(target=self._play_ps, args=(filepath,), daemon=True).start()

    def _play_ps(self, filepath: str):
        try:
            cmd = ['powershell', '-NoProfile', '-NonInteractive', '-WindowStyle', 'Hidden',
                   '-ExecutionPolicy', 'Bypass', '-File', self._ps_script, '-File', filepath]
            subprocess.run(cmd, creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW, timeout=5)
        except Exception:
            import winsound
            try:
                winsound.MessageBeep(winsound.MB_OK)
            except Exception:
                pass

    def on_load(self):
        self.subscribe('app.launch',          self._on_launch)
        self.subscribe('app.close_all',       self._on_close_all)
        self.subscribe('macro.run',            self._on_macro)
        self.subscribe('voice.wake_detected', self._on_wake)
        self.subscribe('voice.unrecognized',   self._on_unrecognized)
        self.subscribe('learning.saved',       self._on_learning_saved)
        self.logger.info('Sound plugin loaded.')

    def on_unload(self):
        self.bus.unsubscribe('app.launch',         self._on_launch)
        self.bus.unsubscribe('app.close_all',      self._on_close_all)
        self.bus.unsubscribe('macro.run',          self._on_macro)
        self.bus.unsubscribe('voice.wake_detected',self._on_wake)
        self.bus.unsubscribe('voice.unrecognized', self._on_unrecognized)
        self.bus.unsubscribe('learning.saved',     self._on_learning_saved)

    def _on_launch(self, path: str = '', **kwargs):
        self._play('Launch.ogg')

    def _on_close_all(self, **kwargs):
        self._play('Ok.ogg')

    def _on_macro(self, name: str = '', **kwargs):
        self._play('Ok.ogg')

    def _on_wake(self, **kwargs):
        self._play('replay.ogg')

    def _on_unrecognized(self, text: str = '', **kwargs):
        self._play('Excusatus_esse_vult.ogg')

    def _on_learning_saved(self, **kwargs):
        self._play('Save.ogg')
