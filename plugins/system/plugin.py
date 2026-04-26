"""
System plugin — volume, media, shutdown, folders, recycle bin, disk space, startup, config backup, window management.
"""

import os
import re
import json
import shutil
import subprocess
import threading
import ctypes
import datetime
from core.plugin_base import PluginBase
from core.numparse import parse_time_phrase, extract_number
from core.engine import get_config_path

FOLDER_ALIASES = {
    'загрузки': '~/Downloads',
    'скачанные': '~/Downloads',
    'рабочий стол': '~/Desktop',
    'документы': '~/Documents',
    'музыка': '~/Music',
    'видео': '~/Videos',
    'фильмы': '~/Videos',
    'картинки': '~/Pictures',
    'изображения': '~/Pictures',
    'фото': '~/Pictures',
    'фотографии': '~/Pictures',
}


class Plugin(PluginBase):
    name = 'system'
    version = '3.0.0'
    description = 'System controls: volume, media, shutdown, folders, recycle bin, disk space, startup, backup'

    BACKUP_INTERVAL = 86400

    def __init__(self, engine):
        super().__init__(engine)
        self._delayed_timer = None
        self._backup_timer = None

    def on_load(self):
        self.subscribe('system.volume', self._on_volume)
        self.subscribe('voice.heard', self._on_voice)
        self._schedule_backup()
        self.logger.info('System plugin loaded.')

    def on_unload(self):
        self.bus.unsubscribe('system.volume', self._on_volume)
        self.bus.unsubscribe('voice.heard', self._on_voice)
        if self._delayed_timer and self._delayed_timer.is_alive():
            self._delayed_timer.cancel()
        if self._backup_timer and self._backup_timer.is_alive():
            self._backup_timer.cancel()

    # ── Volume ──────────────────────────────────────────────────────────────────

    @staticmethod
    def _set_volume_pycaw(value: int) -> bool:
        try:
            from ctypes import cast, POINTER
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            volume.SetMasterVolumeLevelScalar(value / 100.0, None)
            return True
        except Exception:
            return False

    @staticmethod
    def _set_volume_ps(value: int) -> bool:
        try:
            subprocess.run(
                ['powershell', '-NoProfile', '-WindowStyle', 'Hidden', '-Command',
                 f'$wsh = New-Object -ComObject WScript.Shell; '
                 f'1..50 | ForEach-Object {{$wsh.SendKeys([char]174)}}; '
                 f'$up = [math]::Round({value} / 2); '
                 f'1..$up | ForEach-Object {{$wsh.SendKeys([char]175)}}'],
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW,
                timeout=5
            )
            return True
        except Exception:
            return False

    @staticmethod
    def _get_volume_pycaw() -> int | None:
        try:
            from ctypes import cast, POINTER
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            return int(volume.GetMasterVolumeLevelScalar() * 100)
        except Exception:
            return None

    def _on_volume(self, value: int):
        value = max(0, min(100, value))
        if not self._set_volume_pycaw(value):
            self._set_volume_ps(value)
        self.logger.info(f'Volume set to {value}%')

    def _adjust_volume(self, delta: int):
        current = self._get_volume_pycaw()
        if current is not None:
            new_val = max(0, min(100, current + delta))
            self._set_volume_pycaw(new_val)
        else:
            new_val = None
            if delta > 0:
                vk = 0xAF
            else:
                vk = 0xAE
            steps = abs(delta) // 2
            for _ in range(steps):
                ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
                ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
        label = f'{new_val}%' if new_val is not None else f'{"+" if delta > 0 else ""}{delta}%'
        self.logger.info(f'Volume adjusted to {label}')
        self.emit('log.entry', level='info', message=f'Громкость: {label}', plugin=self.name)

    def _set_volume_percent(self, value: int):
        value = max(0, min(100, value))
        if not self._set_volume_pycaw(value):
            self._set_volume_ps(value)
        self.logger.info(f'Volume set to {value}%')
        self.emit('log.entry', level='info', message=f'Громкость: {value}%', plugin=self.name)

    # ── Media keys ─────────────────────────────────────────────────────────────

    @staticmethod
    def _is_spotify_running() -> bool:
        try:
            import psutil
            return any(p.info['name'] and 'spotify' in p.info['name'].lower()
                       for p in psutil.process_iter(['name']))
        except Exception:
            return False

    @staticmethod
    def _send_key(vk: int):
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)

    def _media_play_pause(self):
        self._send_key(0xB3)
        self.logger.info('Media play/pause')
        self.emit('log.entry', level='info', message='Пауза/Продолжить', plugin=self.name)

    def _media_stop(self):
        self._send_key(0xB2)
        self.logger.info('Media stop')
        self.emit('log.entry', level='info', message='Стоп', plugin=self.name)

    def _media_next(self):
        if self._is_spotify_running():
            self._send_key(0xB0)
        else:
            self._send_key(0xB1)
        self.logger.info('Media next track')
        self.emit('log.entry', level='info', message='Следующий трек', plugin=self.name)

    def _media_prev(self):
        if self._is_spotify_running():
            self._send_key(0xB1)
        else:
            self._send_key(0xB0)
        self.logger.info('Media prev track')
        self.emit('log.entry', level='info', message='Предыдущий трек', plugin=self.name)

    # ── Spotify volume ──────────────────────────────────────────────────────────

    def _set_spotify_volume(self, percent: float):
        percent_val = max(0.0, min(1.0, percent / 100.0))
        try:
            from pycaw.pycaw import AudioUtilities
            for session in AudioUtilities.GetAllSessions():
                if session.Process and session.Process.name().lower() == 'spotify.exe':
                    session.SimpleAudioVolume.SetMasterVolume(percent_val, None)
                    self.logger.info(f'Spotify volume set to {percent}%')
                    return True
        except Exception:
            pass
        return False

    # ── Window management ───────────────────────────────────────────────────────

    @staticmethod
    def _send_key_combo(*keys: int):
        for vk in keys:
            ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        for vk in reversed(keys):
            ctypes.windll.user32.keybd_event(vk, 0, 2, 0)

    def _window_close(self):
        VK_MENU = 0x12
        VK_F4 = 0x73
        self._send_key_combo(VK_MENU, VK_F4)
        self.logger.info('Window closed')
        self.emit('log.entry', level='info', message='Окно закрыто', plugin=self.name)

    def _window_minimize(self):
        VK_LWIN = 0x5B
        VK_DOWN = 0x28
        self._send_key_combo(VK_LWIN, VK_DOWN)
        import time
        time.sleep(0.1)
        self._send_key_combo(VK_LWIN, VK_DOWN)
        self.logger.info('Window minimized')
        self.emit('log.entry', level='info', message='Окно свёрнуто', plugin=self.name)

    def _window_maximize(self):
        VK_LWIN = 0x5B
        VK_UP = 0x26
        self._send_key_combo(VK_LWIN, VK_UP)
        self.logger.info('Window maximized')
        self.emit('log.entry', level='info', message='Полный экран', plugin=self.name)

    # ── Voice command dispatcher ────────────────────────────────────────────────

    def _on_voice(self, text: str):
        text = text.lower().strip()

        # Window management
        if ('закрой' in text or 'нажми на закрыть' in text) and 'всё' not in text and 'всег' not in text:
            self._window_close()
            return
        if 'сверн' in text or 'нажми на свернуть' in text:
            self._window_minimize()
            return
        if 'полный экран' in text or 'полноэкранный' in text or 'разверни' in text or 'максимизир' in text:
            self._window_maximize()
            return

        # Media controls
        if 'пауз' in text or 'останови музыку' in text:
            self._media_play_pause()
            return
        if 'продолж' in text or text.startswith('играй') or 'играй музыку' in text:
            self._media_play_pause()
            return
        if text == 'стоп' or 'стоп музыку' in text or 'останови воспроизведение' in text:
            self._media_stop()
            return
        if 'дальше' in text or ('следующ' in text and ('трек' in text or 'песн' in text or 'музык' in text)):
            self._media_next()
            return
        if 'предыдущ' in text and ('трек' in text or 'песн' in text or 'музык' in text):
            self._media_prev()
            return

        # Volume — percentage
        if 'процент' in text:
            num = extract_number(text)
            if num is not None:
                self._set_volume_percent(num)
                self._set_spotify_volume(num)
                return

        # Volume — 1-10 scale
        if 'громкость' in text:
            num = extract_number(text)
            if num is not None:
                if 1 <= num <= 10:
                    pct = num * 10
                else:
                    pct = num
                self._set_volume_percent(pct)
                self._set_spotify_volume(pct)
                return

        # Volume — relative
        if 'громче' in text:
            self._adjust_volume(+10)
            return
        if 'тише' in text:
            self._adjust_volume(-10)
            return

        # Open folder
        if text.startswith('открой') or text.startswith('открыть'):
            for alias, folder in FOLDER_ALIASES.items():
                if alias in text:
                    self._open_folder(os.path.expanduser(folder))
                    return

        # Recycle bin
        if 'корзин' in text and ('очист' in text or 'пуст' in text or 'удал' in text):
            self._empty_recycle_bin()
            return

        # Disk space
        if 'свободное место' in text or 'свободный место' in text or 'место на диске' in text or 'сколько места' in text:
            self._check_disk_space()
            return

        # Startup
        if 'автозагрузк' in text or 'автозапуск' in text:
            self._view_startup()
            return

        # Cancel shutdown
        if 'отмени' in text and ('выключен' in text or 'перезагруз' in text):
            self._cancel_shutdown()
            return

        # Delayed shutdown / restart
        if 'выключи' in text and 'через' in text:
            seconds = self._parse_delay(text)
            if seconds:
                self._delayed_shutdown(seconds, restart=False)
            return
        if 'перезагрузи' in text and 'через' in text:
            seconds = self._parse_delay(text)
            if seconds:
                self._delayed_shutdown(seconds, restart=True)
            return

        # Immediate shutdown / restart
        if 'выключи' in text and ('компьютер' in text or 'пк' in text or text.strip() == 'выключи'):
            self._shutdown(restart=False)
            return
        if 'перезагрузи' in text and ('компьютер' in text or 'пк' in text or text.strip() == 'перезагрузи'):
            self._shutdown(restart=True)
            return

    # ── Folder opening ─────────────────────────────────────────────────────────

    def _open_folder(self, path: str):
        if os.path.isdir(path):
            subprocess.Popen(['explorer', path])
            self.logger.info(f'Opened folder: {path}')
            self.emit('log.entry', level='info', message=f'Открыта папка: {os.path.basename(path)}', plugin=self.name)
        else:
            self.logger.warning(f'Folder not found: {path}')
            self.emit('log.entry', level='error', message=f'Папка не найдена', plugin=self.name)

    # ── Recycle bin ─────────────────────────────────────────────────────────────

    def _empty_recycle_bin(self):
        try:
            result = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 7)
            if result == 0:
                self.logger.info('Recycle bin emptied.')
                self.emit('log.entry', level='info', message='Корзина очищена', plugin=self.name)
            else:
                self.logger.warning(f'Recycle bin empty returned: {result}')
                self.emit('log.entry', level='warning', message='Корзина уже пуста или ошибка', plugin=self.name)
        except Exception as e:
            self.logger.error(f'Failed to empty recycle bin: {e}')
            self.emit('log.entry', level='error', message=f'Ошибка очистки корзины', plugin=self.name)

    # ── Disk space ──────────────────────────────────────────────────────────────

    def _check_disk_space(self):
        try:
            drives = []
            for letter in 'CDEFGH':
                path = f'{letter}:\\'
                if os.path.isdir(path):
                    usage = shutil.disk_usage(path)
                    free_gb = usage.free / (1024 ** 3)
                    total_gb = usage.total / (1024 ** 3)
                    percent = (usage.free / usage.total) * 100 if usage.total else 0
                    drives.append(f'{letter}: {free_gb:.1f}/{total_gb:.1f} ГБ ({percent:.0f}% свободно)')

            msg = ' | '.join(drives) if drives else 'Диски не найдены'
            self.logger.info(f'Disk space: {msg}')
            self.emit('log.entry', level='info', message=msg, plugin=self.name)
        except Exception as e:
            self.logger.error(f'Failed to check disk space: {e}')
            self.emit('log.entry', level='error', message='Ошибка проверки диска', plugin=self.name)

    # ── Startup programs ────────────────────────────────────────────────────────

    def _view_startup(self):
        try:
            cmd = (
                'Get-CimInstance Win32_StartupCommand '
                '| Select-Object Name, Command, Location '
                '| ConvertTo-Json -Compress'
            )
            result = subprocess.run(
                ['powershell', '-NoProfile', '-Command', cmd],
                capture_output=True, text=True, timeout=10
            )
            import json
            data = json.loads(result.stdout) if result.stdout.strip() else []

            if isinstance(data, dict):
                data = [data]

            if not data:
                self.emit('log.entry', level='info', message='Автозагрузка пуста', plugin=self.name)
                return

            names = [item.get('Name', '?') for item in data[:15]]
            msg = f'Автозагрузка ({len(data)}): ' + ', '.join(names)
            if len(data) > 15:
                msg += f' ... и ещё {len(data) - 15}'
            self.logger.info(msg)
            self.emit('log.entry', level='info', message=msg, plugin=self.name)
        except Exception as e:
            self.logger.error(f'Failed to get startup: {e}')
            self.emit('log.entry', level='error', message='Ошибка чтения автозагрузки', plugin=self.name)

    # ── Shutdown / Restart ─────────────────────────────────────────────────────

    def _shutdown(self, restart: bool = False):
        flag = '/r' if restart else '/s'
        label = 'перезагрузка' if restart else 'выключение'
        try:
            subprocess.run(['shutdown', flag, '/t', '0'], check=True)
            self.logger.info(f'Shutdown initiated: {label}')
            self.emit('log.entry', level='info', message=f'Компьютер {label}...', plugin=self.name)
        except Exception as e:
            self.logger.error(f'Shutdown failed: {e}')
            self.emit('log.entry', level='error', message=f'Ошибка {label}', plugin=self.name)

    def _delayed_shutdown(self, seconds: int, restart: bool = False):
        if self._delayed_timer and self._delayed_timer.is_alive():
            self._delayed_timer.cancel()

        flag = '/r' if restart else '/s'
        label = 'перезагрузка' if restart else 'выключение'
        minutes = seconds // 60

        try:
            subprocess.run(['shutdown', flag, '/t', str(seconds)], check=True)
            self.logger.info(f'Delayed {label} in {seconds}s')
            self.emit('log.entry', level='info',
                       message=f'{label.capitalize()} через {minutes} мин', plugin=self.name)
        except Exception as e:
            self.logger.error(f'Delayed shutdown failed: {e}')
            self.emit('log.entry', level='error', message=f'Ошибка отложенного {label}', plugin=self.name)

    def _cancel_shutdown(self):
        try:
            subprocess.run(['shutdown', '/a'], check=True)
            self.logger.info('Shutdown cancelled.')
            self.emit('log.entry', level='info', message='Отложенное действие отменено', plugin=self.name)
        except subprocess.CalledProcessError:
            self.emit('log.entry', level='warning', message='Нет отложенных действий для отмены', plugin=self.name)
        except Exception as e:
            self.logger.error(f'Cancel shutdown failed: {e}')
            self.emit('log.entry', level='error', message='Ошибка отмены', plugin=self.name)

    # ── Time parser ─────────────────────────────────────────────────────────────

    @staticmethod
    def _parse_delay(text: str) -> int | None:
        return parse_time_phrase(text)

    # ── Config backup ───────────────────────────────────────────────────────────

    def _schedule_backup(self):
        self._do_backup()
        self._backup_timer = threading.Timer(self.BACKUP_INTERVAL, self._schedule_backup)
        self._backup_timer.daemon = True
        self._backup_timer.start()

    def _do_backup(self):
        config_path = get_config_path()
        if not os.path.isfile(config_path):
            return

        backup_dir = os.path.join(os.path.dirname(config_path), 'backups')
        os.makedirs(backup_dir, exist_ok=True)

        date_str = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        backup_file = os.path.join(backup_dir, f'config_{date_str}.json')

        try:
            shutil.copy2(config_path, backup_file)
            self._cleanup_old_backups(backup_dir, keep=7)
            self.logger.info(f'Config backed up: {backup_file}')
        except Exception as e:
            self.logger.error(f'Config backup failed: {e}')

    @staticmethod
    def _cleanup_old_backups(backup_dir: str, keep: int = 7):
        try:
            files = sorted(
                [os.path.join(backup_dir, f) for f in os.listdir(backup_dir) if f.startswith('config_') and f.endswith('.json')],
                key=os.path.getmtime
            )
            for old in files[:-keep]:
                os.remove(old)
        except Exception:
            pass
