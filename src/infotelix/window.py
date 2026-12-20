"""Fenêtre principale : boîtier du terminal, écran et clavier cliquable."""
import os
import time

from PySide6.QtCore import QByteArray, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QKeySequence, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QFileDialog, QGridLayout, QHBoxLayout,
                               QInputDialog, QLabel, QMainWindow, QMessageBox,
                               QVBoxLayout, QWidget)

from . import __version__, skin
from .connection import Connection
from .keyboard import FUNCTION_SHORTCUTS, translate
from .pages import status_message, welcome_page
from .screen import ScreenWidget
from .videotex import FUNCTION_KEYS, Terminal, encode_text

DEFAULT_SERVER = 'wss://cli.kozo.ovh:8181/'
PRESET_SERVERS = [
    ('Info Télix', 'wss://cli.kozo.ovh:8181/'),
    ('MiniPavi', 'wss://go.minipavi.fr:8181/'),
]

CASE = QColor('#c0c0c0')
CASE_EDGE = QColor('#808080')
BEZEL = QColor('#202020')

STYLE = """
QMainWindow, QDialog, QMessageBox, QInputDialog { background: #c0c0c0; }
QMenuBar { background: #c0c0c0; color: #000; border-bottom: 1px solid #808080; }
QMenuBar::item { padding: 3px 8px; background: transparent; }
QMenuBar::item:selected, QMenuBar::item:pressed { background: #000080; color: #fff; }
QMenu { background: #c0c0c0; color: #000; border: 2px solid; padding: 2px;
        border-color: #dfdfdf #000 #000 #dfdfdf; }
QMenu::item { padding: 3px 24px 3px 20px; }
QMenu::item:selected { background: #000080; color: #fff; }
QMenu::item:disabled { color: #808080; }
QMenu::separator { height: 2px; margin: 3px 2px; background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #808080, stop:0.5 #808080, stop:0.51 #fff, stop:1 #fff); }
QMenu::indicator { width: 12px; height: 12px; left: 4px; }
QStatusBar { background: #c0c0c0; color: #000; border-top: 1px solid #fff; }
QStatusBar::item { border: 1px solid; border-color: #808080 #fff #fff #808080; }
QStatusBar QLabel { color: #000; padding: 0 6px; }
"""

def app_icon():
    pm = QPixmap(256, 256)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(CASE_EDGE, 6))
    p.setBrush(CASE)
    p.drawRoundedRect(20, 16, 216, 224, 28, 28)
    p.setPen(Qt.NoPen)
    p.setBrush(BEZEL)
    p.drawRoundedRect(44, 40, 168, 130, 14, 14)
    p.setBrush(QColor('#2b47e8'))
    p.drawRect(62, 58, 132, 26)
    p.setBrush(QColor('#f4f4f0'))
    for i, x in enumerate(range(62, 194, 22)):
        p.drawRect(x, 100 + (i % 2) * 14, 14, 10)
    p.setBrush(QColor('#7d2a22'))
    p.drawRoundedRect(172, 192, 40, 22, 5, 5)
    p.setBrush(QColor('#3e3833'))
    for x in range(44, 150, 28):
        p.drawRoundedRect(x, 192, 22, 22, 4, 4)
    p.end()
    return QIcon(pm)


WALLPAPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'fond.jpg')


