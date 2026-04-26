"""
Launcher plugin — handles app.launch, app.close_all, and away/back mode.
Close_all only kills apps visible in Task Manager "Apps" section.
"""

import os
import json
import ctypes
import subprocess
import time
from ctypes import wintypes
import psutil
from core.plugin_base import PluginBase
from core.engine import get_config_path

PROTECTED_NAMES = {
    'explorer.exe', 'kotak.exe', 'python.exe', 'pythonw.exe',
    'searchui.exe', 'shellexperiencehost.exe', 'applicationframehost.exe',
}

PROTECTED_TITLES = {
    'Program Manager',
    'Kotak',
}


def _get_own_pids() -> set[int]:
    pids = {os.getpid()}
    try:
        import psutil
        proc = psutil.Process(os.getpid())
        for child in proc.children(recursive=True):
            pids.add(child.pid)
    except Exception:
        pass
    return pids


def _get_app_pids() -> set[int]:
    pids = set()
    user32 = ctypes.windll.user32
    EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length == 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        if not title:
            return True
        for t in PROTECTED_TITLES:
            if t.lower() in title.lower():
                return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        pids.add(pid.value)
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return pids


def _send_wm_close(pid: int) -> bool:
    user32 = ctypes.windll.user32
    found = False
    WM_CLOSE = 0x0010
    EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd, _):
        nonlocal found
        window_pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
        if window_pid.value == pid and user32.IsWindowVisible(hwnd):
            user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            found = True
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return found


def _get_away_path():
    base = os.path.dirname(get_config_path())
    return os.path.join(base, 'away_state.json')


