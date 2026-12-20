"""Installation réelle d'Info Télix, système par système.

Le programme d'installation embarque une archive ``payload.tar.xz`` (l'application
compilée par PyInstaller) et un ``manifest.json`` qui la décrit. Ce module
extrait l'archive, crée les raccourcis et inscrit l'application dans le
système. Chaque étape a une durée minimale pour que l'on voie l'installation
se dérouler.
"""

import base64
import json
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import time
from pathlib import Path

NOM = 'Info Télix'
SYSTEME = 'windows' if sys.platform == 'win32' else 'macos' if sys.platform == 'darwin' else 'linux'


# --------------------------------------------------------------- ressources

DEPOT = Path(__file__).resolve().parent.parent.parent
# En développement, les fichiers viennent directement du dépôt.
SOURCES_DEPOT = {
    ('data', 'icon.png'): DEPOT / 'packaging' / 'icon.png',
    ('data', 'LICENSE'): DEPOT / 'LICENSE',
}


def ressource(*parts):
    """Chemin d'un fichier embarqué (PyInstaller) ou du dépôt (développement)."""
    if hasattr(sys, '_MEIPASS'):
        return Path(sys._MEIPASS) / 'infotelix_setup' / Path(*parts)
    local = Path(__file__).resolve().parent / Path(*parts)
    return SOURCES_DEPOT.get(parts, local) if not local.exists() else local


def manifeste():
    """Description de l'archive embarquée, ou None en mode démonstration."""
    path = ressource('payload', 'manifest.json')
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding='utf-8'))


def version():
    m = manifeste()
    if m:
        return m['version']
    try:
        from infotelix import __version__
        return __version__
    except ImportError:
        return '?'


def taille_lisible(octets):
    for unite in ('octets', 'Ko', 'Mo', 'Go'):
        if octets < 1024 or unite == 'Go':
            return f'{octets:.0f} {unite}' if unite == 'octets' else f'{octets:.1f} {unite}'.replace('.', ',')
        octets /= 1024


# ------------------------------------------------------------------ options

def dossier_par_defaut():
    if SYSTEME == 'windows':
        base = os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData' / 'Local')
        return str(Path(base) / 'Programs' / NOM)
    if SYSTEME == 'macos':
        apps = Path('/Applications')
        return str(apps if os.access(apps, os.W_OK) else Path.home() / 'Applications')
    return str(Path.home() / '.local' / 'share' / 'infotelix')


def options_systeme():
    """Cases à cocher proposées : (clé, libellé, cochée par défaut)."""
    if SYSTEME == 'windows':
        return [('menu', 'Ajouter au menu Démarrer', True),
                ('bureau', 'Créer un raccourci sur le Bureau', True)]
    if SYSTEME == 'macos':
        return [('dock', 'Ajouter au Dock', True)]
    return [('menu', 'Ajouter au menu des applications', True),
            ('bureau', 'Créer un raccourci sur le Bureau', False),
            ('commande', 'Commande « infotelix » dans le terminal', True)]


def espace_libre(dossier):
    p = Path(dossier)
    while not p.exists() and p != p.parent:
        p = p.parent
    try:
        return shutil.disk_usage(p).free
    except OSError:
        return None


def chemin_application(dossier, m):
    """Chemin de l'exécutable (ou du paquet .app) une fois installé."""
    return Path(dossier) / m['executable']


def deja_installe(dossier, m):
    return m is not None and chemin_application(dossier, m).exists()


# ------------------------------------------------------------ installation

class Annule(Exception):
    pass


