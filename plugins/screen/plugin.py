"""
Screen control plugin — OCR-based mouse control via voice.
Uses Windows 11 native OCR (no extra downloads needed).

Voice commands:
  "клик по центру"              — click center of screen
  "прокрути вниз / вверх"       — scroll
  "нажми на <текст>"            — OCR find text and click
  "нажми на кнопку <текст>"     — same
"""

import json
import difflib
import ctypes
import tempfile
import threading
import subprocess
from core.plugin_base import PluginBase
from core.numparse import extract_number

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_WHEEL = 0x0800
WHEEL_DELTA = 120

OCR_MATCH_THRESHOLD = 0.55

UI_ALIASES = {
    'закрыть': ['close', 'закрыть', 'закрывать'],
    'скачать': ['download', 'скачать', 'загрузить', 'save', 'сохранить'],
    'открыть': ['open', 'открыть'],
    'сохранить': ['save', 'сохранить', 'сохрани'],
    'отмена': ['cancel', 'отмена', 'отменить'],
    'ок': ['ok', 'okay', 'ок', 'да'],
    'далее': ['next', 'далее', 'дальше'],
    'назад': ['back', 'назад'],
    'настройки': ['settings', 'настройки'],
    'поиск': ['search', 'поиск', 'найти'],
    'войти': ['login', 'sign in', 'войти', 'вход'],
    'удалить': ['delete', 'remove', 'удалить', 'убрать'],
    'установить': ['install', 'установить'],
    'запустить': ['run', 'start', 'запустить', 'старт'],
    'стоп': ['stop', 'стоп', 'остановить'],
    'пауза': ['pause', 'пауза'],
    'играть': ['play', 'играть'],
    'обновить': ['update', 'refresh', 'обновить'],
    'пропустить': ['skip', 'пропустить', 'пропустить'],
    'согласен': ['agree', 'accept', 'согласен', 'принять'],
}


def _click(x: int, y: int):
    import time
    ctypes.windll.user32.SetCursorPos(x, y)
    time.sleep(0.05)
    ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    time.sleep(0.02)
    ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


def _scroll(ticks: int):
    ctypes.windll.user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, ticks * WHEEL_DELTA, 0)


def _take_screenshot() -> str | None:
    try:
        from PIL import ImageGrab
        img = ImageGrab.grab()
        tmp = tempfile.NamedTemporaryFile(suffix='.png', delete=False)
        img.save(tmp, 'PNG')
        tmp.close()
        return tmp.name
    except Exception:
        return None


_WIN11_OCR_PS = r'''
param([string]$Path)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
function A($t, $r) {
    $m = $asTask.MakeGenericMethod($r)
    $n = $m.Invoke($null, @($t))
    $n.Wait(-1) | Out-Null
    $n.Result
}
try {
    $e = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
    if ($null -eq $e) { return '[]' }
    $f = A ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Path)) ([Windows.Storage.StorageFile])
    $s = A ($f.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $d = A ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $b = A ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $r = A ($e.RecognizeAsync($b)) ([Windows.Media.Ocr.OcrResult])
    $out = @()
    foreach ($line in $r.Lines) {
        foreach ($word in $line.Words) {
            $out += @{
                t = $word.Text
                x = [int]$word.BoundingRect.X
                y = [int]$word.BoundingRect.Y
                w = [int]$word.BoundingRect.Width
                h = [int]$word.BoundingRect.Height
            }
        }
    }
    $out | ConvertTo-Json -Compress
} catch {
    '[]'
}
'''


def _win11_ocr(image_path: str) -> list[dict]:
    try:
        r = subprocess.run(
            ['powershell', '-NoProfile', '-Command', _WIN11_OCR_PS, '-Path', image_path],
            capture_output=True, text=True, timeout=20
        )
        if not r.stdout.strip() or r.stdout.strip() == '[]':
            return []
        data = json.loads(r.stdout)
        if isinstance(data, dict):
            data = [data]
        results = []
        for item in data:
            results.append({
                'text': item.get('t', ''),
                'x': item.get('x', 0),
                'y': item.get('y', 0),
                'w': item.get('w', 0),
                'h': item.get('h', 0),
            })
        return results
    except Exception:
        return []


