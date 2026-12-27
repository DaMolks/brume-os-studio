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
evidence_root = pathlib.Path(os.environ['LOCALAPPDATA']) / 'hermes' / 'cache' / 'scratch' / 'brume-v0-recette'
p = evidence_root / sys.argv[1]
p.mkdir(parents=True, exist_ok=False)
print('Preuves isolées :', p, flush=True)
import os, tempfile
store = tempfile.TemporaryDirectory(dir=p)
os.environ['BRUME_OS_DATA_DIR'] = store.name
isolated = subprocess.STARTUPINFO()
isolated.lpDesktop = 'WinSta0\\' + sys.argv[1]
def launch_client():
    child = subprocess.Popen([str(root / 'desktop/BrumeOSStudio.Desktop/bin/Recette/net10.0-windows/Brume OS Studio.exe')], startupinfo=isolated)
    for _ in range(60):
        windows = []
        w.EnumWindows(lambda handle, _: windows.append(handle) if win32process.GetWindowThreadProcessId(handle)[1] == child.pid and w.GetWindowText(handle) == 'Brume OS Studio' else None, None)
        if windows:
            time.sleep(2)
            return child, windows[0]
        time.sleep(0.15)
    raise TimeoutError('Client de recette introuvable sur le bureau privé.')

proc, h = launch_client()
try:
    def snap(name):
        time.sleep(0.45)
        folder = pathlib.Path(store.name)
        frame = folder / 'frame.png'
        frame.unlink(missing_ok=True)
        (folder / 'capture.request').touch()
        captured = None
        last_capture_error = None
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if not frame.exists():
                time.sleep(.1)
                continue
            try:
                with Image.open(frame) as pending:
                    pending.load()
                    captured = pending.copy()
                break
            except (OSError, PermissionError) as error:
                last_capture_error = error
            time.sleep(.1)
        if captured is None:
            raise TimeoutError(f'Capture non lisible après 10 s : {last_capture_error}')
        assert captured.convert('L').getextrema()[1] > 100, 'Capture vide'
        captured.save(p / (name + '.png'))
        captured.thumbnail((760, 500))
        captured.save(p / (name + '-s.png'))
        captured.close()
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
        if action == 'Narrow':
            w.MoveWindow(h, 80, 80, 900, 780, True)
            time.sleep(0.35)
            rect = w.GetWindowRect(h)
            assert (rect[2] - rect[0], rect[3] - rect[1]) == (900, 780), \
                f'Redimensionnement étroit inattendu : {rect}.'
            return ''
        if action == 'CloseX':
            w.PostMessage(h, 0x0112, 0xF060, 0)
            time.sleep(0.35)
            return ''
        if action == 'Alt+F4':
            w.PostMessage(h, 0x0104, 0x73, 0x203E0001)
            w.PostMessage(h, 0x0105, 0x73, 0xE03E0001)
            time.sleep(0.35)
            return ''
        result = subprocess.run(['powershell', '-NoProfile', '-File', str(root / 'tests' / 'ui.ps1'), str(h), action],
            check=False, startupinfo=isolated, creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True, text=True, encoding='cp850', errors='replace')
        if result.returncode != 0:
            print(result.stdout, result.stderr, flush=True)
            raise subprocess.CalledProcessError(result.returncode, result.args, result.stdout, result.stderr)
        time.sleep(0.35)
        return result.stdout.strip()

    def scroll_to_first_profile_lower_fields():
        script = f"""
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$root=[Windows.Automation.AutomationElement]::FromHandle([intptr]{int(h)})
$items=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
foreach($item in $items) {{
 try {{
  $scroll=$item.GetCurrentPattern([Windows.Automation.ScrollPattern]::Pattern)
  if($scroll.Current.VerticallyScrollable) {{
   $scroll.SetScrollPercent($scroll.Current.HorizontalScrollPercent,20.0)
   exit 0
  }}
 }} catch {{}}
}}
throw 'ScrollViewer inaccessible par UI Automation.'
"""
        result = subprocess.run(['powershell', '-NoProfile', '-Command', script],
            check=False, startupinfo=isolated, creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True, text=True, encoding='cp850', errors='replace')
        if result.returncode != 0:
            print(result.stdout, result.stderr, flush=True)
            raise subprocess.CalledProcessError(result.returncode, result.args, result.stdout, result.stderr)
        time.sleep(0.35)

    def assert_visible_profile_fields(labels):
        quoted_labels = ','.join("'" + label.replace("'", "''") + "'" for label in labels)
        script = f"""
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$root=[Windows.Automation.AutomationElement]::FromHandle([intptr]{int(h)})
$items=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
$labels=@({quoted_labels})
foreach($name in $labels) {{
 $edit=$items | Where-Object {{ $_.Current.Name -eq $name -and $_.Current.ControlType.ProgrammaticName -eq 'ControlType.Edit' }} | Select-Object -First 1
 $label=$items | Where-Object {{ $_.Current.Name -eq $name -and $_.Current.ControlType.ProgrammaticName -eq 'ControlType.Text' }} | Select-Object -First 1
 if(!$edit -or !$label) {{ throw "Champ ou libellé absent : $name" }}
 if($edit.Current.IsOffscreen -or $label.Current.IsOffscreen) {{ throw "Champ non visible dans l’état capturé : $name" }}
}}
"""
        result = subprocess.run(['powershell', '-NoProfile', '-Command', script],
            check=False, startupinfo=isolated, creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True, text=True, encoding='cp850', errors='replace')
        if result.returncode != 0:
            print(result.stdout, result.stderr, flush=True)
            raise subprocess.CalledProcessError(result.returncode, result.args, result.stdout, result.stderr)

    def text_bounds(name):
        safe_name = name.replace("'", "''")
        command = (
            'Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes;'
            f'$root=[Windows.Automation.AutomationElement]::FromHandle([intptr]{h});'
            '$items=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition);'
            f"$item=$items | ? {{$_.Current.ControlType.ProgrammaticName -eq 'ControlType.Text' -and $_.Current.Name -eq '{safe_name}'}} | select -First 1;"
            "if($item){$r=$item.Current.BoundingRectangle;[Console]::WriteLine(('{0}|{1}|{2}|{3}' -f $r.X,$r.Y,$r.Width,$r.Height))}"
        )
        result = subprocess.run(['powershell', '-NoProfile', '-Command', command],
            check=False, startupinfo=isolated, creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True, text=True, encoding='cp850', errors='replace')
        if result.returncode != 0:
            print(result.stdout, result.stderr, flush=True)
            raise subprocess.CalledProcessError(result.returncode, result.args, result.stdout, result.stderr)
        value = result.stdout.strip()
        return tuple(float(part) for part in value.split('|')) if value else None
    def scroll_to_percent(percent):
        command = (
            'Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes;'
            f'$root=[Windows.Automation.AutomationElement]::FromHandle([intptr]{h});'
            '$items=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition);'
            '$target=$null;foreach($item in $items){try{$candidate=$item.GetCurrentPattern([Windows.Automation.ScrollPattern]::Pattern);'
            'if($candidate.Current.VerticallyScrollable){$target=$candidate;break}}catch{}};'
            f'if($target){{$target.SetScrollPercent([Windows.Automation.ScrollPattern]::NoScroll,{percent:.1f});'
            "[Console]::WriteLine('True')}else{[Console]::WriteLine('False')}"
        )
        result = subprocess.run(['powershell', '-NoProfile', '-Command', command],
            check=False, startupinfo=isolated, creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True, text=True, encoding='cp850', errors='replace')
        if result.returncode != 0:
            print(result.stdout, result.stderr, flush=True)
            raise subprocess.CalledProcessError(result.returncode, result.args, result.stdout, result.stderr)
        return result.stdout.strip() == 'True'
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

    import hashlib, json, sqlite3
    from contextlib import closing
    from datetime import datetime, timezone
    with closing(sqlite3.connect(pathlib.Path(store.name) / 'state.sqlite3')) as db:
        project_id = db.execute('select id from projects').fetchone()[0]
    conversation_dir = pathlib.Path(store.name) / 'AtelierConversations'
    conversation_dir.mkdir()
    conversation_path = conversation_dir / (hashlib.sha256(project_id.encode('utf-8')).hexdigest().upper() + '.json')
    dialogue_messages = [
        {
            'role': 'user',
            'text': 'Je veux un poste de retouche photo utilisable hors ligne.',
            'created_at': datetime.now(timezone.utc).isoformat()
        },
        {
            'role': 'assistant',
            'text': 'Synthèse : Tu vises un poste photo local sur Arch Linux.\n'
                    'Conseil : Partir du flux de travail avant de choisir les applications.\n'
                    'Question : Quelle étape photo doit être la plus fluide en premier ?',
            'created_at': datetime.now(timezone.utc).isoformat()
        }
    ]
    def save_conversation(messages, draft=''):
        conversation_path.write_text(json.dumps({
            'project_id': project_id,
            'messages': messages,
            'draft': draft
        }, ensure_ascii=False), encoding='utf-8')
    save_conversation(dialogue_messages)
    ui('Projet')
    ui('Reprendre le dialogue')
    dialogue_text = ui('texts')
    assert 'Quelle étape photo doit être la plus fluide en premier ?' in dialogue_text, \
        'J2 : la capture du dialogue doit montrer une réponse structurée et une seule question.'
    assert 'Réponse libre' in dialogue_text, \
        'J2 : le champ de réponse vide doit avoir un libellé visible, pas seulement accessible.'
    assert dialogue_messages[1]['text'].count('?') == 1 and dialogue_text.count(
        'Quelle étape photo doit être la plus fluide en premier ?') == 1, \
        'J2 : le tour affiché doit contenir une seule question, sans duplication.'
    snap('dialogue')
    ui('=0Réponse conversationnelle non envoyée')
    ui('Alt+F4')
    proc.wait(timeout=10)
    conversation = json.loads(conversation_path.read_text(encoding='utf-8'))
    assert conversation['draft'] == 'Réponse conversationnelle non envoyée', \
        'J1.030 : la réponse non envoyée doit être conservée à la fermeture.'
    print('J1.030 brouillon conversationnel conservé à la fermeture.')

    proc, h = launch_client()
    ui('Ouvrir Aube OS')
    ui('Reprendre le dialogue')
    assert ui('value:0') == 'Réponse conversationnelle non envoyée', \
        'J1.030 : la réponse non envoyée doit être restaurée à la reprise.'
    snap('conversation-restored')
    ui('Projet')
    ui('Édition directe')
    ui('=0Réponse enregistrée automatiquement')
    time.sleep(1.6)
    with closing(sqlite3.connect(pathlib.Path(store.name) / 'state.sqlite3')) as db:
        row = db.execute('select data_json from framing').fetchone()
        data = json.loads(row[0]) if row else {}
    assert data.get('answers', [{}])[0].get('text') == 'Réponse enregistrée automatiquement', \
        'J1.026 : la modification doit être persistée sans clic sur Enregistrer ni navigation.'
    assert 'Brouillon enregistré' in ui('texts'), 'J1.029 : l’état de sauvegarde doit être visible.'
    print('J1.026 autosauvegarde confirmée.')
    snap('autosaved')

    ui('=0Réponse conservée par la croix')
    ui('CloseX')
    proc.wait(timeout=10)
    with closing(sqlite3.connect(pathlib.Path(store.name) / 'state.sqlite3')) as db:
        data = json.loads(db.execute('select data_json from framing').fetchone()[0])
    assert data['answers'][0]['text'] == 'Réponse conservée par la croix', \
        'J1.025 : la fermeture par la croix doit préserver la dernière saisie.'
    print('J1.025 fermeture par la croix confirmée.')

    proc, h = launch_client()
    ui('Ouvrir Aube OS')
    ui('Édition directe')
    assert ui('value:0') == 'Réponse conservée par la croix', \
        'J1.025 : la saisie doit être restaurée après fermeture par la croix.'
    ui('=0Réponse conservée par Alt+F4')
    ui('Alt+F4')
    proc.wait(timeout=10)
    with closing(sqlite3.connect(pathlib.Path(store.name) / 'state.sqlite3')) as db:
        data = json.loads(db.execute('select data_json from framing').fetchone()[0])
    assert data['answers'][0]['text'] == 'Réponse conservée par Alt+F4', \
        'J1.025/J1.027 : la fermeture de la fenêtre doit attendre et préserver la dernière saisie.'
    print('J1.027 Alt+F4 et reprise confirmés.')

    proc, h = launch_client()
    ui('Ouvrir Aube OS')
    ui('Édition directe')
    assert ui('value:0') == 'Réponse conservée par Alt+F4', \
        'J1.025 : la dernière saisie doit être restaurée après fermeture et redémarrage.'
    snap('framing-restored')
    for i, answer in enumerate(['Retoucher des photos', 'Photographes', 'Importer et trier', 'Développement RAW', 'PC Intel', 'Travail hors ligne', 'Vérifier le démarrage', 'Configuration retenue'], 1):
        ui('=0' + answer)
        if i == 1:
            ui('!Décision')
            ui('Enregistrer')
            snap('saved')
            ui('Paramètres')
            snap('settings')
            settings_path = pathlib.Path(store.name) / 'hermes-agent-profiles.json'
            ui('=0j4-primary')
            ui('!Effort de raisonnement Élevé · Cadrage')
            ui('=164000')
            ui('=20')
            ui('=3j4-fallback-a\nj4-fallback-b')
            ui('Enregistrer')
            assert not settings_path.exists(), 'J4 : un délai invalide ne doit pas être persisté.'
            assert '3600' in ui('texts'), 'J4 : le délai invalide doit recevoir une erreur visible.'
            ui('=290')
            ui('Enregistrer')
            assert 'Réglages Hermes enregistrés' in ui('texts'), 'J4 : la confirmation de sauvegarde doit être visible.'
            saved_profiles = json.loads(settings_path.read_text(encoding='utf-8'))
            guide_profile = next(profile for profile in saved_profiles if profile['Id'] == 'guide')
            assert guide_profile['Model'] == 'j4-primary' and guide_profile['ReasoningEffort'] == 'high'
            assert guide_profile['ContextLimitTokens'] == 64000 and guide_profile['TimeoutSeconds'] == 90
            assert guide_profile['FallbackModels'] == ['j4-fallback-a', 'j4-fallback-b']
            print('J4.015–018 profils Hermes sauvegardés sur stockage jetable.')
            scroll_to_first_profile_lower_fields()
            assert_visible_profile_fields([
                'Limite de contexte (tokens; vide = non définie)',
                'Délai de réponse (secondes, 1–3600)',
                'Modèles de secours · un par ligne'
            ])
            snap('settings-cadrage-lower')
            ui('CloseX')
            proc.wait(timeout=10)
            proc, h = launch_client()
            ui('Paramètres')
            assert ui('value:0') == 'j4-primary', 'J4 : le modèle doit être relu après redémarrage.'
            assert ui('value:1') == '64000', 'J4 : la limite de contexte doit être relue après redémarrage.'
            assert ui('value:2') == '90', 'J4 : le délai doit être relu après redémarrage.'
            assert ui('value:3').splitlines() == ['j4-fallback-a', 'j4-fallback-b'], \
                'J4 : la chaîne de secours doit être relue après redémarrage.'
            snap('settings-reloaded')
            scroll_to_first_profile_lower_fields()
            assert_visible_profile_fields([
                'Limite de contexte (tokens; vide = non définie)',
                'Délai de réponse (secondes, 1–3600)',
                'Modèles de secours · un par ligne'
            ])
            snap('settings-reloaded-cadrage-lower')
            print('J4.015–018 profils Hermes relus depuis le même stockage jetable.')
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

    time.sleep(1.6)
    with closing(sqlite3.connect(pathlib.Path(store.name) / 'state.sqlite3')) as db:
        draft_row = db.execute('select data_json, validated_at from framing').fetchone()
    assert draft_row and draft_row[1] is None, 'Les captures J2 doivent rester sur un brouillon non validé.'
    synthesis_data = json.loads(draft_row[0])
    previous_answer = synthesis_data['answers'][0]
    proposal_text = "Prévoir un flux local d'import, de classement et de retouche RAW."
    proposal_message = {
        'role': 'assistant',
        'text': 'Synthèse : Le besoin initial est conservé comme décision déclarée.\n'
                'Conseil : Garder le traitement photo local pour respecter le travail hors ligne.\n'
                'Question : Souhaites-tu réviser la formulation de la vision ?',
        'created_at': datetime.now(timezone.utc).isoformat(),
        'proposal': {
            'step': 1,
            'text': proposal_text,
            'kind': 'proposal',
            'previous_text': previous_answer['text'],
            'previous_kind': previous_answer['kind']
        }
    }
    save_conversation([dialogue_messages[0], proposal_message])
    ui('Projet')
    ui('Reprendre le dialogue')
    proposal_view = ui('texts')
    for expected in (
        'Proposition · Vision et intention',
        'Choix initial · Décision déclarée',
        previous_answer['text'],
        'Nouvelle formulation proposée',
        proposal_text
    ):
        assert expected in proposal_view, f'J2 : carte de proposition incomplète; texte absent : {expected}'
    proposal_buttons = ui('list')
    assert 'Appliquer la proposition' in proposal_buttons and 'brouillon' in proposal_buttons, \
        'J2 : une proposition applicable doit exposer son action avec son nom accessible.'
    snap('proposal')
    heading_bounds = text_bounds('Proposition · Vision et intention')
    assert heading_bounds is not None, 'J2 : le titre de la carte de proposition doit être exposé.'
    origin_x, origin_y = w.ClientToScreen(h, (0, 0))
    left, top, width, height = heading_bounds
    with Image.open(p / 'proposal.png') as proposal_image:
        assert top - origin_y >= proposal_image.height * 0.15, \
            'J2 : le titre doit rester sous l’en-tête du dialogue, pas être rogné par le défilement.'
        visible_heading = proposal_image.crop((
            round(left - origin_x), round(top - origin_y),
            round(left - origin_x + width), round(top - origin_y + height)
        )).convert('L')
        visible_heading.save(p / 'proposal-heading-region.png')
        assert visible_heading.getextrema()[1] > 100, \
            'J2 : le titre existe dans l’arbre UIA mais il est absent des pixels visibles de la capture.'
    ui('Afficher la synthèse structurée du cadrage')
    synthesis_view = ui('texts')
    for expected in (
        'Cahier de cadrage',
        'Brouillon · non validé',
        '7/7 rubriques renseignées',
        'Indicateur de présence uniquement',
        'Mission du projet',
        'Poste de retouche photo sur Arch Linux',
        'Données techniques structurées',
        'Démarrage UEFI',
        'Atteindre le bureau en VM UEFI',
        'À reprendre sans décision implicite'
    ):
        assert expected in synthesis_view, f'J2 : synthèse structurée incomplète; texte absent : {expected}'
    snap('synthesis')
    assert scroll_to_percent(35), 'J2 : le défilement intermédiaire de la synthèse doit être disponible.'
    time.sleep(.2)
    snap('synthesis-overview-middle')
    assert scroll_to_percent(65), 'J2 : le défilement intermédiaire de la synthèse doit être disponible.'
    time.sleep(.2)
    synthesis_middle = ui('texts')
    for expected in (
        'Données techniques structurées',
        'Exigences et critères',
        'Démarrage UEFI',
        'Atteindre le bureau en VM UEFI'
    ):
        assert expected in synthesis_middle, f'J2 : données structurées absentes de la synthèse; texte absent : {expected}'
    snap('synthesis-middle')
    assert scroll_to_percent(100), 'J2 : la fin de la synthèse longue doit être accessible sans masquer le dock.'
    time.sleep(.2)
    synthesis_bottom = ui('texts')
    for expected in (
        'Critères',
        'Exigences et critères',
        'Démarrage UEFI',
        'Atteindre le bureau en VM UEFI',
        'À reprendre sans décision implicite'
    ):
        assert expected in synthesis_bottom, f'J2 : fin de synthèse absente; texte absent : {expected}'
    snap('synthesis-lower')
    with closing(sqlite3.connect(pathlib.Path(store.name) / 'state.sqlite3')) as db:
        unchanged_data, unchanged_validation = db.execute(
            'select data_json, validated_at from framing').fetchone()
    assert json.loads(unchanged_data)['answers'][0] == previous_answer and unchanged_validation is None, \
        'Consulter les propositions et la synthèse ne doit ni réviser ni valider le brouillon.'
    ui('Retour au dialogue')
    ui('Projet')
    ui('Édition directe')
    ui('Valider le cadrage')
    snap('validated')
    with closing(sqlite3.connect(pathlib.Path(store.name) / 'state.sqlite3')) as db:
        validation_row = db.execute('select data_json, validated_at from framing').fetchone()
        assert validation_row[1], 'La validation explicite doit inscrire validated_at.'
        validation_data = json.loads(validation_row[0])
        assert validation_data['requirements'][0]['title'] == 'Démarrage UEFI'
        assert validation_data['requirements'][0]['acceptance'] == 'Atteindre le bureau en VM UEFI'
    ui('Projet')
    ui('Consulter le cadrage')
    snap('locked')
    assert ui('readonly:0') == 'True', 'Un cadrage validé doit être en lecture seule.'
    locked_texts = ui('texts')
    assert 'lecture seule' in locked_texts, 'L’état de validation doit être annoncé.'
    assert 'Cadrage validé' in locked_texts, 'L’état de sauvegarde ne doit pas revenir à brouillon après reprise.'
    import sqlite3
    with sqlite3.connect(pathlib.Path(store.name) / 'state.sqlite3') as db:
        data, stamp = db.execute('select data_json, validated_at from framing').fetchone()
        import json
        assert stamp and json.loads(data)['answers'][0]['text'] == 'Retoucher des photos'
        print('Cadrage enregistré, rouvert et validé.')
    db.close()

    ui('Accueil')
    ui('Créer un projet')
    ui('=0Alba OS')
    ui('=1Projet de recette pour vérifier le tri.')
    ui('Créer le projet')
    ui('Accueil')
    snap('catalog')
    ui('!Trier les projets : Nom A–Z')
    names = ui('texts')
    assert names.index('Alba OS') < names.index('Aube OS'), 'J1.004 : le tri alphabétique doit être appliqué.'
    print('J1.004 tri alphabétique confirmé.')

    ui('!Filtrer les projets : Validés')
    validated = ui('texts')
    assert 'Aube OS' in validated and 'Alba OS' not in validated, 'J1.004 : le filtre validé doit suivre le cadrage réel.'
    snap('catalog-validated')
    ui('!Filtrer les projets : Tous')
    ui('=0photo')
    by_mission = ui('texts')
    assert 'Aube OS' in by_mission and 'Alba OS' not in by_mission, 'J1.003 : la recherche doit inclure la mission.'
    ui('=0aucun résultat')
    empty = ui('texts')
    assert 'Aucun projet ne correspond' in empty, 'J1.003 : une recherche vide doit être expliquée.'
    snap('catalog-no-results')
    ui('=0')
    ui('!Filtrer les projets : À commencer')
    not_started = ui('texts')
    assert 'Alba OS' in not_started and 'Aube OS' not in not_started, 'J1.004 : le filtre « À commencer » doit refléter l’état.'
    print('J1.003 recherche et J1.004 filtres confirmés.')
    ui('Narrow')
    snap('catalog-narrow')
finally:
    if h and w.IsWindow(h):
        w.PostMessage(h, 16, 0, 0)
    proc.wait(6)