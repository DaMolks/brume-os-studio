"""Recette Windows sur base jetable. Prérequis : Release, Pillow et pywin32."""
import ctypes as c, subprocess, time, pathlib
u = c.windll.user32
u.SetThreadDpiAwarenessContext(c.c_void_p(-4))
import win32api, win32gui as w, win32process, win32ui
from PIL import Image
root = pathlib.Path(__file__).resolve().parents[1]
p = root / 'artifacts' / 'recette'
p.mkdir(parents=True, exist_ok=True)
import os, tempfile
store = tempfile.TemporaryDirectory(dir=p)
os.environ['BRUME_OS_DATA_DIR'] = store.name
proc = subprocess.Popen([str(root / 'desktop/BrumeOSStudio.Desktop/bin/Release/net10.0-windows/Brume OS Studio.exe')])
try:
    for i in range(60):
        wins = []
        w.EnumWindows(lambda h, _: wins.append(h) if win32process.GetWindowThreadProcessId(h)[1] == proc.pid and w.GetWindowText(h) == 'Brume OS Studio' else None, None)
        if wins:
            break
        time.sleep(0.15)
    h = wins[0]
    time.sleep(2)

    def snap(name):
        time.sleep(0.45)
        a, b, x, y = w.GetWindowRect(h)
        width, height = (x - a, y - b)
        dc = w.GetWindowDC(h)
        src = win32ui.CreateDCFromHandle(dc)
        dst = src.CreateCompatibleDC()
        bmp = win32ui.CreateBitmap()
        bmp.CreateCompatibleBitmap(src, width, height)
        dst.SelectObject(bmp)
        assert u.PrintWindow(h, dst.GetSafeHdc(), 2)
        im = Image.frombuffer('RGB', (width, height), bmp.GetBitmapBits(True), 'raw', 'BGRX', 0, 1)
        im.save(p / (name + '.png'))
        im.thumbnail((760, 500))
        im.save(p / (name + '-s.png'))
        dst.DeleteDC()
        src.DeleteDC()
        w.ReleaseDC(h, dc)
        w.DeleteObject(bmp.GetHandle())
    snap('empty')
    l, t, r, b = win32api.GetMonitorInfo(win32api.MonitorFromPoint(win32api.GetCursorPos(), 2))['Work']
    W = round((r - l) * 0.8)
    H = round((b - t) * 0.8)
    X = l + (r - l - W) // 2
    Y = t + (b - t - H) // 2
    print('work', l, t, r, b, 'dpi', u.GetDpiForWindow(h), 'window', w.GetWindowRect(h), 'expected', X, Y, W, H, flush=True)
    assert w.GetWindowRect(h) == (X, Y, X + W, Y + H)

    def ui(action):
        subprocess.run(['powershell', '-NoProfile', '-File', str(root / 'tests' / 'ui.ps1'), str(h), action], check=True)
        time.sleep(0.35)
    assert (pathlib.Path(store.name) / 'state.sqlite3').exists(), 'Stockage non isolé'
    assert w.ClientToScreen(h, (0, 0)) == (X, Y)
    # WM_NCHITTEST : déplacement dans le titre et redimensionnement à gauche.
    assert w.SendMessage(h, 0x84, 0, win32api.MAKELONG(X + 120, Y + 24)) == 2
    assert w.SendMessage(h, 0x84, 0, win32api.MAKELONG(X + 2, Y + 120)) == 10
    ui('Agrandir')
    assert u.IsZoomed(h)
    ui('Restaurer')
    assert not u.IsZoomed(h)
    ui('Créer un projet')
    snap('creation')
    ui('=0Aube OS')
    ui('=1Poste de retouche photo sur Arch Linux')
    ui('Créer le projet')
    snap('example')
    ui('Commencer le cadrage')
    for i, answer in enumerate(['Retoucher des photos', 'Photographes', 'Importer et trier', 'Développement RAW', 'PC Intel', 'Travail hors ligne', 'Vérifier le démarrage', 'Configuration retenue'], 1):
        ui('=0' + answer)
        if i == 1:
            ui('Enregistrer')
            snap('saved')
            ui('Paramètres')
            snap('settings')
            ui('Accueil')
            snap('list')
            ui('Ouvrir Aube OS')
            ui('Reprendre le cadrage')
        if i == 5:
            ui('+UEFI')
        if i == 7:
            ui('=1Démarrage UEFI')
            ui('=2Atteindre le bureau en VM UEFI')
        snap('step' + str(i))
        if i < 8:
            ui('Continuer')
    ui('Valider le cadrage')
    snap('validated')
    ui('Projet')
    ui('Consulter le cadrage')
    snap('locked')
    import sqlite3
    with sqlite3.connect(pathlib.Path(store.name) / 'state.sqlite3') as db:
        data, stamp = db.execute('select data_json, validated_at from framing').fetchone()
        import json
        assert stamp and json.loads(data)['answers'][0]['text'] == 'Retoucher des photos'
        print('Cadrage enregistré, rouvert et validé.')
    db.close()
finally:
    if wins:
        w.PostMessage(wins[0], 16, 0, 0)
    proc.wait(6)