class Installation:
    """Déroule les étapes ; les rappels informent l'interface."""

    ETAPES = [
        ('Préparation', 'Vérification du dossier et de l\'archive', 0.06, 1.8),
        ('Copie des fichiers', 'Extraction de l\'application', 0.72, 8.5),
        ('Raccourcis', 'Création des raccourcis', 0.08, 1.6),
        ('Inscription', 'Inscription dans le système', 0.08, 1.5),
        ('Finalisation', 'Dernières vérifications', 0.06, 1.2),
    ]

    def __init__(self, dossier, choix, rappel_etape, rappel_progres, rappel_fichier):
        self.dossier = Path(dossier)
        self.choix = choix
        self.m = manifeste()
        self.etape = rappel_etape
        self.progres = rappel_progres
        self.fichier = rappel_fichier
        self.stop = False
        self._cree = []            # raccourcis et liens à défaire en cas d'annulation
        self._nouveau = False
        self._base = 0.0

    # Avancement d'une étape (fraction 0..1 de l'étape courante).
    def _avance(self, i, frac):
        self.progres(self._base + self.ETAPES[i][2] * min(max(frac, 0.0), 1.0))

    def _patiente(self, i, debut, duree, etapes=24):
        """Fait durer une étape courte, avec une progression régulière."""
        while True:
            if self.stop:
                raise Annule()
            t = (time.monotonic() - debut) / duree
            self._avance(i, t)
            if t >= 1:
                return
            time.sleep(duree / etapes)

    def executer(self):
        for i, (titre, _detail, poids, duree) in enumerate(self.ETAPES):
            self.etape(i)
            debut = time.monotonic()
            getattr(self, ('_preparer', '_copier', '_raccourcis', '_inscrire', '_finaliser')[i])(i, duree)
            self._patiente(i, debut, duree)
            self._base += poids
        self.progres(1.0)

    def annuler_modifications(self):
        """Défait une installation interrompue (rien n'est touché si c'était une mise à jour)."""
        for p in reversed(self._cree):
            try:
                if p.is_symlink() or p.is_file():
                    p.unlink()
            except OSError:
                pass
        if self._nouveau and self.m:
            cible = self.dossier / self.m['executable'] if SYSTEME == 'macos' else self.dossier
            shutil.rmtree(cible, ignore_errors=True)

    # 1. Préparation ---------------------------------------------------------
    def _preparer(self, i, duree):
        if self.m is None:
            return
        self.dossier.mkdir(parents=True, exist_ok=True)
        if not os.access(self.dossier, os.W_OK):
            raise PermissionError(f'Impossible d\'écrire dans {self.dossier}')
        libre = espace_libre(self.dossier)
        if libre is not None and libre < self.m['octets'] * 1.1:
            raise OSError('Espace disque insuffisant')
        app = chemin_application(self.dossier, self.m)
        if SYSTEME == 'macos':
            if app.exists():
                self.fichier(f'Suppression de l\'ancienne version : {app.name}', 0, 0)
                shutil.rmtree(app)
            self._nouveau = True
        else:
            interne = self.dossier / '_internal'
            if interne.exists():
                self.fichier('Suppression de l\'ancienne version', 0, 0)
                shutil.rmtree(interne)
            self._nouveau = not app.exists()

    # 2. Copie --------------------------------------------------------------
    def _copier(self, i, duree):
        m = self.m
        if m is None:                       # démonstration : fausse liste de fichiers
            noms = [f'_internal/demo/fichier-{n:03d}.bin' for n in range(240)]
            for n, nom in enumerate(noms, 1):
                if self.stop:
                    raise Annule()
                self.fichier(nom, n, len(noms))
                self._avance(i, n / len(noms))
                time.sleep(duree / len(noms))
            return
        debut = time.monotonic()
        total, fait, n = max(m['octets'], 1), 0, 0
        with tarfile.open(ressource('payload', m['archive']), 'r:*') as tar:
            for membre in tar:
                if self.stop:
                    raise Annule()
                tar.extract(membre, self.dossier, filter='data')
                n += 1
                fait += membre.size
                if membre.isfile():
                    self.fichier(membre.name, n, m['fichiers'])
                frac = fait / total
                self._avance(i, frac)
                # Rythme : la copie suit la durée prévue sans la dépasser.
                retard = debut + duree * frac - time.monotonic()
                if retard > 0:
                    time.sleep(min(retard, 0.25))

    # 3. Raccourcis -----------------------------------------------------------
    def _raccourcis(self, i, duree):
        if self.m is None:
            return
        app = chemin_application(self.dossier, self.m)
        if SYSTEME == 'windows':
            self._raccourcis_windows(app)
        elif SYSTEME == 'macos':
            if self.choix.get('dock'):
                self._dock_macos(app)
        else:
            self._raccourcis_linux(app)

    def _raccourcis_windows(self, exe):
        script = [
            '[Console]::OutputEncoding = [Text.Encoding]::UTF8',
            '$w = New-Object -ComObject WScript.Shell',
        ]
        for cle, dossier in (('menu', 'Programs'), ('bureau', 'Desktop')):
            if self.choix.get(cle):
                script += [
                    f"$p = Join-Path ([Environment]::GetFolderPath('{dossier}')) '{NOM}.lnk'",
                    '$s = $w.CreateShortcut($p)',
                    f"$s.TargetPath = '{exe}'",
                    f"$s.WorkingDirectory = '{exe.parent}'",
                    f"$s.IconLocation = '{exe}'",
                    "$s.Description = 'Émulateur de Minitel'",
                    '$s.Save()',
                    'Write-Output $p',
                ]
        sortie = powershell('\n'.join(script))
        self.raccourcis = [l.strip() for l in sortie.splitlines() if l.strip()]
        self._cree += [Path(p) for p in self.raccourcis]

    def _dock_macos(self, app):
        entree = ('<dict><key>tile-data</key><dict><key>file-data</key><dict>'
                  f'<key>_CFURLString</key><string>{app}</string>'
                  '<key>_CFURLStringType</key><integer>0</integer></dict></dict></dict>')
        subprocess.run(['defaults', 'write', 'com.apple.dock', 'persistent-apps', '-array-add', entree],
                       check=False, capture_output=True)
        subprocess.run(['killall', 'Dock'], check=False, capture_output=True)

    def _raccourcis_linux(self, exe):
        exe.chmod(exe.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        share = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share')
        icone = share / 'icons' / 'hicolor' / '256x256' / 'apps' / 'infotelix.png'
        icone.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ressource('data', 'icon.png'), icone)
        self._cree.append(icone)
        bureau_txt = (
            '[Desktop Entry]\nType=Application\nName=Info Télix\n'
            'Comment=Émulateur de terminal Minitel / Vidéotex\n'
            f'Exec="{exe}" %f\nIcon=infotelix\nTerminal=false\n'
            'Categories=Network;Emulator;\nMimeType=application/x-videotex;\n'
        )
        if self.choix.get('menu'):
            p = share / 'applications' / 'infotelix.desktop'
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(bureau_txt, encoding='utf-8')
            self._cree.append(p)
            subprocess.run(['update-desktop-database', str(p.parent)], check=False, capture_output=True)
        if self.choix.get('bureau'):
            d = dossier_bureau_linux()
            if d:
                p = d / 'infotelix.desktop'
                p.write_text(bureau_txt, encoding='utf-8')
                p.chmod(0o755)
                self._cree.append(p)
                subprocess.run(['gio', 'set', str(p), 'metadata::trusted', 'true'],
                               check=False, capture_output=True)
        if self.choix.get('commande'):
            lien = Path.home() / '.local' / 'bin' / 'infotelix'
            lien.parent.mkdir(parents=True, exist_ok=True)
            if lien.is_symlink() or lien.exists():
                lien.unlink()
            lien.symlink_to(exe)
            self._cree.append(lien)

    # 4. Inscription ----------------------------------------------------------
    def _inscrire(self, i, duree):
        if self.m is None:
            return
        if SYSTEME == 'windows':
            self._inscrire_windows()
        elif SYSTEME == 'linux':
            self._desinstalleur_linux()

    def _inscrire_windows(self):
        import winreg
        exe = chemin_application(self.dossier, self.m)
        script = self.dossier / 'desinstaller.cmd'
        lignes = [
            '@echo off',
            'chcp 65001 >nul',
            'if /i not "%~dp0"=="%TEMP%\\" (',
            '  copy /y "%~f0" "%TEMP%\\desinstaller-infotelix.cmd" >nul',
            '  start "" "%TEMP%\\desinstaller-infotelix.cmd"',
            '  exit /b',
            ')',
            f'echo Désinstallation d\'{NOM}...',
            'taskkill /im InfoTelix.exe /f >nul 2>&1',
            'timeout /t 1 /nobreak >nul',
        ]
        lignes += [f'del /f /q "{p}" >nul 2>&1' for p in getattr(self, 'raccourcis', [])]
        lignes += [
            'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\InfoTelix" /f >nul 2>&1',
            f'rmdir /s /q "{self.dossier}"',
            f'echo {NOM} a été désinstallé.',
            'timeout /t 3 >nul',
            '(goto) 2>nul & del "%~f0"',
        ]
        script.write_text('\r\n'.join(lignes) + '\r\n', encoding='utf-8')
        cle = winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                               r'Software\Microsoft\Windows\CurrentVersion\Uninstall\InfoTelix')
        valeurs = {
            'DisplayName': NOM,
            'DisplayVersion': self.m['version'],
            'Publisher': NOM,
            'DisplayIcon': str(exe),
            'InstallLocation': str(self.dossier),
            'UninstallString': f'"{script}"',
            'URLInfoAbout': 'https://github.com/baptistebrft/InfoTelixEmulate',
        }
        for nom, val in valeurs.items():
            winreg.SetValueEx(cle, nom, 0, winreg.REG_SZ, val)
        winreg.SetValueEx(cle, 'EstimatedSize', 0, winreg.REG_DWORD, self.m['octets'] // 1024)
        winreg.SetValueEx(cle, 'NoModify', 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(cle, 'NoRepair', 0, winreg.REG_DWORD, 1)
        winreg.CloseKey(cle)

    def _desinstalleur_linux(self):
        script = self.dossier / 'desinstaller.sh'
        cibles = ' '.join(f'"{p}"' for p in self._cree)
        script.write_text(
            '#!/bin/sh\n'
            f'# Désinstalle {NOM}.\n'
            f'rm -f {cibles}\n'
            f'rm -rf "{self.dossier}"\n'
            f'echo "{NOM} a été désinstallé."\n',
            encoding='utf-8')
        script.chmod(0o755)

    # 5. Finalisation ---------------------------------------------------------
    def _finaliser(self, i, duree):
        if self.m is None:
            return
        if not chemin_application(self.dossier, self.m).exists():
            raise FileNotFoundError('L\'application n\'a pas été trouvée après la copie')


# ------------------------------------------------------------------ outils

def powershell(script):
    """Lance un script PowerShell sans fenêtre ; renvoie sa sortie."""
    code = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    res = subprocess.run(
        ['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', code],
        capture_output=True, creationflags=0x08000000)
    if res.returncode != 0:
        raise OSError('Création des raccourcis impossible : ' + res.stderr.decode('utf-8', 'replace')[:200])
    return res.stdout.decode('utf-8', 'replace')


def dossier_bureau_linux():
    try:
        res = subprocess.run(['xdg-user-dir', 'DESKTOP'], capture_output=True, text=True)
        p = Path(res.stdout.strip())
        if res.returncode == 0 and p.is_dir() and p != Path.home():
            return p
    except OSError:
        pass
    for nom in ('Bureau', 'Desktop'):
        p = Path.home() / nom
        if p.is_dir():
            return p
    return None


def lancer(dossier):
    """Démarre l'application installée, détachée du programme d'installation."""
    m = manifeste()
    if m is None:
        return
    app = chemin_application(dossier, m)
    if SYSTEME == 'windows':
        subprocess.Popen([str(app)], cwd=str(app.parent), creationflags=0x00000008 | 0x00000200)
    elif SYSTEME == 'macos':
        subprocess.Popen(['open', str(app)])
    else:
        env = {k: v for k, v in os.environ.items() if k not in ('LD_LIBRARY_PATH', 'QT_PLUGIN_PATH')}
        subprocess.Popen([str(app)], cwd=str(app.parent), start_new_session=True, env=env)
