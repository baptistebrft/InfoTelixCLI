"""Habillage « Bureau 98 » : panneaux, touches et afficheurs dessinés au pixel.

Tout est peint à la main avec QPainter (pas de feuille de style) pour obtenir
les biseaux d'un vrai logiciel de 1998 : deux lignes de lumière en haut à
gauche, deux lignes d'ombre en bas à droite, aucun dégradé, aucun arrondi
inutile.
"""
from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QWidget

FACE = QColor('#c0c0c0')
LIGHT = QColor('#dfdfdf')
WHITE = QColor('#ffffff')
SHADOW = QColor('#808080')
DARK = QColor('#000000')
TEXT = QColor('#000000')
GREY_TEXT = QColor('#505050')
NAVY = QColor('#000080')
RED = QColor('#a00000')
ENVOI = QColor('#2f9a3f')
LCD_BG = QColor('#061408')
LCD_ON = QColor('#3cff6a')
LCD_OFF = QColor('#0f2e15')


def ui_font(size=8, bold=False, italic=False):
    """Police d'interface nette (sans lissage), comme les écrans de l'époque."""
    f = QFont()
    f.setPointSizeF(size)
    f.setBold(bold)
    f.setItalic(italic)
    f.setStyleStrategy(QFont.NoAntialias)
    f.setHintingPreference(QFont.PreferFullHinting)
    return f


def _shades(face):
    if face == FACE:
        return WHITE, LIGHT, SHADOW, DARK
    return face.lighter(150), face.lighter(118), face.darker(150), face.darker(320)


def bevel(p, r, raised=True, face=FACE, fill=True):
    """Biseau Windows 98 sur deux pixels autour de r (QRect)."""
    hi, lo_hi, sh, dk = _shades(face)
    if fill:
        p.fillRect(r, face)
    x1, y1, x2, y2 = r.left(), r.top(), r.right(), r.bottom()
    outer_tl, outer_br, inner_tl, inner_br = (hi, dk, lo_hi, sh) if raised else (sh, hi, dk, lo_hi)
    p.setPen(outer_tl)
    p.drawLine(x1, y1, x2 - 1, y1)
    p.drawLine(x1, y1, x1, y2 - 1)
    p.setPen(outer_br)
    p.drawLine(x1, y2, x2, y2)
    p.drawLine(x2, y1, x2, y2)
    p.setPen(inner_tl)
    p.drawLine(x1 + 1, y1 + 1, x2 - 2, y1 + 1)
    p.drawLine(x1 + 1, y1 + 1, x1 + 1, y2 - 2)
    p.setPen(inner_br)
    p.drawLine(x1 + 1, y2 - 1, x2 - 1, y2 - 1)
    p.drawLine(x2 - 1, y1 + 1, x2 - 1, y2 - 1)


def frame(p, r, raised=True):
    """Cadre de fenêtre Windows 98 : gris clair et noir dehors, blanc et gris dedans."""
    p.fillRect(r, FACE)
    x1, y1, x2, y2 = r.left(), r.top(), r.right(), r.bottom()
    o_tl, o_br, i_tl, i_br = (LIGHT, DARK, WHITE, SHADOW) if raised else (SHADOW, WHITE, DARK, LIGHT)
    for (tl, br), d in (((o_tl, o_br), 0), ((i_tl, i_br), 1)):
        p.setPen(tl)
        p.drawLine(x1 + d, y1 + d, x2 - d - 1, y1 + d)
        p.drawLine(x1 + d, y1 + d, x1 + d, y2 - d - 1)
        p.setPen(br)
        p.drawLine(x1 + d, y2 - d, x2 - d, y2 - d)
        p.drawLine(x2 - d, y1 + d, x2 - d, y2 - d)


def thin(p, r, raised=True):
    """Biseau d'un pixel (panneaux de barre d'état, plaques)."""
    tl, br = (WHITE, SHADOW) if raised else (SHADOW, WHITE)
    p.setPen(tl)
    p.drawLine(r.left(), r.top(), r.right() - 1, r.top())
    p.drawLine(r.left(), r.top(), r.left(), r.bottom() - 1)
    p.setPen(br)
    p.drawLine(r.left(), r.bottom(), r.right(), r.bottom())
    p.drawLine(r.right(), r.top(), r.right(), r.bottom())


def etched(p, r):
    """Rainure gravée (contour des cadres de groupe)."""
    p.setPen(SHADOW)
    p.drawRect(r.adjusted(0, 0, -1, -1))
    p.setPen(WHITE)
    p.drawRect(r.adjusted(1, 1, 0, 0))


