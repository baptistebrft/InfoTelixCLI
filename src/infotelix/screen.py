"""Rendu de la mémoire d'écran dans un widget Qt.

Le terminal est d'abord dessiné en 320 x 250 points (40 x 25 cellules de
8 x 10), puis agrandi d'un facteur entier sans lissage et enfin ajusté à la
surface disponible au format 4:3 du tube.
"""
import math

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

from .font import BLANK, CELL_H, CELL_W, glyph
from .skin import FACE, bevel
from .videotex import COLS, DELIM, MOSAIC, PALETTE_COLOR, PALETTE_GRAY, ROWS, mosaic_bits

BASE_W, BASE_H = COLS * CELL_W, ROWS * CELL_H


def _mosaic_bitmap(code, separated):
    """Bitmap 8 x 10 d'un caractère semi-graphique."""
    bits = mosaic_bits(code)
    rows = [0] * CELL_H
    bands = ((0, 3), (3, 7), (7, 10))
    for band, (y0, y1) in enumerate(bands):
        left = bits & (1 << (band * 2))
        right = bits & (1 << (band * 2 + 1))
        for y in range(y0, y1):
            if separated and y == y1 - 1:
                continue
            v = 0
            if left:
                v |= 0b11100000 if separated else 0b11110000
            if right:
                v |= 0b00001110 if separated else 0b00001111
            rows[y] = v
    return tuple(rows)


