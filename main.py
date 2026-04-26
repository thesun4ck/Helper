import sys
import os
import threading
import logging
import webview
import pystray
from PIL import Image, ImageDraw
from core.engine import Engine
from api import Api, set_window

logging.basicConfig(level=logging.INFO, format='%(levelname)s:%(name)s:%(message)s')


def get_resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)


def create_tray_icon():
    size = 64
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([4, 4, size - 4, size - 4], radius=12, fill=(59, 130, 246))
    draw.line([(20, 16), (20, 48)], fill='white', width=4)
    draw.line([(20, 32), (44, 16)], fill='white', width=4)
    draw.line([(20, 32), (44, 48)], fill='white', width=4)
    return img


def main():
    engine = Engine()
    engine.start()

    api = Api(engine)

    index_path = get_resource_path(os.path.join('frontend', 'dist', 'index.html'))
    url = 'file:///' + index_path.replace('\\', '/')

    window = webview.create_window(
        title='Kotak',
        url=url,
        js_api=api,
        width=900,
        height=700,
        resizable=True,
        min_size=(700, 500),
        background_color='#0f172a'
    )

    # Give api.py a reference to the window so it can push logs
    set_window(window)

    tray_icon = None

    def show_window(icon=None, item=None):
        window.show()

    def quit_app(icon=None, item=None):
        if tray_icon:
            tray_icon.stop()
        engine.stop()
        window.destroy()

    def on_closing():
        window.hide()
        if tray_icon:
            tray_icon.notify('Kotak работает в фоне', 'Kotak')
        return False

    window.events.closing += on_closing

    menu = pystray.Menu(
        pystray.MenuItem('Показать', show_window, default=True),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem('Закрыть', quit_app),
    )

    tray_icon = pystray.Icon('Kotak', create_tray_icon(), 'Kotak', menu)
    threading.Thread(target=tray_icon.run, daemon=True).start()

    webview.start(debug=False)


if __name__ == '__main__':
    main()
