"""Recette Windows sur base jetable. Prérequis : Release, Pillow et pywin32."""
import ctypes as c, subprocess, time, pathlib
# Le processus de recette et ses enfants héritent du bureau privé, jamais activé.
import os, sys, uuid, win32service, win32process as wp, win32con, win32event
if __name__ != '__main__':
    raise RuntimeError('Exécuter le script directement.')
if len(sys.argv) != 2 or not sys.argv[1].startswith('BrumeQA-'):
    desktop_name = 'BrumeQA-' + uuid.uuid4().hex
    desktop = win32service.CreateDesktop(desktop_name, 0, 0x1ff, None)
    startup = wp.STARTUPINFO()
    startup.lpDesktop = 'WinSta0\\' + desktop_name
    cmd = subprocess.list2cmdline([sys.executable, str(pathlib.Path(__file__).resolve()), desktop_name])
    child, thread, _, _ = wp.CreateProcess(sys.executable, cmd, None, None, False,
        win32con.CREATE_NO_WINDOW, None, None, startup)
    win32event.WaitForSingleObject(child, win32event.INFINITE)
    log = pathlib.Path(os.environ.get('LOCALAPPDATA', '.')) / 'hermes/cache/scratch' / (desktop_name + '.log')
    if log.exists(): print(log.read_text(encoding='utf-8'))
    raise SystemExit(wp.GetExitCodeProcess(child))
log = pathlib.Path(os.environ['LOCALAPPDATA']) / 'hermes/cache/scratch' / (sys.argv[1] + '.log')
sys.stdout = sys.stderr = log.open('w', encoding='utf-8', buffering=1)
import win32api
current = win32service.GetThreadDesktop(win32api.GetCurrentThreadId())
if win32service.GetUserObjectInformation(current, win32con.UOI_NAME) != sys.argv[1]:
    raise RuntimeError('Bureau isolé non confirmé : recette annulée.')
print('Bureau privé vérifié', flush=True)

u = c.windll.user32
u.SetThreadDpiAwarenessContext(c.c_void_p(-4))
import win32gui as w, win32process
from PIL import Image
root = pathlib.Path(__file__).resolve().parents[1]
p = root / 'artifacts' / 'recette'
p.mkdir(parents=True, exist_ok=True)
import os, tempfile
store = tempfile.TemporaryDirectory(dir=p)
os.environ['BRUME_OS_DATA_DIR'] = store.name
isolated = subprocess.STARTUPINFO()
isolated.lpDesktop = 'WinSta0\\' + sys.argv[1]
proc = subprocess.Popen([str(root / 'desktop/BrumeOSStudio.Desktop/bin/Recette/net10.0-windows/Brume OS Studio.exe')], startupinfo=isolated)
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
        folder = pathlib.Path(store.name)
        frame = folder / 'frame.png'
        frame.unlink(missing_ok=True)
        (folder / 'capture.request').touch()
        for _ in range(100):
            if frame.exists(): break
            time.sleep(.1)
        with Image.open(frame) as im:
            assert im.convert('L').getextrema()[1] > 100, 'Capture vide'
            im.save(p / (name + '.png'))
            im.thumbnail((760, 500))
            im.save(p / (name + '-s.png'))
        print(name, flush=True)
    corner = c.c_int()
    assert c.windll.dwmapi.DwmGetWindowAttribute(c.c_void_p(h), 33, c.byref(corner), 4) == 0 and corner.value == 2
    snap('empty')
    l, t, r, b = win32api.GetMonitorInfo(win32api.MonitorFromPoint((0, 0), 2))['Work']
    W = round((r - l) * 0.8)
    H = round((b - t) * 0.8)
    X = l + (r - l - W) // 2
    Y = t + (b - t - H) // 2
    print('work', l, t, r, b, 'dpi', u.GetDpiForWindow(h), 'window', w.GetWindowRect(h), 'expected', X, Y, W, H, flush=True)
    assert w.GetWindowRect(h) == (X, Y, X + W, Y + H)

    def ui(action):
        subprocess.run(['powershell', '-NoProfile', '-File', str(root / 'tests' / 'ui.ps1'), str(h), action], check=True, startupinfo=isolated, creationflags=subprocess.CREATE_NO_WINDOW)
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
    ui('Démarrer le dialogue');snap('dialogue');ui('Édition directe')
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
            ui('Édition directe')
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