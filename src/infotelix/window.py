"""Fenêtre principale : boîtier du terminal, écran et clavier cliquable."""
import os
import time

from PySide6.QtCore import QByteArray, QRectF, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import (QAction, QActionGroup, QColor, QIcon, QKeySequence,
                           QLinearGradient, QPainter, QPen, QPixmap)
from PySide6.QtWidgets import (QApplication, QFileDialog, QGridLayout, QHBoxLayout,
                               QInputDialog, QLabel, QMainWindow, QMessageBox,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from . import __version__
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

CASE = QColor('#d6cfbf')
CASE_EDGE = QColor('#a89f8c')
BEZEL = QColor('#262523')
PANEL = QColor('#c4bba7')
LABEL = QColor('#6d6657')

STYLE = """
QPushButton {
    font-size: 11px; font-weight: 600; border-radius: 5px; padding: 0 4px;
    min-height: 26px;
}
QPushButton[role="alpha"] {
    color: #efe9dc; border: 1px solid #1c1916; border-bottom: 3px solid #161310;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4b443e, stop:1 #383230);
}
QPushButton[role="alpha"]:hover { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #544c45, stop:1 #3f3935); }
QPushButton[role="alpha"]:pressed, QPushButton[role="alpha"][down="true"] {
    background: #2f2a26; border-bottom: 1px solid #161310; padding-top: 2px;
}
QPushButton[role="alpha"]:checked { background: #6a5d53; border-bottom: 1px solid #161310; }
QPushButton[role="function"] {
    color: #2c2925; border: 1px solid #9d9481; border-bottom: 3px solid #8b836f;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #f4f1ea, stop:1 #e1dbce);
    min-width: 84px;
}
QPushButton[role="function"]:hover { background: #f7f5ef; }
QPushButton[role="function"]:pressed, QPushButton[role="function"][down="true"] {
    background: #d6d0c2; border-bottom: 1px solid #8b836f; padding-top: 2px;
}
QPushButton[role="power"] {
    color: #f7efe6; border: 1px solid #4f1914; border-bottom: 3px solid #3f120e;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #93362a, stop:1 #772a21);
}
QPushButton[role="power"]:hover { background: #9b3a2d; }
QPushButton[role="power"]:pressed, QPushButton[role="power"][down="true"] {
    background: #66231c; border-bottom: 1px solid #3f120e; padding-top: 2px;
}
QLabel#brand { color: #7a7262; font-size: 12px; font-weight: 700; letter-spacing: 4px; }
QLabel#ledText { color: #7a7262; font-size: 10px; font-weight: 600; letter-spacing: 1px; }
QStatusBar { background: #e7e2d7; color: #3b3832; border-top: 1px solid #c9c1ae; }
QStatusBar QLabel { color: #4a463e; padding: 0 6px; }
QMenuBar { background: #e7e2d7; border-bottom: 1px solid #c9c1ae; }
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


class Key(QPushButton):
    """Touche du clavier : ne prend jamais le focus (le clavier PC reste actif)."""

    def __init__(self, label, role, parent=None):
        super().__init__(label, parent)
        self.setProperty('role', role)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._release = QTimer(self)
        self._release.setSingleShot(True)
        self._release.timeout.connect(lambda: self._show_down(False))

    def flash(self):
        """Montre la touche enfoncée quand elle est actionnée au clavier PC."""
        self._show_down(True)
        self._release.start(140)

    def _show_down(self, down):
        self.setProperty('down', 'true' if down else 'false')
        self.style().unpolish(self)
        self.style().polish(self)


class Body(QWidget):
    """Boîtier : dessine la coque, le cadre du tube et le panneau clavier."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.panel_top = None
        self.setFocusPolicy(Qt.StrongFocus)
        self.key_handler = None
        self.key_release_handler = None

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect()
        case = QLinearGradient(0, 0, 0, r.height())
        case.setColorAt(0.0, QColor('#ddd6c7'))
        case.setColorAt(1.0, QColor('#c9c1ae'))
        p.fillRect(r, case)
        if self.panel_top is not None:
            panel = QRectF(r).adjusted(14, 0, -14, -12)
            panel.setTop(self.panel_top)
            grad = QLinearGradient(panel.topLeft(), panel.bottomLeft())
            grad.setColorAt(0.0, QColor('#b3aa95'))
            grad.setColorAt(0.06, QColor('#c2b9a5'))
            grad.setColorAt(1.0, QColor('#c7bfab'))
            p.setPen(QPen(QColor('#a69d88'), 1))
            p.setBrush(grad)
            p.drawRoundedRect(panel, 10, 10)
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


class Led(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.on = False
        self.busy = False
        self.setFixedSize(12, 12)

    def set_state(self, on, busy=False):
        self.on, self.busy = on, busy
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        color = QColor('#d9a227') if self.busy else QColor('#39b54a') if self.on else QColor('#5d574c')
        p.setPen(QPen(QColor('#3a362f'), 1))
        p.setBrush(color)
        p.drawEllipse(1, 1, 10, 10)
        p.end()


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

FUNCTION_LAYOUT = [
    ('Sommaire', 'Annulation'),
    ('Retour', 'Répétition'),
    ('Guide', 'Correction'),
    ('Suite', 'Envoi'),
]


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
        crt = self.settings.value('scanlines', True, type=bool)
        self.act_scan.setChecked(crt)
        self.screen.set_scanlines(crt)
        kb = self.settings.value('keyboard', True, type=bool)
        self.act_kb.setChecked(kb)
        self._set_keyboard_visible(kb)
        self.act_auto.setChecked(self.settings.value('autoconnect', False, type=bool))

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

        outer = QVBoxLayout(self.body)
        outer.setContentsMargins(18, 14, 18, 12)
        outer.setSpacing(0)

        self.screen = ScreenWidget(self.terminal)
        self.screen.clicked.connect(self.body.setFocus)
        outer.addWidget(self.screen, 1)

        strip = QHBoxLayout()
        strip.setContentsMargins(10, 6, 12, 10)
        brand = QLabel('INFO TÉLIX')
        brand.setObjectName('brand')
        strip.addWidget(brand)
        strip.addStretch(1)
        self.led = Led()
        strip.addWidget(self.led)
        strip.addSpacing(6)
        self.led_text = QLabel('HORS LIGNE')
        self.led_text.setObjectName('ledText')
        strip.addWidget(self.led_text)
        outer.addLayout(strip)

        self.keyboard = QWidget()
        kb = QHBoxLayout(self.keyboard)
        kb.setContentsMargins(26, 12, 26, 20)
        kb.setSpacing(20)

        alpha = QGridLayout()
        alpha.setHorizontalSpacing(5)
        alpha.setVerticalSpacing(5)
        self.alpha_keys = []
        for r, row in enumerate(ALPHA_ROWS):
            offset = (0, 1, 1, 2)[r]
            for c, spec in enumerate(row):
                key = Key(spec[0], 'alpha')
                key.clicked.connect(lambda _=False, s=spec: self._alpha_clicked(s))
                alpha.addWidget(key, r, c * 2 + offset, 1, 2)
                self.alpha_keys.append((key, spec))
        bottom = 4
        self.shift_key = Key('Maj', 'alpha')
        self.shift_key.setCheckable(True)
        self.shift_key.setToolTip('Majuscule (verrouillée pour la touche suivante)')
        self.shift_key.toggled.connect(self._shift_toggled)
        alpha.addWidget(self.shift_key, bottom, 0, 1, 4)
        space = Key('', 'alpha')
        space.setToolTip('Espace')
        space.clicked.connect(lambda: self._send_typed(b' '))
        alpha.addWidget(space, bottom, 4, 1, 12)
        arrows = [('←', b'\x1b[D'), ('↑', b'\x1b[A'), ('↓', b'\x1b[B'), ('→', b'\x1b[C')]
        self.arrow_keys = {}
        for i, (label, seq) in enumerate(arrows):
            key = Key(label, 'alpha')
            key.clicked.connect(lambda _=False, s=seq: self._send_typed(s))
            alpha.addWidget(key, bottom, 16 + i * 2, 1, 2)
            self.arrow_keys[seq] = key
        kb.addLayout(alpha, 3)

        fpad = QGridLayout()
        fpad.setHorizontalSpacing(6)
        fpad.setVerticalSpacing(5)
        self.function_buttons = {}
        power = Key('Connexion / Fin', 'power')
        power.setToolTip('Connexion / Fin (F9)\nMaj + Connexion/Fin : envoie la touche au service sans raccrocher')
        power.clicked.connect(lambda: self.press_function('Connexion/Fin', from_click=True))
        fpad.addWidget(power, 0, 0, 1, 2)
        self.function_buttons['Connexion/Fin'] = power
        for r, pair in enumerate(FUNCTION_LAYOUT, start=1):
            for c, name in enumerate(pair):
                key = Key(name, 'function')
                shortcut = ' · '.join(s for s in FUNCTION_SHORTCUTS[name] if s)
                key.setToolTip(f'{name} ({shortcut})')
                key.clicked.connect(lambda _=False, n=name: self.press_function(n, from_click=True))
                fpad.addWidget(key, r, c)
                self.function_buttons[name] = key
        kb.addLayout(fpad, 1)
        outer.addWidget(self.keyboard, 0)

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
        m.addAction(self.act_kb)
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
        self.settings.setValue('color', color)

    def _set_scanlines(self, enabled):
        self.screen.set_scanlines(enabled)
        self.settings.setValue('scanlines', enabled)

    def _set_keyboard_visible(self, visible):
        self.keyboard.setVisible(visible)
        self.settings.setValue('keyboard', visible)
        QTimer.singleShot(0, self._update_frames)

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _update_frames(self):
        self.body.panel_top = self.keyboard.geometry().top() if self.keyboard.isVisible() else None
        self.body.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, self._update_frames)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._update_frames)

    def _default_size(self, keyboard):
        avail = QApplication.primaryScreen().availableGeometry()
        height = min(avail.height() - 60, 900 if keyboard else 700)
        chrome = 290 if keyboard else 110     # menus, bandeau, clavier, barre d'état
        width = int(max(760 if keyboard else 520, (height - chrome) * 4 / 3 + 70))
        self.resize(min(width, avail.width() - 40), height)

    def _update_status(self):
        texts = {
            'offline': 'Hors ligne — appuyez sur Connexion/Fin (F9)',
            'connecting': 'Appel du service…',
            'online': 'En ligne',
        }
        self.status_state.setText(texts[self.state])
        self.status_server.setText(self.server)
        self.status_echo.setText('Écho local' if self.terminal.local_echo else '')
        self.led.set_state(self.state == 'online', self.state == 'connecting')
        self.led_text.setText({'offline': 'HORS LIGNE', 'connecting': 'APPEL…',
                               'online': 'EN LIGNE'}[self.state])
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
        return QSize(860, 960)