def _pytesseract_ocr(image_path: str) -> list[dict]:
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return []

    tesseract_candidates = [
        r'C:\Program Files\Tesseract-OCR\tesseract.exe',
        r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
    ]
    for p in tesseract_candidates:
        import os
        if os.path.isfile(p):
            pytesseract.pytesseract.tesseract_cmd = p
            break

    try:
        img = Image.open(image_path)
    except Exception:
        return []

    for lang in ['rus+eng', 'eng', 'rus']:
        try:
            data = pytesseract.image_to_data(img, lang=lang, output_type=pytesseract.Output.DICT)
            break
        except Exception:
            continue
    else:
        return []

    results = []
    words = data.get('text', [])
    for i, word in enumerate(words):
        if not word or not word.strip():
            continue
        if int(data['conf'][i]) < 30:
            continue
        results.append({
            'text': word.strip(),
            'x': data['left'][i] + data['width'][i] // 2,
            'y': data['top'][i] + data['height'][i] // 2,
            'w': data['width'][i],
            'h': data['height'][i],
        })
    return results


def _ocr_find_text(target: str) -> list[dict]:
    img_path = _take_screenshot()
    if not img_path:
        return []

    try:
        words = _win11_ocr(img_path)
        if not words:
            words = _pytesseract_ocr(img_path)
    finally:
        try:
            import os
            os.unlink(img_path)
        except Exception:
            pass

    target_lower = target.lower().strip()
    aliases = UI_ALIASES.get(target_lower, [target_lower])

    matches = []
    for w in words:
        word_lower = w['text'].lower().strip()
        if not word_lower:
            continue

        for alias in aliases:
            ratio = difflib.SequenceMatcher(None, alias, word_lower).ratio()
            if ratio >= OCR_MATCH_THRESHOLD or alias in word_lower or word_lower in alias:
                cx = w['x'] + w.get('w', 0) // 2
                cy = w['y'] + w.get('h', 0) // 2
                matches.append({
                    'text': w['text'],
                    'x': cx,
                    'y': cy,
                    'ratio': ratio,
                })
                break

    matches.sort(key=lambda m: m['ratio'], reverse=True)
    return matches


class Plugin(PluginBase):
    name = 'screen'
    version = '2.0.0'
    description = 'Screen control: OCR click, scroll, mouse via voice (Win11 native OCR)'

    def on_load(self):
        self.subscribe('voice.heard', self._on_voice)
        self.logger.info('Screen plugin loaded (Windows 11 native OCR).')

    def on_unload(self):
        self.bus.unsubscribe('voice.heard', self._on_voice)

    def _on_voice(self, text: str):
        t = text.lower().strip()

        if 'клик по центру' in t or 'кликни по центру' in t:
            self._click_center()
            return

        if 'прокрут' in t or 'скролл' in t or 'скрол' in t:
            amount = extract_number(t) or 3
            if 'вверх' in t:
                self._scroll_up(amount)
            elif 'вниз' in t:
                self._scroll_down(amount)
            return

        if 'нажми на' in t or 'кликни на' in t:
            target = self._extract_target(t)
            if target:
                self.emit('log.entry', level='info', message=f'Ищу "{target}"...', plugin=self.name)
                threading.Thread(target=self._ocr_click, args=(target,), daemon=True).start()
            return

    @staticmethod
    def _extract_target(text: str) -> str | None:
        for prefix in ['нажми на кнопку', 'кликни на кнопку', 'нажми на', 'кликни на']:
            idx = text.find(prefix)
            if idx != -1:
                target = text[idx + len(prefix):].strip()
                if target:
                    return target
        return None

    def _click_center(self):
        try:
            from PIL import ImageGrab
            screen = ImageGrab.grab()
            cx, cy = screen.width // 2, screen.height // 2
            _click(cx, cy)
            self.logger.info(f'Clicked center: ({cx}, {cy})')
            self.emit('log.entry', level='info', message='Клик по центру', plugin=self.name)
        except Exception as e:
            self.logger.error(f'Click center failed: {e}')

    def _scroll_down(self, ticks: int = 3):
        _scroll(-ticks)
        self.logger.info(f'Scrolled down x{ticks}')
        self.emit('log.entry', level='info', message='Прокрутка вниз', plugin=self.name)

    def _scroll_up(self, ticks: int = 3):
        _scroll(ticks)
        self.logger.info(f'Scrolled up x{ticks}')
        self.emit('log.entry', level='info', message='Прокрутка вверх', plugin=self.name)

    def _ocr_click(self, target: str):
        matches = _ocr_find_text(target)
        if matches:
            best = matches[0]
            _click(best['x'], best['y'])
            self.logger.info(f'OCR click: "{best["text"]}" at ({best["x"]}, {best["y"]})')
            self.emit('log.entry', level='info', message=f'Нажал на "{best["text"]}"', plugin=self.name)
        else:
            self.logger.warning(f'OCR: "{target}" not found on screen')
            self.emit('log.entry', level='warning', message=f'"{target}" не найдено на экране', plugin=self.name)
