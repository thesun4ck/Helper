# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('frontend/dist', 'frontend/dist'),
        ('model', 'model'),
        ('config.json', '.'),
        ('plugins', 'plugins'),
        ('core', 'core'),
        ('sound', 'sound'),
        # Add your vosk path here:
        ('C:/Users/user/AppData/Local/Python/pythoncore-3.11-64/Lib/site-packages/vosk', 'vosk'),
    ],
    hiddenimports=[
        'vosk',
        'pyaudio',
        'keyboard',
        'psutil',
        'webview',
        'webview.platforms.winforms',
        'clr',
        'tkinter',
        'tkinter.filedialog',
        'difflib',
        'json',
        'threading',
        'subprocess',
        'logging',
        'pystray',
        'PIL',
        'PIL.Image',
        'PIL.ImageDraw',
        'pycaw',
        'pycaw.pycaw',
        'comtypes',
        'importlib.util',
        'pygame',
        'pygame.mixer',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Kotak',
    debug=False,
    strip=False,
    upx=True,
    console=False,
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Kotak',
)