class Body(QWidget):
    """Fond de la fenêtre (fond d'écran flouté) ; reçoit le clavier PC pour le terminal."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAutoFillBackground(False)
        self.key_handler = None
        self.key_release_handler = None
        self.wallpaper = skin.Wallpaper()
        self.panels = []

    def paintEvent(self, event):
        p = QPainter(self)
        self.wallpaper.paint(p, self.rect())
        # Ombre portée des panneaux, décalée de 3 pixels.
        for w in self.panels:
            if w.isVisible():
                g = w.geometry()
                p.fillRect(g.translated(3, 3), QColor(0, 0, 0, 70))
                p.fillRect(g.translated(2, 2), QColor(0, 0, 0, 50))
        p.end()

    def keyPressEvent(self, event):
        if self.key_handler and self.key_handler(event):
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if self.key_release_handler:
            self.key_release_handler(event)
        super().keyReleaseEvent(event)

    def focusNextPrevChild(self, forward):
        return False   # Tab reste au terminal


ALPHA_ROWS = [
    [('1', '!'), ('2', '"'), ('3', '#'), ('4', '$'), ('5', '%'), ('6', '&'),
     ('7', "'"), ('8', '('), ('9', ')'), ('0', '@'), ('*', '*'), ('#', '#')],
    [('A',), ('Z',), ('E',), ('R',), ('T',), ('Y',), ('U',), ('I',), ('O',), ('P',),
     ('-', '_'), ('+', '=')],
    [('Q',), ('S',), ('D',), ('F',), ('G',), ('H',), ('J',), ('K',), ('L',), ('M',),
     ('/', '\\'), ('<', '>')],
    [('W',), ('X',), ('C',), ('V',), ('B',), ('N',), (',', ';'), ('.', ':'), ('?', '!'),
     ("'", '"')],
]

# Deux rangées de touches de fonction, comme sur le Minitel 1B.
FUNCTION_LAYOUT = [
    ('Sommaire', 'Annulation', 'Retour', 'Répétition'),
    ('Guide', 'Correction', 'Suite', 'Envoi'),
]
FUNCTION_CAPTION = {
    'Sommaire': 'F6', 'Annulation': 'Échap', 'Retour': 'F2', 'Répétition': 'F3',
    'Guide': 'F4', 'Correction': 'F7', 'Suite': 'F8', 'Envoi': 'Entrée',
}


class MainWindow(QMainWindow):
    def __init__(self, server=None, autoconnect=None, color=None, vdt=None):
        super().__init__()
        self.settings = QSettings('InfoTelix', 'InfoTelix')
        self.server = server or self.settings.value('server', DEFAULT_SERVER)
        self.recent = self.settings.value('recent', []) or []
        if isinstance(self.recent, str):
            self.recent = [self.recent]
        self.shift_sticky = False
        self.phys_shift = False
        self.state = 'offline'          # offline | connecting | online
        self.capture = bytearray()
        self.connected_at = None

        self.setWindowTitle('Info Télix')
        self.setWindowIcon(app_icon())
        self.setStyleSheet(STYLE)

        self.connection = Connection(self)
        self.connection.received.connect(self._on_received)
        self.connection.connected.connect(self._on_connected)
        self.connection.disconnected.connect(self._on_disconnected)

        self.terminal = Terminal(send=self.connection.send, bell=QApplication.beep)
        self._build_ui()
        self._build_menus()

        use_color = color if color is not None else self.settings.value('color', True, type=bool)
        self.act_color.setChecked(use_color)
        self.act_mono.setChecked(not use_color)
        self.screen.set_color(use_color)
        self.btn_color.setChecked(use_color)
        self.btn_color.toggled.connect(self._set_color)
        crt = self.settings.value('scanlines', True, type=bool)
        self.act_scan.setChecked(crt)
        self.screen.set_scanlines(crt)
        kb = self.settings.value('show_keyboard', False, type=bool)
        self.act_kb.setChecked(kb)
        self._set_keyboard_visible(kb)
        self.act_auto.setChecked(self.settings.value('autoconnect', False, type=bool))
        self._apply_wallpaper(self.settings.value('wallpaper', 'paysage'),
                              self.settings.value('wallpaper_path', ''))

        geometry = self.settings.value('geometry')
        if isinstance(geometry, QByteArray) and not geometry.isEmpty():
            self.restoreGeometry(geometry)
        else:
            self._default_size(kb)

        self._update_status()
        if vdt:
            self.open_vdt(vdt)
        else:
            self.show_welcome()
        auto = autoconnect if autoconnect is not None else self.act_auto.isChecked()
        if auto:
            QTimer.singleShot(300, self.connect_service)
        self.body.setFocus()

    # ------------------------------------------------------------ interface
    def _build_ui(self):
        self.body = Body()
        self.body.key_handler = self._on_key
        self.body.key_release_handler = self._on_key_release
        self.setCentralWidget(self.body)

        outer = QHBoxLayout(self.body)
        outer.setContentsMargins(14, 14, 16, 16)
        outer.setSpacing(12)

        left = QVBoxLayout()
        left.setSpacing(12)
        outer.addLayout(left, 1)

        # Écran dans son cadre en relief.
        screen_panel = skin.Panel('raised')
        sp = QVBoxLayout(screen_panel)
        sp.setContentsMargins(8, 8, 8, 8)
        self.screen = ScreenWidget(self.terminal)
        self.screen.clicked.connect(self.body.setFocus)
        self.screen.functionClicked.connect(self.press_function)
        sp.addWidget(self.screen)
        left.addWidget(screen_panel, 1)

        # Clavier alphanumérique (masqué par défaut : le clavier du PC suffit).
        self.keyboard = skin.Panel('raised')
        alpha = QGridLayout(self.keyboard)
        alpha.setContentsMargins(8, 8, 8, 8)
        alpha.setHorizontalSpacing(3)
        alpha.setVerticalSpacing(3)
        self.alpha_keys = []
        for r, row in enumerate(ALPHA_ROWS):
            offset = (0, 1, 1, 2)[r]
            for c, spec in enumerate(row):
                key = skin.Key(spec[0], 'alpha')
                key.clicked.connect(lambda _=False, s=spec: self._alpha_clicked(s))
                alpha.addWidget(key, r, c * 2 + offset, 1, 2)
                self.alpha_keys.append((key, spec))
        bottom = 4
        self.shift_key = skin.Key('Maj', 'alpha')
        self.shift_key.setCheckable(True)
        self.shift_key.setToolTip('Majuscule (verrouillée pour la touche suivante)')
        self.shift_key.toggled.connect(self._shift_toggled)
        alpha.addWidget(self.shift_key, bottom, 0, 1, 4)
        space = skin.Key('', 'alpha')
        space.setToolTip('Espace')
        space.clicked.connect(lambda: self._send_typed(b' '))
        alpha.addWidget(space, bottom, 4, 1, 14)
        arrows = [('←', b'\x1b[D'), ('↑', b'\x1b[A'), ('↓', b'\x1b[B'), ('→', b'\x1b[C')]
        self.arrow_keys = {}
        for i, (label, seq) in enumerate(arrows):
            key = skin.Key(label, 'alpha')
            key.clicked.connect(lambda _=False, s=seq: self._send_typed(s))
            alpha.addWidget(key, bottom, 18 + i * 2, 1, 2)
            self.arrow_keys[seq] = key
        for c in range(26):
            alpha.setColumnStretch(c, 1)
        left.addWidget(self.keyboard, 0)

        # Touches de fonction : Cx/Fin à gauche, deux rangées de quatre.
        deck = skin.Panel('raised')
        dl = QHBoxLayout(deck)
        dl.setContentsMargins(6, 6, 6, 6)
        dl.setSpacing(6)
        self.function_buttons = {}
        power = skin.Key('Cx / Fin', 'power', 'F9')
        power.setFixedWidth(86)
        power.setToolTip('Connexion / Fin (F9)\nMaj + Cx/Fin : envoie la touche au service sans raccrocher')
        power.clicked.connect(lambda: self.press_function('Connexion/Fin', from_click=True))
        dl.addWidget(power)
        self.function_buttons['Connexion/Fin'] = power
        grid = QGridLayout()
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(4)
        for r, row in enumerate(FUNCTION_LAYOUT):
            for c, name in enumerate(row):
                key = skin.Key(name, 'envoi' if name == 'Envoi' else 'fn', FUNCTION_CAPTION[name])
                shortcut = ' · '.join(s for s in FUNCTION_SHORTCUTS[name] if s)
                key.setToolTip(f'{name} ({shortcut})')
                key.clicked.connect(lambda _=False, n=name: self.press_function(n, from_click=True))
                grid.addWidget(key, r, c)
                self.function_buttons[name] = key
        dl.addLayout(grid, 1)
        left.addWidget(deck, 0)

        # Panneau latéral : services et compteur.
        rail = skin.Panel('raised')
        rail.setFixedWidth(128)
        rl = QVBoxLayout(rail)
        rl.setContentsMargins(8, 8, 8, 8)
        rl.setSpacing(6)
        rl.addWidget(skin.Plaque())
        rl.addSpacing(4)
        self.btn_call = skin.ServiceButton('Appeler', 'F9')
        self.btn_call.clicked.connect(lambda: self.press_function('Connexion/Fin', from_click=True))
        btn_services = skin.ServiceButton('Services', 'Ctrl+L')
        btn_services.clicked.connect(self.choose_server)
        btn_copy = skin.ServiceButton('Copier', '')
        btn_copy.setToolTip("Copier le texte de l'écran (Ctrl+Maj+C)")
        btn_copy.clicked.connect(self.copy_text)
        btn_shot = skin.ServiceButton('Capture', 'Ctrl+S')
        btn_shot.setToolTip("Enregistrer une image de l'écran")
        btn_shot.clicked.connect(self.save_screenshot)
        btn_open = skin.ServiceButton('Ouvrir', 'Ctrl+O')
        btn_open.setToolTip('Afficher une page Vidéotex enregistrée (.vdt)')
        btn_open.clicked.connect(lambda: self.open_vdt())
        self.btn_color = skin.ServiceButton('Couleur', '')
        self.btn_color.setCheckable(True)
        self.btn_color.setToolTip('Écran couleur ou monochrome (Minitel 1B)')
        self.btn_kb = skin.ServiceButton('Clavier', 'Ctrl+K')
        self.btn_kb.setCheckable(True)
        self.btn_kb.setToolTip("Afficher le clavier du Minitel à l'écran")
        for b in (self.btn_call, btn_services, btn_open, btn_copy, btn_shot, self.btn_color, self.btn_kb):
            rl.addWidget(b)
        rl.addStretch(1)
        self.duration = skin.SegmentDisplay('Durée')
        rl.addWidget(self.duration)
        rl.addSpacing(2)
        rl.addWidget(skin.Separator())
        self.indicator = skin.Indicator()
        rl.addWidget(self.indicator)
        outer.addWidget(rail, 0)
        self.body.panels = [screen_panel, self.keyboard, deck, rail]

        self.clock = QTimer(self)
        self.clock.timeout.connect(self._tick)
        self.clock.start(1000)

        self.status_state = QLabel()
        self.status_server = QLabel()
        self.status_echo = QLabel()
        self.statusBar().addWidget(self.status_state, 1)
        self.statusBar().addPermanentWidget(self.status_echo)
        self.statusBar().addPermanentWidget(self.status_server)
        self.statusBar().setSizeGripEnabled(True)

    def _build_menus(self):
        mb = self.menuBar()
        m = mb.addMenu('&Fichier')
        self.act_connect = QAction('Connexion / Fin\tF9', self)
        self.act_connect.triggered.connect(lambda: self.press_function('Connexion/Fin', from_click=True))
        m.addAction(self.act_connect)
        a = QAction('Changer de service…', self)
        a.setShortcut(QKeySequence('Ctrl+L'))
        a.triggered.connect(self.choose_server)
        m.addAction(a)
        m.addSeparator()
        a = QAction('Ouvrir une page Vidéotex (.vdt)…', self)
        a.setShortcut(QKeySequence.Open)
        a.triggered.connect(lambda: self.open_vdt())
        m.addAction(a)
        a = QAction('Enregistrer le flux reçu…', self)
        a.setShortcut(QKeySequence('Ctrl+Shift+S'))
        a.triggered.connect(self.save_stream)
        m.addAction(a)
        a = QAction("Capture d'écran…", self)
        a.setShortcut(QKeySequence('Ctrl+S'))
        a.triggered.connect(self.save_screenshot)
        m.addAction(a)
        a = QAction("Copier le texte de l'écran", self)
        a.setShortcut(QKeySequence('Ctrl+Shift+C'))
        a.triggered.connect(self.copy_text)
        m.addAction(a)
        m.addSeparator()
        a = QAction('Quitter', self)
        a.setShortcut(QKeySequence('Ctrl+Q'))
        a.triggered.connect(self.close)
        m.addAction(a)

        m = mb.addMenu('&Affichage')
        group = QActionGroup(self)
        self.act_color = QAction('Écran couleur', self, checkable=True)
        self.act_mono = QAction('Écran monochrome (Minitel 1B)', self, checkable=True)
        for act in (self.act_color, self.act_mono):
            group.addAction(act)
            m.addAction(act)
        self.act_color.triggered.connect(lambda: self._set_color(True))
        self.act_mono.triggered.connect(lambda: self._set_color(False))
        m.addSeparator()
        self.act_scan = QAction('Trame du tube cathodique', self, checkable=True)
        self.act_scan.toggled.connect(self._set_scanlines)
        m.addAction(self.act_scan)
        self.act_kb = QAction('Clavier à l\'écran', self, checkable=True)
        self.act_kb.setShortcut(QKeySequence('Ctrl+K'))
        self.act_kb.toggled.connect(self._set_keyboard_visible)
        self.btn_kb.toggled.connect(self.act_kb.setChecked)
        m.addAction(self.act_kb)
        wm = m.addMenu("Fond d'écran")
        wgroup = QActionGroup(self)
        self.act_wall = {}
        for key, label in (('paysage', 'Paysage (flouté)'), ('image', 'Image personnelle…'),
                           ('uni', 'Uni')):
            act = QAction(label, self, checkable=True)
            act.triggered.connect(lambda _=False, k=key: self._choose_wallpaper(k))
            wgroup.addAction(act)
            wm.addAction(act)
            self.act_wall[key] = act
        m.addSeparator()
        a = QAction('Plein écran', self)
        a.setShortcut(QKeySequence('F11'))
        a.triggered.connect(self.toggle_fullscreen)
        m.addAction(a)

        m = mb.addMenu('&Options')
        self.act_auto = QAction('Connexion automatique au démarrage', self, checkable=True)
        self.act_auto.toggled.connect(lambda v: self.settings.setValue('autoconnect', v))
        m.addAction(self.act_auto)
        a = QAction('Réinitialiser le terminal', self)
        a.triggered.connect(self.reset_terminal)
        m.addAction(a)

        m = mb.addMenu('&Aide')
        a = QAction('Touches du clavier', self)
        a.triggered.connect(self.show_keys)
        m.addAction(a)
        a = QAction('À propos d\'Info Télix', self)
        a.triggered.connect(self.show_about)
        m.addAction(a)

    # --------------------------------------------------------- affichage
    def _set_color(self, color):
        self.screen.set_color(color)
        self.btn_color.setChecked(color)
        (self.act_color if color else self.act_mono).setChecked(True)
        self.settings.setValue('color', color)

    def _apply_wallpaper(self, kind, path=''):
        if kind == 'image' and not self.body.wallpaper.load(path, blur=True):
            kind = 'paysage'
        if kind == 'paysage':
            self.body.wallpaper.load(WALLPAPER)
        elif kind == 'uni':
            self.body.wallpaper.load('')
        self.act_wall[kind].setChecked(True)
        self.body.update()
        return kind

    def _choose_wallpaper(self, kind):
        path = ''
        if kind == 'image':
            path, _ = QFileDialog.getOpenFileName(
                self, "Fond d'écran", '', 'Images (*.jpg *.jpeg *.png *.bmp *.webp)')
            if not path:
                self.act_wall[self.settings.value('wallpaper', 'paysage')].setChecked(True)
                return
        kind = self._apply_wallpaper(kind, path)
        self.settings.setValue('wallpaper', kind)
        self.settings.setValue('wallpaper_path', path)

    def _set_scanlines(self, enabled):
        self.screen.set_scanlines(enabled)
        self.settings.setValue('scanlines', enabled)

    def _set_keyboard_visible(self, visible):
        was = not self.keyboard.isHidden()
        grow = self.keyboard.sizeHint().height() + 12
        self.keyboard.setVisible(visible)
        self.btn_kb.setChecked(visible)
        self.act_kb.setChecked(visible)
        self.settings.setValue('show_keyboard', visible)
        if self.isVisible() and not self.isMaximized() and not self.isFullScreen() and was != visible:
            self.resize(self.width(), self.height() + (grow if visible else -grow))

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _default_size(self, keyboard):
        avail = QApplication.primaryScreen().availableGeometry()
        chrome_h = 26 + 22 + 14 + 16 + 12 + 72 + 16 + (182 if keyboard else 0)
        chrome_w = 14 + 16 + 12 + 128 + 16
        screen_h = min(avail.height() - 70 - chrome_h, 600)
        screen_w = int(screen_h * 4 / 3)
        if screen_w + chrome_w > avail.width() - 40:
            screen_w = avail.width() - 40 - chrome_w
            screen_h = int(screen_w * 3 / 4)
        self.resize(screen_w + chrome_w, screen_h + chrome_h)

    def _tick(self):
        if self.state == 'online' and self.connected_at is not None:
            s = int(time.monotonic() - self.connected_at)
            self.duration.set_value(f'{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}')

    def _service_name(self):
        for name, url in PRESET_SERVERS:
            if url == self.server:
                return name.upper()
        host = self.server.split('://', 1)[-1].split('/', 1)[0].split(':', 1)[0]
        return host.upper()[:16]

    def _update_status(self):
        texts = {
            'offline': 'Hors ligne — appuyez sur Cx/Fin (F9)',
            'connecting': 'Appel du service…',
            'online': 'En ligne — les touches écrites sur la page (ENVOI, SUITE…) se cliquent',
        }
        self.status_state.setText(texts[self.state])
        self.status_server.setText(self.server)
        self.status_echo.setText('Écho local' if self.terminal.local_echo else '')
        self.indicator.set_state(self.state)
        self.btn_call.setText('Raccrocher' if self.state != 'offline' else 'Appeler')
        if self.state != 'online':
            self.duration.set_value('00:00:00' if self.state == 'connecting' else '--:--:--',
                                    self._service_name())
        else:
            self.duration.set_value('00:00:00', self._service_name())
        self.act_connect.setText('Fin de communication\tF9' if self.state != 'offline'
                                 else 'Connexion\tF9')
        self.screen.set_connected(self.state == 'online')

    def show_welcome(self):
        self.terminal.reset()
        self.terminal.feed(welcome_page(self.server, __version__))
        self.terminal.local_echo = True
        self.screen.schedule()

    def reset_terminal(self):
        if self.state != 'offline':
            self.connection.close()
        self.show_welcome()
        self._update_status()

    # ------------------------------------------------------------ clavier
    def _on_key(self, event):
        if event.key() == Qt.Key_Shift:
            self.phys_shift = True
            return True
        action = translate(event)
        if action is None:
            return False
        kind, value = action
        if kind == 'function':
            self.press_function(value)
        else:
            self._flash_for_bytes(value)
            self._send_typed(value, consume_shift=False)
        return True

    def _on_key_release(self, event):
        if event.key() == Qt.Key_Shift:
            self.phys_shift = False

    def _flash_for_bytes(self, data):
        if data in self.arrow_keys:
            self.arrow_keys[data].flash()
            return
        text = data.decode('latin-1') if len(data) == 1 else ''
        for key, spec in self.alpha_keys:
            if text and (text.upper() == spec[0] or text in spec):
                key.flash()
                return

    def _shifted(self):
        return self.shift_sticky or self.phys_shift or bool(
            QApplication.keyboardModifiers() & Qt.ShiftModifier)

    def _shift_toggled(self, checked):
        self.shift_sticky = checked

    def _release_sticky(self):
        if self.shift_sticky:
            self.shift_key.setChecked(False)

    def _alpha_clicked(self, spec):
        shifted = self._shifted()
        label = spec[0]
        if len(spec) == 1:
            # Lettre : minuscule si le mode minuscules est actif, inversé par Maj.
            lower = self.terminal.lowercase != shifted
            char = label.lower() if lower else label
        else:
            char = spec[1] if shifted else spec[0]
        self._send_typed(encode_text(char))
        self.body.setFocus()

    def _send_typed(self, data, consume_shift=True):
        if consume_shift:
            self._release_sticky()
        if self.state == 'online':
            self.connection.send(data)
            if self.terminal.local_echo:
                self.terminal.feed(data)
                self.screen.schedule()
        elif self.state == 'offline':
            # Hors connexion, le clavier écrit directement à l'écran.
            self.terminal.feed(data)
            self.screen.schedule()

    def press_function(self, name, from_click=False):
        shifted = self._shifted()
        button = self.function_buttons.get(name)
        if button and not from_click:
            button.flash()
        self._release_sticky()
        self.body.setFocus()
        if name == 'Connexion/Fin':
            if self.state == 'offline':
                self.connect_service()
            elif shifted and self.state == 'online':
                self.connection.send(FUNCTION_KEYS[name])
            else:
                self.hang_up()
            return
        if self.state == 'online':
            self.connection.send(FUNCTION_KEYS[name])
        elif name == 'Correction' and self.state == 'offline':
            self.terminal.feed(b'\x08 \x08')
            self.screen.schedule()

    # ----------------------------------------------------------- connexion
    def connect_service(self):
        if self.state != 'offline':
            return
        self.state = 'connecting'
        self._update_status()
        self.terminal.feed(status_message('Appel en cours...'))
        self.screen.schedule()
        self.connection.open(self.server)

    def hang_up(self):
        if self.state != 'offline':
            self.connection.close()

    def _on_connected(self):
        self.state = 'online'
        self.connected_at = time.monotonic()
        self.capture.clear()
        t = self.terminal
        t.local_echo = True
        t.lowercase = False
        t.page_mode = True
        t.drcs_g0 = t.drcs_g1 = False
        t.feed(status_message(''))
        self._update_status()
        if self.server not in self.recent:
            self.recent = ([self.server] + self.recent)[:8]
            self.settings.setValue('recent', self.recent)

    def _on_received(self, data):
        if len(self.capture) < 4_000_000:
            self.capture += data
        echo = self.terminal.local_echo
        self.terminal.feed(data)
        self.screen.schedule()
        if echo != self.terminal.local_echo:
            self._update_status()

    def _on_disconnected(self, reason):
        was = self.state
        self.state = 'offline'
        self.terminal.local_echo = True
        if reason:
            self.terminal.feed(status_message('Connexion impossible : ' + reason))
            self.statusBar().showMessage('Connexion impossible : ' + reason, 8000)
        elif was == 'online':
            self.terminal.feed(status_message(''))
        self.terminal.cursor_visible = False
        self.screen.schedule()
        self._update_status()

    def choose_server(self):
        items = []
        for _, url in PRESET_SERVERS:
            items.append(url)
        for url in [self.server] + list(self.recent):
            if url not in items:
                items.append(url)
        current = items.index(self.server) if self.server in items else 0
        url, ok = QInputDialog.getItem(
            self, 'Service', 'Adresse WebSocket du service (ws:// ou wss://) :',
            items, current, True)
        url = (url or '').strip()
        if not ok or not url:
            return
        if not url.startswith(('ws://', 'wss://')):
            QMessageBox.warning(self, 'Service', "L'adresse doit commencer par ws:// ou wss://.")
            return
        self.server = url
        self.settings.setValue('server', url)
        if self.state != 'offline':
            self.connection.close()
        else:
            self.show_welcome()
        self._update_status()

    # ------------------------------------------------------------ fichiers
    def open_vdt(self, path=None):
        if path is None:
            path, _ = QFileDialog.getOpenFileName(
                self, 'Ouvrir une page Vidéotex', '',
                'Pages Vidéotex (*.vdt *.vtx *.bin);;Tous les fichiers (*)')
            if not path:
                return
        try:
            with open(path, 'rb') as fh:
                data = fh.read()
        except OSError as exc:
            QMessageBox.warning(self, 'Ouvrir', f'Lecture impossible : {exc}')
            return
        if self.state == 'offline':
            self.terminal.reset()
        self.terminal.feed(data)
        self.screen.schedule()
        self.statusBar().showMessage(f'{os.path.basename(path)} : {len(data)} octets affichés', 5000)

    def save_stream(self):
        if not self.capture:
            QMessageBox.information(self, 'Enregistrer', "Aucun octet reçu depuis la dernière connexion.")
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Enregistrer le flux reçu', 'session.vdt',
                                              'Pages Vidéotex (*.vdt)')
        if path:
            with open(path, 'wb') as fh:
                fh.write(self.capture)

    def save_screenshot(self):
        path, _ = QFileDialog.getSaveFileName(self, "Capture d'écran", 'minitel.png', 'Image PNG (*.png)')
        if path:
            if not path.lower().endswith('.png'):
                path += '.png'
            self.screen.snapshot().save(path, 'PNG')

    def copy_text(self):
        lines = [self.terminal.text(r).rstrip() for r in range(1, 25)]
        QApplication.clipboard().setText('\n'.join(lines).rstrip() + '\n')
        self.statusBar().showMessage('Texte copié dans le presse-papiers', 3000)

    # -------------------------------------------------------------- aide
    def show_keys(self):
        rows = ''.join(
            f'<tr><td><b>{name}</b></td><td>{" · ".join(s for s in keys if s)}</td></tr>'
            for name, keys in FUNCTION_SHORTCUTS.items())
        QMessageBox.information(self, 'Touches du clavier', f"""
<table cellspacing="6">{rows}
<tr><td><b>Maj + Connexion/Fin</b></td><td>Maj + F9 (touche envoyée au service)</td></tr>
<tr><td><b>Flèches</b></td><td>Flèches du clavier</td></tr>
</table>
<p>Les lettres accentuées sont transmises comme sur un Minitel (jeu G2).<br>
Les touches de l'écran peuvent aussi être cliquées à la souris.</p>""")

    def show_about(self):
        QMessageBox.about(self, 'À propos d\'Info Télix', f"""
<p><b>Info Télix {__version__}</b></p>
<p>Émulateur de terminal Vidéotex (Minitel) pour Windows, macOS et Linux.<br>
Connexion aux services par WebSocket (passerelles MiniPavi et compatibles).</p>
<p>Licence MIT.</p>""")

    # ------------------------------------------------------------- sortie
    def closeEvent(self, event):
        self.settings.setValue('geometry', self.saveGeometry())
        self.connection.close()
        super().closeEvent(event)

    def sizeHint(self):
        return QSize(820, 700)