def _scale(bitmap, w, h, px, py):
    """Partie (px, py) d'un glyphe agrandi w x h."""
    if w == 1 and h == 1:
        return bitmap
    out = []
    for r in range(CELL_H):
        src = bitmap[(py * CELL_H + r) // h]
        v = 0
        for c in range(CELL_W):
            sc = (px * CELL_W + c) // w
            if src & (0x80 >> sc):
                v |= 0x80 >> c
        out.append(v)
    return tuple(out)


class ScreenRenderer:
    """Transforme un Terminal en QImage 320 x 250 avec cache de glyphes."""

    def __init__(self):
        self.color = True
        self._cache = {}
        self.image = QImage(BASE_W, BASE_H, QImage.Format_RGB32)
        self.image.fill(0)

    def set_color(self, color):
        self.color = color
        self._cache.clear()

    def palette(self):
        return PALETTE_COLOR if self.color else PALETTE_GRAY

    def _tile(self, bitmap, front, back):
        key = (bitmap, front, back)
        img = self._cache.get(key)
        if img is None:
            pal = self.palette()
            fg = QColor(*pal[front]).rgb()
            bg = QColor(*pal[back]).rgb()
            img = QImage(CELL_W, CELL_H, QImage.Format_RGB32)
            for y, row in enumerate(bitmap):
                for x in range(CELL_W):
                    img.setPixel(x, y, fg if row & (0x80 >> x) else bg)
            if len(self._cache) > 6000:
                self._cache.clear()
            self._cache[key] = img
        return img

    def cell_bitmap(self, term, cell, underline):
        if cell.kind == MOSAIC:
            if cell.drcs:
                return term.drcs_glyphs['G1'].get(cell.code, BLANK)
            return _mosaic_bitmap(cell.code, cell.separated)
        if cell.drcs:
            bm = term.drcs_glyphs['G0'].get(cell.code, BLANK)
        else:
            bm = glyph(cell.char)
        if underline:
            bm = bm[:-1] + (0xFF,)
        return _scale(bm, cell.w, cell.h, cell.px, cell.py)

    def render(self, term, blink_on, connected, cursor_on=None):
        """blink_on : phase éteinte du clignotement ; cursor_on : curseur affiché."""
        if cursor_on is None:
            cursor_on = blink_on
        p = QPainter(self.image)
        for row in range(ROWS):
            y = row * CELL_H
            for col, (cell, front, back, masked, underline) in enumerate(term.row_view(row)):
                x = col * CELL_W
                hidden = masked
                if not hidden and cell.kind != DELIM and cell.blink:
                    hidden = blink_on == (cell.kind == MOSAIC or not cell.invert)
                if hidden:
                    bm = BLANK
                else:
                    bm = self.cell_bitmap(term, cell, underline and cell.kind != MOSAIC)
                p.drawImage(x, y, self._tile(bm, front, back))
        # Indicateur de connexion de la ligne de service (F ou C inversé).
        status = self._tile(glyph('C' if connected else 'F'), 0, 7)
        p.drawImage((COLS - 2) * CELL_W, 0, status)
        # Curseur : pavé clignotant aux couleurs inversées.
        if term.cursor_visible and cursor_on and 0 <= term.y < ROWS and 0 <= term.x < COLS:
            p.setCompositionMode(QPainter.RasterOp_SourceXorDestination)
            p.fillRect(term.x * CELL_W, term.y * CELL_H, CELL_W, CELL_H, QColor(255, 255, 255))
        p.end()
        return self.image


class ScreenWidget(QWidget):
    """Tube cathodique : affiche le terminal au format 4:3."""

    clicked = Signal()
    functionClicked = Signal(str)

    def __init__(self, terminal, parent=None):
        super().__init__(parent)
        self.terminal = terminal
        self.renderer = ScreenRenderer()
        self.connected = False
        self.scanlines = True
        self._blink_on = False
        self._frame = None
        self.setFocusPolicy(Qt.NoFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(360, 270)
        self.setMouseTracking(True)
        self._spots = None          # touches nommées sur la page (calcul paresseux)
        self._hover = None

        self._refresh = QTimer(self)
        self._refresh.setSingleShot(True)
        self._refresh.timeout.connect(self._redraw)
        self._blink = QTimer(self)
        self._blink.timeout.connect(self._toggle_blink)
        self._blink.start(500)
        self._redraw()

    # API -----------------------------------------------------------------
    def schedule(self):
        """Demande un réaffichage (regroupé à ~60 images/s)."""
        if not self._refresh.isActive():
            self._refresh.start(16)

    def set_color(self, color):
        self.renderer.set_color(color)
        self._redraw()

    def set_connected(self, connected):
        self.connected = connected
        self._redraw()

    def set_scanlines(self, enabled):
        self.scanlines = enabled
        self._frame = None
        self.update()

    def snapshot(self, scale=3):
        img = self.renderer.render(self.terminal, False, self.connected, cursor_on=True).copy()
        self._redraw()
        return img.scaled(BASE_W * scale, int(BASE_H * scale * 1.04),
                          Qt.IgnoreAspectRatio, Qt.FastTransformation)

    # Interne ---------------------------------------------------------------
    def _toggle_blink(self):
        self._blink_on = not self._blink_on
        if self.terminal.cursor_visible or self.terminal.has_blink():
            self._redraw()

    def _redraw(self):
        if self.terminal.dirty:
            self._spots = None
            self._hover = None
        self.renderer.render(self.terminal, self._blink_on, self.connected)
        self.terminal.dirty = False
        self._frame = None
        self.update()

    def _geometry(self):
        """Rectangles du cadre (creux), du tube noir et de l'image (4:3)."""
        r = QRectF(self.rect())
        avail = r.adjusted(2, 2, -2, -2)
        tw = min(avail.width(), avail.height() * 4 / 3)
        th = tw * 3 / 4
        tube = QRectF(round(avail.center().x() - tw / 2), round(avail.center().y() - th / 2),
                      round(tw), round(th))
        frame = tube.adjusted(-2, -2, 2, 2)
        margin = max(6.0, tw * 0.025)
        image = tube.adjusted(margin, margin * 0.8, -margin, -margin * 0.8)
        return frame, tube, image, 2

    def tube_rect(self):
        return self._geometry()[0]

    def _scaled_frame(self, height_px):
        """Agrandissement entier sans lissage, au moins aussi grand que la cible."""
        k = max(1, math.ceil(height_px / BASE_H))
        if self._frame is None or self._frame.height() != BASE_H * k:
            frame = self.renderer.image.scaled(BASE_W * k, BASE_H * k,
                                               Qt.IgnoreAspectRatio, Qt.FastTransformation)
            if self.scanlines and k >= 3:
                sp = QPainter(frame)
                shade = QColor(0, 0, 0, 52)
                for y in range(k - 1, BASE_H * k, k):
                    sp.fillRect(0, y, BASE_W * k, 1, shade)
                sp.end()
            self._frame = frame
        return self._frame

    def paintEvent(self, event):
        frame, tube, image, _ = self._geometry()
        p = QPainter(self)
        p.fillRect(self.rect(), FACE)
        bevel(p, frame.toRect(), raised=False)
        p.fillRect(tube, QColor(4, 5, 4))
        dpr = self.devicePixelRatioF()
        scaled = self._scaled_frame(image.height() * dpr)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(image, scaled)
        # Léger assombrissement des bords, comme le verre bombé d'un tube.
        vignette = QRadialGradient(tube.center(), tube.width() * 0.78)
        vignette.setColorAt(0.7, QColor(0, 0, 0, 0))
        vignette.setColorAt(1.0, QColor(0, 0, 0, 90))
        p.fillRect(tube, vignette)
        if self._hover:
            # Touche survolée : couleurs inversées et cadre pointillé.
            box = self._spot_rect(self._hover, image).adjusted(-3, -2, 2, 1)
            p.setCompositionMode(QPainter.CompositionMode_Difference)
            p.fillRect(box, QColor(255, 255, 255))
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.setPen(QPen(QColor('#ffd800'), 1, Qt.DotLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(box.adjusted(-2, -2, 1, 1))
        p.end()

    def resizeEvent(self, event):
        self._frame = None
        super().resizeEvent(event)

    # Touches de fonction cliquables dans la page ------------------------------
    def _spot_rect(self, spot, image):
        row, c0, c1, _ = spot
        cw, ch = image.width() / COLS, image.height() / ROWS
        return QRectF(image.left() + c0 * cw, image.top() + row * ch,
                      (c1 - c0 + 1) * cw, ch).toRect()

    def spot_at(self, pos):
        image = self._geometry()[2]
        if not image.contains(pos):
            return None
        col = int((pos.x() - image.left()) * COLS / image.width())
        row = int((pos.y() - image.top()) * ROWS / image.height())
        if self._spots is None:
            self._spots = self.terminal.function_spots()
        for spot in self._spots:
            if spot[0] == row and spot[1] <= col <= spot[2]:
                return spot
        return None

    def mouseMoveEvent(self, event):
        spot = self.spot_at(event.position())
        if spot != self._hover:
            self._hover = spot
            self.setCursor(Qt.PointingHandCursor if spot else Qt.ArrowCursor)
            self.setToolTip(f'Touche {spot[3]}' if spot else '')
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self._hover:
            self._hover = None
            self.unsetCursor()
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        self.clicked.emit()
        if event.button() == Qt.LeftButton:
            spot = self.spot_at(event.position())
            if spot:
                self.functionClicked.emit(spot[3])
        super().mousePressEvent(event)