class Plugin(PluginBase):
    name = 'launcher'
    version = '2.1.0'
    description = 'Launches, closes applications; away/back mode'

    def __init__(self, engine):
        super().__init__(engine)
        self._away_active = False

    def on_load(self):
        self.subscribe('app.launch', self._on_launch)
        self.subscribe('app.close_all', self._on_close_all)
        self.subscribe('voice.heard', self._on_voice)
        self.logger.info('Launcher plugin loaded.')

    def on_unload(self):
        self.bus.unsubscribe('app.launch', self._on_launch)
        self.bus.unsubscribe('app.close_all', self._on_close_all)
        self.bus.unsubscribe('voice.heard', self._on_voice)

    # ── Voice commands ─────────────────────────────────────────────────────────

    def _on_voice(self, text: str):
        t = text.lower().strip()
        self.logger.info(f'Launcher heard: "{t}"')
        if any(w in t for w in ['ушёл', 'ушел', 'уход', 'ушол', 'ушол']):
            self._away_mode()
        elif any(w in t for w in ['пришёл', 'пришел', 'вернулся', 'пришол', 'пришол']):
            self._back_mode()

    # ── App launch ─────────────────────────────────────────────────────────────

    def _on_launch(self, path: str):
        if not path:
            return
        if path.startswith('__class__'):
            class_id = path[len('__class__'):]
            self._launch_class(class_id)
        else:
            self._launch_exe(path)

    def _launch_exe(self, path: str):
        if not os.path.isfile(path):
            self.logger.error(f'File not found: "{path}"')
            self.emit('log.entry', level='error', message=f'File not found: {path}', plugin=self.name)
            return

        path_norm = os.path.normpath(path).lower()
        for proc in psutil.process_iter(['exe']):
            try:
                exe = proc.info.get('exe')
                if exe and os.path.normpath(exe).lower() == path_norm:
                    self.logger.info(f'Already running: {path}')
                    return
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        try:
            subprocess.Popen([path], creationflags=subprocess.DETACHED_PROCESS)
            self.logger.info(f'Launched: {path}')
            self.emit('log.entry', level='info', message=f'Запущено: {os.path.basename(path)}', plugin=self.name)
        except Exception as e:
            self.logger.error(f'Failed to launch "{path}": {e}')
            self.emit('log.entry', level='error', message=f'Ошибка запуска: {e}', plugin=self.name)

    def _launch_class(self, class_id: str):
        classes = self.engine.config.get('classes', [])
        target = next((c for c in classes if c['id'] == class_id), None)
        if not target:
            self.logger.error(f'Class not found: {class_id}')
            return
        self.logger.info(f'Launching class "{target["name"]}"')
        for item in target.get('items', []):
            path = item.get('path', '').strip()
            if path:
                self._launch_exe(path)

    # ── Close all ──────────────────────────────────────────────────────────────

    def _on_close_all(self):
        whitelist_paths = {
            os.path.normpath(item['path']).lower()
            for item in self.engine.config.get('whitelist', [])
            if item.get('path') and not item.get('isClass')
        }
        own_pids = _get_own_pids()
        app_pids = _get_app_pids()
        closed = 0

        for pid in app_pids:
            if pid in own_pids or pid == 0:
                continue
            try:
                proc = psutil.Process(pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

            name = (proc.name() or '').lower()
            exe = ''
            try:
                exe = proc.exe() or ''
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

            if name in PROTECTED_NAMES:
                continue
            if exe and os.path.normpath(exe).lower() in whitelist_paths:
                continue

            _send_wm_close(pid)
            closed += 1
            self.logger.info(f'Closed app: {name} (PID {pid})')

        self.emit('log.entry', level='info', message=f'Закрыто приложений: {closed}', plugin=self.name)

    # ── Away / Back mode ───────────────────────────────────────────────────────

    def _away_mode(self):
        if self._away_active:
            self.emit('log.entry', level='warning', message='Уже в режиме "Я ушёл"', plugin=self.name)
            return

        whitelist_paths = {
            os.path.normpath(item['path']).lower()
            for item in self.engine.config.get('whitelist', [])
            if item.get('path') and not item.get('isClass')
        }
        own_pids = _get_own_pids()
        app_pids = _get_app_pids()
        saved_apps = []
        closed = 0

        for pid in app_pids:
            if pid in own_pids or pid == 0:
                continue
            try:
                proc = psutil.Process(pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

            name = (proc.name() or '').lower()
            exe = ''
            try:
                exe = proc.exe() or ''
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

            if name in PROTECTED_NAMES:
                continue
            if exe and os.path.normpath(exe).lower() in whitelist_paths:
                continue

            saved_apps.append({
                'exe': exe,
                'name': os.path.basename(exe) if exe else name,
                'title': self._get_window_title(pid),
                'cwd': self._get_proc_cwd(proc),
            })

            _send_wm_close(pid)
            closed += 1

        away_path = _get_away_path()
        try:
            with open(away_path, 'w', encoding='utf-8') as f:
                json.dump(saved_apps, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.logger.error(f'Failed to save away state: {e}')

        self._away_active = True
        self.logger.info(f'Away mode: closed {closed} apps, saved {len(saved_apps)}')
        self.emit('log.entry', level='info', message=f'Я ушёл — закрыто {closed} приложений', plugin=self.name)

    def _back_mode(self):
        if not self._away_active:
            away_path = _get_away_path()
            if not os.path.isfile(away_path):
                self.emit('log.entry', level='warning', message='Нет сохранённого состояния', plugin=self.name)
                return

        away_path = _get_away_path()
        if not os.path.isfile(away_path):
            self.emit('log.entry', level='warning', message='Нет сохранённого состояния', plugin=self.name)
            return

        try:
            with open(away_path, 'r', encoding='utf-8') as f:
                saved_apps = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            self.emit('log.entry', level='error', message='Ошибка чтения состояния', plugin=self.name)
            return

        launched = 0
        for app in saved_apps:
            exe = app.get('exe', '')
            if not exe or not os.path.isfile(exe):
                continue

            path_norm = os.path.normpath(exe).lower()
            already = False
            for proc in psutil.process_iter(['exe']):
                try:
                    p = proc.info.get('exe')
                    if p and os.path.normpath(p).lower() == path_norm:
                        already = True
                        break
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

            if already:
                continue

            cwd = app.get('cwd')
            if cwd and not os.path.isdir(cwd):
                cwd = None

            try:
                subprocess.Popen([exe], cwd=cwd, creationflags=subprocess.DETACHED_PROCESS)
                launched += 1
                time.sleep(0.3)
            except Exception as e:
                self.logger.error(f'Failed to restore {exe}: {e}')

        try:
            os.unlink(away_path)
        except Exception:
            pass

        self._away_active = False
        self.logger.info(f'Back mode: restored {launched} apps')
        self.emit('log.entry', level='info', message=f'Я пришёл — запущено {launched} приложений', plugin=self.name)

    # ── Helpers ────────────────────────────────────────────────────────────────

    @staticmethod
    def _get_window_title(pid: int) -> str:
        user32 = ctypes.windll.user32
        title = ''
        EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def callback(hwnd, _):
            nonlocal title
            window_pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
            if window_pid.value == pid and user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buf, length + 1)
                    t = buf.value.strip()
                    if t:
                        title = t
                        return False
            return True

        user32.EnumWindows(EnumWindowsProc(callback), 0)
        return title

    @staticmethod
    def _get_proc_cwd(proc) -> str | None:
        try:
            return proc.cwd()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return None