class Panel(QWidget):
    """Panneau en relief (raised), en creux (sunken) ou gravé (etched)."""

    def __init__(self, kind='raised', parent=None):
        super().__init__(parent)
        self.kind = kind

    def paintEvent(self, event):
        p = QPainter(self)
        r = self.rect()
        p.fillRect(r, FACE)
        if self.kind == 'raised':
            frame(p, r, True)
        elif self.kind == 'sunken':
            bevel(p, r, False)
        elif self.kind == 'etched':
            etched(p, r)
        p.end()


class Wallpaper:
    """Fond d'écran flouté, mis à l'échelle pour couvrir la fenêtre."""

    def __init__(self):
        self.source = None
        self._cache = None

    def load(self, path, blur=False):
        from PySide6.QtGui import QImage
        img = QImage(path) if path else QImage()
        if img.isNull():
            self.source = None
        else:
            self.source = soften(img) if blur else img
        self._cache = None
        return self.source is not None

    def paint(self, p, rect):
        if self.source is None:
            p.fillRect(rect, QColor('#008080'))     # bleu canard du bureau d'époque
            return
        size = rect.size()
        if self._cache is None or self._cache.size() != size:
            img = self.source.scaled(size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            x = (img.width() - size.width()) // 2
            y = (img.height() - size.height()) // 2
            self._cache = img.copy(x, y, size.width(), size.height())
        p.drawImage(rect.topLeft(), self._cache)


def soften(img, factor=48):
    """Floute une image (photo personnelle choisie comme fond)."""
    w, h = img.width(), img.height()
    small = img.scaled(max(8, w // factor), max(8, h // factor),
                       Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    while small.width() * 2 < w:
        small = small.scaled(small.width() * 2, small.height() * 2,
                             Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return small.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


class Key(QAbstractButton):
    """Touche cliquable au style Windows 98.

    kind : 'fn' (touche de fonction), 'envoi', 'power' (Cx/Fin), 'alpha'.
    """

    def __init__(self, label, kind='fn', caption='', parent=None):
        super().__init__(parent)
        self.setText(label)
        self.kind = kind
        self.caption = caption
        self._down_flash = False
        self.setFocusPolicy(Qt.NoFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(26 if kind != 'power' else 56)
        self.setMinimumWidth(24)
        self._release = QTimer(self)
        self._release.setSingleShot(True)
        self._release.timeout.connect(self._unflash)

    def flash(self):
        """Montre la touche enfoncée quand on l'actionne au clavier PC."""
        self._down_flash = True
        self.update()
        self._release.start(140)

    def _unflash(self):
        self._down_flash = False
        self.update()

    def sizeHint(self):
        fm = QFontMetrics(ui_font(8, True))
        w = fm.horizontalAdvance(self.text()) + 16
        if self.caption:
            w += QFontMetrics(ui_font(7)).horizontalAdvance(self.caption) + 8
        return QSize(max(w, 28), self.height())

    def minimumSizeHint(self):
        return QSize(24, self.height())

    def paintEvent(self, event):
        p = QPainter(self)
        r = self.rect()
        down = self.isDown() or self.isChecked() or self._down_flash
        face = ENVOI if self.kind == 'envoi' else FACE
        if down:
            # Touche enfoncée : cadre noir puis creux, comme un bouton par défaut pressé.
            p.fillRect(r, face)
            p.setPen(DARK)
            p.drawRect(r.adjusted(0, 0, -1, -1))
            p.setPen(face.darker(150))
            p.drawRect(r.adjusted(1, 1, -2, -2))
        else:
            bevel(p, r, True, face)
        off = 1 if down else 0
        inner = r.adjusted(4 + off, 2 + off, -4 + off, -2 + off)

        color = WHITE if self.kind == 'envoi' else TEXT
        if self.kind == 'power':
            # Symbole marche/arrêt, puis libellé et raccourci.
            p.setRenderHint(QPainter.Antialiasing, True)
            c = QPointF(inner.center().x() + 0.5, inner.top() + 10)
            p.setPen(QPen(RED, 2, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(c.x() - 6, c.y() - 6, 12, 12), 120 * 16, 300 * 16)
            p.drawLine(QPointF(c.x(), c.y() - 8), QPointF(c.x(), c.y() - 1))
            p.setRenderHint(QPainter.Antialiasing, False)
            p.setFont(ui_font(9, True))
            p.setPen(RED)
            p.drawText(inner.adjusted(0, 20, 0, -12), Qt.AlignCenter, self.text())
            p.setFont(ui_font(7))
            p.setPen(GREY_TEXT)
            p.drawText(inner.adjusted(0, 36, 0, 0), Qt.AlignCenter, self.caption)
        elif self.caption:
            p.setFont(ui_font(7))
            p.setPen(QColor('#d8f5dc') if self.kind == 'envoi' else GREY_TEXT)
            p.drawText(inner, Qt.AlignRight | Qt.AlignVCenter, self.caption)
            p.setFont(ui_font(8, True))
            p.setPen(color)
            cw = QFontMetrics(ui_font(7)).horizontalAdvance(self.caption) + 6
            p.drawText(inner.adjusted(0, 0, -cw, 0), Qt.AlignLeft | Qt.AlignVCenter, self.text())
        else:
            p.setFont(ui_font(8, True))
            p.setPen(color)
            p.drawText(inner, Qt.AlignCenter, self.text())
        p.end()


class ServiceButton(QAbstractButton):
    """Bouton du panneau latéral : libellé à initiale rouge au-dessus d'une barre."""

    def __init__(self, label, caption='', parent=None):
        super().__init__(parent)
        self.setText(label)
        self.caption = caption
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedHeight(36)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, event):
        p = QPainter(self)
        r = self.rect()
        p.fillRect(r, FACE)
        text = self.text()
        bold = ui_font(8, True)
        fm = QFontMetrics(bold)
        p.setFont(bold)
        x = 2
        base = fm.ascent() + 1
        p.setPen(RED)
        p.drawText(x, base, text[:1])
        p.setPen(TEXT)
        p.drawText(x + fm.horizontalAdvance(text[:1]), base, text[1:])
        if self.caption:
            p.setFont(ui_font(7))
            p.setPen(GREY_TEXT)
            p.drawText(QRect(0, 0, r.width() - 2, fm.height() + 1),
                       Qt.AlignRight | Qt.AlignVCenter, self.caption)
        bar = QRect(0, fm.height() + 4, r.width(), r.height() - fm.height() - 4)
        if self.isDown() or self.isChecked():
            p.fillRect(bar, FACE)
            p.setPen(DARK)
            p.drawRect(bar.adjusted(0, 0, -1, -1))
            p.setPen(SHADOW)
            p.drawRect(bar.adjusted(1, 1, -2, -2))
        else:
            bevel(p, bar, True)
        p.end()


class Plaque(QWidget):
    """Plaque du nom de l'appareil : rainure gravée, creux, plaque vissée."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(56)

    def paintEvent(self, event):
        p = QPainter(self)
        r = self.rect()
        p.fillRect(r, FACE)
        etched(p, r)
        well = r.adjusted(4, 4, -4, -4)
        bevel(p, well, False)
        plate = well.adjusted(2, 2, -2, -2)
        p.fillRect(plate, QColor('#efeee6'))
        p.setPen(QColor('#b8b6aa'))
        p.drawRect(plate.adjusted(2, 2, -3, -3))
        # Deux vis aux extrémités.
        p.setRenderHint(QPainter.Antialiasing, True)
        for x in (plate.left() + 7, plate.right() - 6):
            c = QPointF(x, plate.center().y() + 0.5)
            p.setPen(QPen(SHADOW, 1))
            p.setBrush(LIGHT)
            p.drawEllipse(c, 3, 3)
            p.drawLine(QPointF(c.x() - 2, c.y() + 2), QPointF(c.x() + 2, c.y() - 2))
        p.setRenderHint(QPainter.Antialiasing, False)
        p.setFont(ui_font(11, True, True))
        p.setPen(NAVY)
        p.drawText(plate.adjusted(0, 3, 0, -15), Qt.AlignCenter, 'Info Télix')
        p.setFont(ui_font(7))
        p.setPen(GREY_TEXT)
        p.drawText(plate.adjusted(0, 22, 0, -3), Qt.AlignCenter, 'TERMINAL VIDÉOTEX')
        p.end()


# Segments d'un afficheur à 7 segments : a b c d e f g.
_DIGITS = {
    '0': 'abcdef', '1': 'bc', '2': 'abdeg', '3': 'abcdg', '4': 'bcfg',
    '5': 'acdfg', '6': 'acdefg', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg', '-': 'g',
}


def _segment_polys(x, y, w, h, t):
    """Polygones des sept segments d'un chiffre dans la boîte (x, y, w, h)."""
    m = h / 2
    hw = t / 2

    def hseg(yc):
        return QPolygonF([QPointF(x + hw, yc), QPointF(x + t, yc - hw), QPointF(x + w - t, yc - hw),
                          QPointF(x + w - hw, yc), QPointF(x + w - t, yc + hw), QPointF(x + t, yc + hw)])

    def vseg(xc, y0, y1):
        return QPolygonF([QPointF(xc, y0 + hw), QPointF(xc + hw, y0 + t), QPointF(xc + hw, y1 - t),
                          QPointF(xc, y1 - hw), QPointF(xc - hw, y1 - t), QPointF(xc - hw, y0 + t)])

    return {
        'a': hseg(y + hw), 'g': hseg(y + m), 'd': hseg(y + h - hw),
        'f': vseg(x + hw, y, y + m), 'b': vseg(x + w - hw, y, y + m),
        'e': vseg(x + hw, y + m, y + h), 'c': vseg(x + w - hw, y + m, y + h),
    }


class SegmentDisplay(QWidget):
    """Compteur de durée à afficheur vert, en creux, sous son libellé rouge."""

    def __init__(self, label='Durée', parent=None):
        super().__init__(parent)
        self.label = label
        self.value = '--:--:--'
        self.sub = ''
        self.setFixedHeight(62)

    def set_value(self, value, sub=None):
        self.value = value
        if sub is not None:
            self.sub = sub
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        r = self.rect()
        p.fillRect(r, FACE)
        p.setFont(ui_font(8, True))
        fm = QFontMetrics(p.font())
        p.setPen(RED)
        p.drawText(QRect(0, 0, r.width(), fm.height()), Qt.AlignCenter, self.label)
        box = QRect(0, fm.height() + 2, r.width(), r.height() - fm.height() - 2)
        bevel(p, box, False)
        inner = box.adjusted(2, 2, -2, -2)
        p.fillRect(inner, LCD_BG)

        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(Qt.NoPen)
        chars = self.value
        dw, dh, t, gap, colon = 11.0, 20.0, 2.6, 3.0, 6.0
        total = sum(colon if c == ':' else dw + gap for c in chars) - gap
        x = inner.center().x() - total / 2 + 1
        y = inner.top() + 5
        for c in chars:
            if c == ':':
                for cy in (y + dh * 0.3, y + dh * 0.72):
                    p.setBrush(LCD_ON)
                    p.drawRect(QRectF(x + 1.5, cy - 1.3, 2.6, 2.6))
                x += colon
                continue
            lit = _DIGITS.get(c, '')
            for name, poly in _segment_polys(x, y, dw, dh, t).items():
                p.setBrush(LCD_ON if name in lit else LCD_OFF)
                p.drawPolygon(poly)
            x += dw + gap
        p.setRenderHint(QPainter.Antialiasing, False)
        if self.sub:
            p.setFont(ui_font(7, True))
            p.setPen(QColor('#2fc456'))
            p.drawText(inner.adjusted(0, 0, 0, -2), Qt.AlignHCenter | Qt.AlignBottom, self.sub)
        p.end()


class Indicator(QWidget):
    """Voyant rond et son libellé (En ligne / Appel… / Hors ligne)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.state = 'offline'
        self.setFixedHeight(18)

    def set_state(self, state):
        self.state = state
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), FACE)
        color = {'online': QColor('#19d040'), 'connecting': QColor('#f0c000')}.get(
            self.state, QColor('#3c4a3c'))
        text = {'online': 'En ligne', 'connecting': 'Appel…'}.get(self.state, 'Hors ligne')
        p.setFont(ui_font(8, True))
        fm = QFontMetrics(p.font())
        w = 12 + 5 + fm.horizontalAdvance(text)
        x = (self.width() - w) // 2
        y = (self.height() - 10) // 2
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(QPen(SHADOW, 1))
        p.setBrush(color)
        p.drawEllipse(QRectF(x + 0.5, y + 0.5, 10, 10))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 140))
        p.drawEllipse(QRectF(x + 3, y + 2.5, 3.5, 3))
        p.setRenderHint(QPainter.Antialiasing, False)
        p.setPen(TEXT)
        p.drawText(x + 17, (self.height() + fm.ascent() - fm.descent()) // 2, text)
        p.end()


class Separator(QWidget):
    """Rainure horizontale (ligne gravée)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(2)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setPen(SHADOW)
        p.drawLine(0, 0, self.width(), 0)
        p.setPen(WHITE)
        p.drawLine(0, 1, self.width(), 1)
        p.end()



def apply_palette(app):
    """Palette grise « Bureau 98 » pour les menus et boîtes de dialogue Qt."""
    from PySide6.QtGui import QPalette
    pal = QPalette()
    for role, color in (
            (QPalette.Window, FACE), (QPalette.Button, FACE), (QPalette.Base, WHITE),
            (QPalette.AlternateBase, QColor('#e8e8e8')), (QPalette.WindowText, TEXT),
            (QPalette.ButtonText, TEXT), (QPalette.Text, TEXT), (QPalette.Light, WHITE),
            (QPalette.Midlight, LIGHT), (QPalette.Mid, SHADOW), (QPalette.Dark, SHADOW),
            (QPalette.Shadow, DARK), (QPalette.Highlight, NAVY),
            (QPalette.HighlightedText, WHITE), (QPalette.ToolTipBase, QColor('#ffffe1')),
            (QPalette.ToolTipText, TEXT)):
        pal.setColor(role, color)
    pal.setColor(QPalette.Disabled, QPalette.WindowText, SHADOW)
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, SHADOW)
    pal.setColor(QPalette.Disabled, QPalette.Text, SHADOW)
    app.setPalette(pal)
