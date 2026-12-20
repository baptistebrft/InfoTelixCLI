"""Assistant d'installation d'Info Télix (Qt), animé.

Cinq étapes : Bienvenue, Licence, Options, Installation, Terminé. Les couleurs
reprennent celles du site (fond noir bleuté, accent bleu). L'installation
réelle est faite dans un fil séparé par ``installer.Installation``.
"""

import math
import random
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import (QEasingCurve, QElapsedTimer, QPointF, QPropertyAnimation,
                            QRectF, QSize, Qt, QThread, QTimer, QVariantAnimation, Signal)
from PySide6.QtGui import (QBrush, QColor, QFont, QIcon, QImage, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap, QRadialGradient)
from PySide6.QtWidgets import (QApplication, QCheckBox, QFileDialog, QFrame, QGraphicsOpacityEffect,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from . import installer as inst

# Palette du site.
BG = QColor('#101216')
SURFACE = QColor('#171a20')
SURFACE2 = QColor('#1e222a')
BORDER = QColor('#2a2e36')
BORDER_FORT = QColor('#3b414b')
TEXTE = QColor('#e6e8ec')
MUTED = QColor('#98a0ab')
SOFT = QColor('#6f7782')
ACCENT = QColor('#2f5fb3')
ACCENT_CLAIR = QColor('#3a6dc7')
BLEU = QColor('#9db6d6')
VERT = QColor('#6fbf8c')
VERT_FOND = QColor('#17231c')
ROUGE = QColor('#e07a7a')

ETAPES = ['Bienvenue', 'Licence', 'Options', 'Installation', 'Terminé']


def coche_png():
    """Petite coche blanche pour les cases à cocher (feuille de style)."""
    path = Path(tempfile.gettempdir()) / 'infotelix-setup-coche.png'
    img = QImage(36, 36, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor('#f1f5fa'), 4.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPolyline([QPointF(9, 18.5), QPointF(15.5, 25), QPointF(27, 11)])
    p.end()
    img.save(str(path))
    return path.as_posix()


def feuille_de_style():
    return f"""
    QWidget {{ color: {TEXTE.name()}; font-size: 13px; }}
    #racine, #pile {{ background: {BG.name()}; }}
    #barreBas {{ background: {BG.name()}; border-top: 1px solid {BORDER.name()}; }}
    QLabel#titre {{ font-size: 22px; font-weight: 650; }}
    QLabel#sous {{ color: {MUTED.name()}; font-size: 13px; }}
    QLabel#petit {{ color: {SOFT.name()}; font-size: 12px; }}
    QLabel#mono {{ color: {MUTED.name()}; font-family: monospace; font-size: 12px; }}
    QLabel#info {{ background: {SURFACE.name()}; border: 1px solid {BORDER.name()}; border-radius: 6px;
                  padding: 9px 12px; color: {MUTED.name()}; }}
    QLabel#alerte {{ background: #251f15; border: 1px solid #51432b; border-radius: 6px;
                    padding: 9px 12px; color: #d9a95a; }}
    QPushButton {{ background: transparent; color: {MUTED.name()}; border: 1px solid {BORDER.name()};
                  border-radius: 6px; padding: 8px 18px; font-weight: 600; }}
    QPushButton:hover {{ background: {SURFACE2.name()}; color: {TEXTE.name()}; border-color: {BORDER_FORT.name()}; }}
    QPushButton:disabled {{ color: #4a515c; border-color: #23272e; }}
    QPushButton#primaire {{ background: {ACCENT.name()}; color: #f1f5fa; border-color: {ACCENT.name()}; }}
    QPushButton#primaire:hover {{ background: {ACCENT_CLAIR.name()}; border-color: {ACCENT_CLAIR.name()}; }}
    QPushButton#primaire:disabled {{ background: #1f2c42; color: #74839a; border-color: #1f2c42; }}
    QCheckBox {{ spacing: 10px; }}
    QCheckBox::indicator {{ width: 18px; height: 18px; border: 1px solid {BORDER_FORT.name()};
                           border-radius: 5px; background: #0d0f12; }}
    QCheckBox::indicator:hover {{ border-color: #71839b; }}
    QCheckBox::indicator:checked {{ background: {ACCENT.name()}; border-color: {ACCENT.name()};
                                   image: url({coche_png()}); }}
    QLineEdit {{ background: #0d0f12; border: 1px solid {BORDER_FORT.name()}; border-radius: 6px;
                padding: 7px 10px; selection-background-color: #39485d; }}
    QLineEdit:focus {{ border-color: #71839b; }}
    QPlainTextEdit {{ background: #0d0f12; border: 1px solid {BORDER.name()}; border-radius: 6px;
                     padding: 10px; color: {MUTED.name()}; font-family: monospace; font-size: 12px; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px 2px; }}
    QScrollBar::handle:vertical {{ background: {BORDER_FORT.name()}; border-radius: 3px; min-height: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    QMessageBox {{ background: {SURFACE.name()}; }}
    """


def apparition(widgets, delai=0, pas=80, duree=480):
    """Fait apparaître des widgets l'un après l'autre (fondu)."""
    for n, w in enumerate(widgets):
        effet = QGraphicsOpacityEffect(w)
        effet.setOpacity(0.0)
        w.setGraphicsEffect(effet)
        anim = QPropertyAnimation(effet, b'opacity', w)
        anim.setDuration(duree)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.finished.connect(lambda w=w: w.setGraphicsEffect(None))
        QTimer.singleShot(delai + n * pas, anim.start)


class Anime(QWidget):
    """Widget repeint en continu tant qu'il est visible."""

    def __init__(self, parent=None, fps=60):
        super().__init__(parent)
        self.horloge = QElapsedTimer()
        self.horloge.start()
        self._timer = QTimer(self)
        self._timer.setInterval(int(1000 / fps))
        self._timer.timeout.connect(self.update)

    def t(self):
        return self.horloge.elapsed() / 1000.0

    def showEvent(self, e):
        self._timer.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self._timer.stop()
        super().hideEvent(e)


def lisse(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


# ----------------------------------------------------------- barre latérale

class BarreLaterale(Anime):
    def __init__(self, icone, version):
        super().__init__()
        self.setFixedWidth(236)
        self.icone = icone
        self.version = version
        self.pos = 0.0
        self.erreur = False
        self.occupe = False
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(520)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._bouge)

    def _bouge(self, v):
        self.pos = float(v)
        self.update()

    def aller(self, i):
        self._anim.stop()
        self._anim.setStartValue(self.pos)
        self._anim.setEndValue(float(i))
        self._anim.start()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), SURFACE)
        p.fillRect(QRectF(w - 1, 0, 1, h), BORDER)

        # En-tête : icône, nom, version.
        p.drawPixmap(QRectF(24, 26, 40, 40).toRect(), self.icone)
        f = QFont(self.font())
        f.setPixelSize(16)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(TEXTE)
        p.drawText(QRectF(76, 26, w - 80, 22), Qt.AlignLeft | Qt.AlignVCenter, 'Info Télix')
        f.setPixelSize(12)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(SOFT)
        p.drawText(QRectF(76, 47, w - 80, 18), Qt.AlignLeft | Qt.AlignVCenter, f'Installation · {self.version}')

        y0, pas, cx = 124, 50, 40
        # Rail vertical, rempli jusqu'à l'étape courante.
        p.setPen(Qt.NoPen)
        p.setBrush(BORDER)
        p.drawRoundedRect(QRectF(cx - 1, y0, 2, pas * (len(ETAPES) - 1)), 1, 1)
        p.setBrush(VERT)
        p.drawRoundedRect(QRectF(cx - 1, y0, 2, pas * self.pos), 1, 1)

        # Surlignage qui glisse d'une étape à l'autre.
        yc = y0 + pas * self.pos
        p.setBrush(SURFACE2)
        p.setPen(QPen(BORDER, 1))
        p.drawRoundedRect(QRectF(16, yc - 19, w - 32, 38), 7, 7)

        f.setPixelSize(13)
        for i, nom in enumerate(ETAPES):
            y = y0 + pas * i
            fait = i < self.pos - 0.5 or (i == len(ETAPES) - 1 and self.pos > len(ETAPES) - 1.5 and not self.erreur)
            courant = abs(i - self.pos) < 0.5
            r = 11
            if fait:
                p.setPen(QPen(QColor('#304b3a'), 1))
                p.setBrush(VERT_FOND)
                p.drawEllipse(QPointF(cx, y), r, r)
                p.setPen(QPen(VERT, 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPolyline([QPointF(cx - 4.5, y + 0.5), QPointF(cx - 1.2, y + 3.8), QPointF(cx + 4.8, y - 3.2)])
            else:
                couleur = (ROUGE if self.erreur and i == len(ETAPES) - 1 else ACCENT) if courant else None
                p.setPen(QPen(couleur or BORDER_FORT, 1.4))
                p.setBrush(couleur or SURFACE)
                p.drawEllipse(QPointF(cx, y), r, r)
                f.setPixelSize(11)
                f.setWeight(QFont.DemiBold)
                p.setFont(f)
                p.setPen(QColor('#f1f5fa') if courant else SOFT)
                p.drawText(QRectF(cx - r, y - r, 2 * r, 2 * r), Qt.AlignCenter, str(i + 1))
                if courant and self.occupe:
                    a = (self.t() * 360 * 1.3) % 360
                    p.setPen(QPen(BLEU, 2, Qt.SolidLine, Qt.RoundCap))
                    p.setBrush(Qt.NoBrush)
                    p.drawArc(QRectF(cx - r - 4, y - r - 4, 2 * r + 8, 2 * r + 8), int(-a * 16), 90 * 16)
            f.setPixelSize(13)
            f.setWeight(QFont.DemiBold if courant else QFont.Normal)
            p.setFont(f)
            p.setPen(TEXTE if courant else MUTED if fait else SOFT)
            p.drawText(QRectF(cx + 24, y - 12, w - cx - 40, 24), Qt.AlignLeft | Qt.AlignVCenter, nom)

        f.setPixelSize(11)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(SOFT)
        p.drawText(QRectF(24, h - 44, w - 48, 30), Qt.AlignLeft | Qt.AlignVCenter,
                   '« Le Minitel n\u2019a pas dit\nson dernier mot. »')


# ----------------------------------------------------------- Minitel animé

class MinitelAnime(Anime):
    """Minitel stylisé qui s'allume comme un tube cathodique puis tape un texte."""

    # Texte affiché à l'écran : (texte, couleur, taille d'un point en pixels).
    LIGNES = [('INFO TÉLIX', QColor('#f0f0f0'), 2.0), ('', None, 0),
              ('Émulateur Minitel', QColor('#7fd6e8'), 1.15), ('Prêt à installer', QColor('#a8e6a1'), 1.15)]

    def __init__(self, version):
        super().__init__()
        self.setFixedSize(300, 250)
        self.LIGNES = list(self.LIGNES) + [(f'Version {version}', QColor('#f2d264'), 1.15)]
        try:
            from infotelix.font import glyph
            self.glyph = glyph
        except ImportError:
            self.glyph = None

    def recommencer(self):
        self.horloge.restart()

    def _texte(self, p, x, y, texte, couleur, px, n):
        """Dessine les n premiers caractères en police Minitel ; renvoie x final."""
        for ch in texte[:n]:
            if self.glyph:
                for r, bits in enumerate(self.glyph(ch)):
                    bits |= bits >> 1          # trait de 2 points, comme le Minitel
                    for c in range(8):
                        if bits & (0x80 >> c):
                            p.fillRect(QRectF(x + c * px, y + r * px, px + 0.3, px + 0.3), couleur)
            x += 8 * px
        return x

    def paintEvent(self, e):
        t = self.t()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W = self.width()

        # Ombre portée douce.
        g = QRadialGradient(QPointF(W / 2, 236), 140)
        g.setColorAt(0, QColor(0, 0, 0, 120))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.setBrush(g)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF(10, 220, W - 20, 30))

        # Clavier rabattu, en perspective légère.
        clavier = QPainterPath()
        clavier.moveTo(46, 196)
        clavier.lineTo(W - 46, 196)
        clavier.lineTo(W - 20, 236)
        clavier.lineTo(20, 236)
        clavier.closeSubpath()
        gk = QLinearGradient(0, 196, 0, 236)
        gk.setColorAt(0, QColor('#2a2f38'))
        gk.setColorAt(1, QColor('#20242b'))
        p.setBrush(gk)
        p.setPen(QPen(BORDER_FORT, 1))
        p.drawPath(clavier)
        p.setPen(Qt.NoPen)
        for rang in range(4):
            yy = 201 + rang * 8.5
            ecart = 46 - (yy - 196) * 0.65
            n = 12
            larg = (W - 2 * ecart - 16) / n
            for k in range(n):
                allume = (t > 1.2 and int(t * 9 + k * 3 + rang * 5) % 37 == 0)
                p.setBrush(QColor('#4a5260') if allume else QColor('#363c47'))
                p.drawRoundedRect(QRectF(ecart + 8 + k * larg + 1, yy, larg - 2.4, 5.6), 1.2, 1.2)

        # Boîtier.
        corps = QRectF(34, 8, W - 68, 186)
        gc = QLinearGradient(0, corps.top(), 0, corps.bottom())
        gc.setColorAt(0, QColor('#323843'))
        gc.setColorAt(1, QColor('#22262e'))
        p.setBrush(gc)
        p.setPen(QPen(QColor('#454c58'), 1.2))
        p.drawRoundedRect(corps, 16, 16)
        p.setPen(QPen(QColor(255, 255, 255, 18), 1))
        p.drawLine(QPointF(corps.left() + 16, corps.top() + 1.5), QPointF(corps.right() - 16, corps.top() + 1.5))

        # Écran.
        ecran = QRectF(52, 24, W - 104, 140)
        p.setPen(QPen(QColor('#14171c'), 3))
        p.setBrush(QColor('#07090c'))
        p.drawRoundedRect(ecran.adjusted(-5, -5, 5, 5), 12, 12)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(ecran, 9, 9)

        # Allumage : trait horizontal, puis ouverture verticale.
        allumage = lisse((t - 0.45) / 0.3)
        ouverture = lisse((t - 0.75) / 0.32)
        p.save()
        clip = QPainterPath()
        clip.addRoundedRect(ecran, 9, 9)
        p.setClipPath(clip)
        if allumage > 0:
            cx, cy = ecran.center().x(), ecran.center().y()
            hw = ecran.width() / 2 * allumage
            hh = max(1.2, ecran.height() / 2 * ouverture)
            lueur = QColor(150, 190, 255, int(90 * (1 - ouverture) + 22))
            gl = QRadialGradient(QPointF(cx, cy), max(hw, hh) * 1.2)
            gl.setColorAt(0, lueur)
            gl.setColorAt(1, QColor(20, 30, 45, int(40 * ouverture)))
            p.fillRect(QRectF(cx - hw, cy - hh, 2 * hw, 2 * hh), QColor('#0c1118'))
            p.fillRect(QRectF(cx - hw, cy - hh, 2 * hw, 2 * hh), QBrush(gl))
            if ouverture < 1:
                p.fillRect(QRectF(cx - hw, cy - 1, 2 * hw, 2), QColor(230, 240, 255, int(255 * (1 - ouverture))))

        # Texte tapé caractère par caractère.
        if ouverture >= 1:
            debut = t - 1.15
            x0, y = ecran.left() + 12, ecran.top() + 14
            restants = max(0, int(debut / 0.045))
            fin_x, fin_y, fin_px = x0, y, 1.15
            for texte, couleur, px in self.LIGNES:
                if not texte:
                    y += 6
                    continue
                n = min(len(texte), restants)
                restants -= n
                if n:
                    fin_x = self._texte(p, x0, y, texte, couleur, px, n)
                    fin_y, fin_px = y, px
                y += 10 * px + 6
                if n < len(texte):
                    break
            if int(t * 2.2) % 2 == 0:
                p.fillRect(QRectF(fin_x + 1, fin_y, 8 * fin_px, 10 * fin_px), QColor(240, 240, 240, 200))
            # Balayage et lignes de trame.
            for yy in range(int(ecran.top()), int(ecran.bottom()), 3):
                p.fillRect(QRectF(ecran.left(), yy, ecran.width(), 1), QColor(0, 0, 0, 55))
            yb = ecran.top() + (t * 55) % (ecran.height() + 60) - 30
            gb = QLinearGradient(0, yb - 30, 0, yb + 30)
            gb.setColorAt(0, QColor(255, 255, 255, 0))
            gb.setColorAt(0.5, QColor(200, 220, 255, 14))
            gb.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillRect(QRectF(ecran.left(), yb - 30, ecran.width(), 60), QBrush(gb))
        p.restore()

        # Reflet sur la vitre.
        reflet = QLinearGradient(ecran.topLeft(), ecran.bottomRight())
        reflet.setColorAt(0, QColor(255, 255, 255, 22))
        reflet.setColorAt(0.45, QColor(255, 255, 255, 0))
        p.setBrush(QBrush(reflet))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(ecran, 9, 9)

        # Fentes du haut-parleur et voyant.
        p.setBrush(QColor('#1a1d23'))
        for k in range(6):
            p.drawRoundedRect(QRectF(62 + k * 9, 174, 5, 10), 2, 2)
        allume = t > 0.3
        if allume:
            halo = QRadialGradient(QPointF(W - 66, 179), 12)
            halo.setColorAt(0, QColor(111, 191, 140, 120))
            halo.setColorAt(1, QColor(111, 191, 140, 0))
            p.setBrush(QBrush(halo))
            p.drawEllipse(QPointF(W - 66, 179), 12, 12)
        p.setBrush(VERT if allume else QColor('#2b3a31'))
        p.drawEllipse(QPointF(W - 66, 179), 3.2, 3.2)


# ------------------------------------------------------------ installation

class Anneau(Anime):
    """Anneau de progression avec pourcentage et comète qui tourne."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(176, 176)
        self.cible = 0.0
        self.valeur = 0.0
        self.fini = False

    def paintEvent(self, e):
        self.valeur += (self.cible - self.valeur) * 0.12
        t = self.t()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(14, 14, 148, 148)
        p.setPen(QPen(SURFACE2, 10, Qt.SolidLine, Qt.FlatCap))
        p.drawEllipse(r)
        couleur = VERT if self.fini else ACCENT_CLAIR
        if self.valeur > 0.002:
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, couleur.lighter(125))
            g.setColorAt(1, couleur)
            p.setPen(QPen(QBrush(g), 10, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(r, 90 * 16, int(-self.valeur * 360 * 16))
        if not self.fini:
            # Comète qui fait le tour de l'anneau.
            a = (t * 200) % 360
            for k in range(14):
                alpha = int(150 * (1 - k / 14))
                p.setPen(QPen(QColor(157, 182, 214, alpha), 3, Qt.SolidLine, Qt.RoundCap))
                p.drawArc(r.adjusted(-11, -11, 11, 11), int((90 - a + k * 3) * 16), 2 * 16)
        f = QFont(self.font())
        f.setPixelSize(34)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(TEXTE)
        p.drawText(QRectF(0, 52, 176, 46), Qt.AlignCenter, f'{round(self.valeur * 100)}%')
        f.setPixelSize(12)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(MUTED)
        p.drawText(QRectF(0, 98, 176, 20), Qt.AlignCenter, 'terminé' if self.fini else 'installé')


class Mosaique(Anime):
    """Pavés de mosaïque Vidéotex qui s'allument au fil de la copie."""

    COLONNES, RANGEES = 44, 3

    def __init__(self):
        super().__init__()
        self.setFixedHeight(3 * 12 + 2)
        self.valeur = 0.0
        self.cible = 0.0
        random.seed(7)
        self.ordre = list(range(self.COLONNES * self.RANGEES))
        self.teinte = [random.random() for _ in self.ordre]

    def paintEvent(self, e):
        self.valeur += (self.cible - self.valeur) * 0.12
        t = self.t()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = self.COLONNES
        larg = (self.width() - (n - 1) * 3) / n
        allumes = self.valeur * n
        for c in range(n):
            for r in range(self.RANGEES):
                rect = QRectF(c * (larg + 3), r * 12, larg, 9)
                if c < int(allumes):
                    onde = 0.5 + 0.5 * math.sin(t * 5 - c * 0.35 + r * 0.8)
                    base = ACCENT_CLAIR if self.teinte[c * 3 + r] > 0.25 else BLEU
                    col = QColor(base)
                    col.setAlpha(int(150 + 105 * onde))
                elif c == int(allumes) and self.valeur < 1:
                    col = QColor(BLEU)
                    col.setAlpha(int(60 + 140 * (0.5 + 0.5 * math.sin(t * 14 + r))))
                else:
                    col = SURFACE2
                p.setBrush(col)
                p.setPen(Qt.NoPen)
                p.drawRoundedRect(rect, 2, 2)


class LigneEtape(Anime):
    """Une étape de la liste : attente, en cours (rotation), faite (coche dessinée)."""

    def __init__(self, titre):
        super().__init__()
        self.titre = titre
        self.etat = 'attente'
        self.depuis = 0.0
        self.setFixedHeight(30)

    def changer(self, etat):
        self.etat = etat
        self.depuis = self.t()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.t()
        c = QPointF(10, 15)
        if self.etat == 'attente':
            p.setPen(QPen(BORDER_FORT, 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, 7, 7)
        elif self.etat == 'actif':
            p.setPen(QPen(BORDER, 2))
            p.drawEllipse(c, 7, 7)
            p.setPen(QPen(BLEU, 2, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(QRectF(3, 8, 14, 14), int(-(t * 420) % 360 * 16), 110 * 16)
        elif self.etat == 'fait':
            k = lisse((t - self.depuis) / 0.35)
            p.setPen(Qt.NoPen)
            p.setBrush(VERT_FOND)
            p.drawEllipse(c, 8 * (0.6 + 0.4 * k), 8 * (0.6 + 0.4 * k))
            chemin = QPainterPath(QPointF(6, 15.5))
            chemin.lineTo(9, 18.5)
            chemin.lineTo(14.5, 11.5)
            p.setPen(QPen(VERT, 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            longueur = chemin.length() * k
            p.drawPath(_partiel(chemin, longueur))
        elif self.etat == 'erreur':
            p.setPen(QPen(ROUGE, 2, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(6, 11), QPointF(14, 19))
            p.drawLine(QPointF(14, 11), QPointF(6, 19))
        f = QFont(self.font())
        f.setPixelSize(13)
        f.setWeight(QFont.DemiBold if self.etat == 'actif' else QFont.Normal)
        p.setFont(f)
        p.setPen(TEXTE if self.etat == 'actif' else MUTED if self.etat == 'fait' else SOFT)
        p.drawText(QRectF(28, 0, self.width() - 28, 30), Qt.AlignLeft | Qt.AlignVCenter, self.titre)


def _partiel(chemin, longueur):
    """Début d'un chemin, sur une longueur donnée (animation de tracé)."""
    out = QPainterPath()
    if longueur <= 0:
        return out
    total = chemin.length()
    pas = 40
    out.moveTo(chemin.pointAtPercent(0))
    for k in range(1, pas + 1):
        d = total * k / pas
        if d > longueur:
            out.lineTo(chemin.pointAtPercent(chemin.percentAtLength(longueur)))
            break
        out.lineTo(chemin.pointAtPercent(chemin.percentAtLength(d)))
    return out


class GrandeCoche(Anime):
    """Cercle qui se trace, coche, onde et étincelles (ou croix en cas d'échec)."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(150, 150)
        self.erreur = False
        random.seed(3)
        self.particules = [(random.uniform(0, 2 * math.pi), random.uniform(46, 70), random.uniform(1.6, 3.2))
                           for _ in range(18)]

    def demarrer(self, erreur=False):
        self.erreur = erreur
        self.horloge.restart()

    def paintEvent(self, e):
        t = self.t()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(75, 75)
        couleur = ROUGE if self.erreur else VERT
        fond = QColor('#281a1c') if self.erreur else VERT_FOND

        # Onde qui s'élargit une fois la coche tracée.
        onde = (t - 0.85) / 0.9
        if 0 < onde < 1:
            col = QColor(couleur)
            col.setAlpha(int(120 * (1 - onde)))
            p.setPen(QPen(col, 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, 44 + 26 * onde, 44 + 26 * onde)

        k = lisse(t / 0.55)
        p.setPen(Qt.NoPen)
        p.setBrush(fond)
        p.drawEllipse(c, 44 * (0.7 + 0.3 * k), 44 * (0.7 + 0.3 * k))
        p.setPen(QPen(couleur, 3.2, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(31, 31, 88, 88), 90 * 16, int(-k * 360 * 16))

        k2 = lisse((t - 0.5) / 0.4)
        p.setPen(QPen(couleur, 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        if self.erreur:
            p.drawLine(QPointF(60, 60), QPointF(60 + 30 * k2, 60 + 30 * k2))
            k3 = lisse((t - 0.7) / 0.3)
            if k3 > 0:
                p.drawLine(QPointF(90, 60), QPointF(90 - 30 * k3, 60 + 30 * k3))
        else:
            chemin = QPainterPath(QPointF(57, 77))
            chemin.lineTo(70, 90)
            chemin.lineTo(95, 62)
            p.drawPath(_partiel(chemin, chemin.length() * k2))

            # Étincelles.
            s = (t - 0.8) / 0.9
            if 0 < s < 1:
                for ang, dist, taille in self.particules:
                    d = dist * lisse(s)
                    col = QColor(BLEU if taille > 2.6 else couleur)
                    col.setAlpha(int(220 * (1 - s)))
                    p.setPen(Qt.NoPen)
                    p.setBrush(col)
                    p.drawEllipse(QPointF(75 + math.cos(ang) * d, 75 + math.sin(ang) * d), taille, taille)


# ------------------------------------------------------------------ pages

def label(texte, nom=None, wrap=True):
    l = QLabel(texte)
    if nom:
        l.setObjectName(nom)
    l.setWordWrap(wrap)
    return l


class Page(QWidget):
    titre_bouton = 'Suivant'

    def __init__(self):
        super().__init__()
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(40, 36, 40, 24)
        self.lay.setSpacing(0)

    def entrer(self):
        pass


class PageAccueil(Page):
    def __init__(self, version, mise_a_jour):
        super().__init__()
        self.minitel = MinitelAnime(version)
        self.titre = label(f'Bienvenue dans l\'installation d\'Info Télix {version}', 'titre')
        texte = ('Cet assistant va installer l\'émulateur de Minitel Info Télix sur votre ordinateur. '
                 'Il ne prend que quelques instants.')
        if mise_a_jour:
            texte += '\n\nUne version d\'Info Télix est déjà installée : elle sera mise à jour.'
        self.texte = label(texte, 'sous')
        self.conseil = label('Cliquez sur Suivant pour continuer.', 'petit')
        h = QHBoxLayout()
        h.addStretch()
        h.addWidget(self.minitel)
        h.addStretch()
        self.lay.addLayout(h)
        self.lay.addSpacing(18)
        self.lay.addWidget(self.titre)
        self.lay.addSpacing(10)
        self.lay.addWidget(self.texte)
        self.lay.addStretch()
        self.lay.addWidget(self.conseil)

    def entrer(self):
        self.minitel.recommencer()
        apparition([self.titre, self.texte, self.conseil], delai=500, pas=140)


class PageLicence(Page):
    def __init__(self, texte_licence, rappel):
        super().__init__()
        self.titre = label('Contrat de licence', 'titre')
        self.sous = label('Info Télix est un logiciel libre, distribué sous licence MIT. '
                          'Lisez-la, puis acceptez-la pour continuer.', 'sous')
        self.zone = QPlainTextEdit(texte_licence)
        self.zone.setReadOnly(True)
        self.accepte = QCheckBox('J\'accepte les termes du contrat de licence')
        self.accepte.toggled.connect(rappel)
        self.lay.addWidget(self.titre)
        self.lay.addSpacing(8)
        self.lay.addWidget(self.sous)
        self.lay.addSpacing(16)
        self.lay.addWidget(self.zone, 1)
        self.lay.addSpacing(14)
        self.lay.addWidget(self.accepte)

    def entrer(self):
        apparition([self.titre, self.sous, self.zone, self.accepte], pas=90)


class PageOptions(Page):
    titre_bouton = 'Installer'

    def __init__(self, manifeste, rappel):
        super().__init__()
        self.m = manifeste
        self.rappel = rappel
        self.titre = label('Options d\'installation', 'titre')
        self.sous = label('Choisissez où installer Info Télix et les raccourcis à créer.', 'sous')
        self.titre_dossier = label('Dossier de destination', None)
        self.titre_dossier.setStyleSheet('font-weight: 600;')
        self.dossier = QLineEdit(inst.dossier_par_defaut())
        self.dossier.textChanged.connect(self.verifier)
        parcourir = QPushButton('Parcourir…')
        parcourir.clicked.connect(self.choisir)
        ligne = QHBoxLayout()
        ligne.setSpacing(8)
        ligne.addWidget(self.dossier, 1)
        ligne.addWidget(parcourir)
        self.ligne = QWidget()
        self.ligne.setLayout(ligne)
        ligne.setContentsMargins(0, 0, 0, 0)
        self.espace = label('', 'petit')
        self.maj = label('', 'alerte')
        self.titre_raccourcis = label('Raccourcis', None)
        self.titre_raccourcis.setStyleSheet('font-weight: 600;')
        self.cases = {}
        for cle, texte, defaut in inst.options_systeme():
            case = QCheckBox(texte)
            case.setChecked(defaut)
            self.cases[cle] = case

        self.lay.addWidget(self.titre)
        self.lay.addSpacing(8)
        self.lay.addWidget(self.sous)
        self.lay.addSpacing(24)
        self.lay.addWidget(self.titre_dossier)
        self.lay.addSpacing(8)
        self.lay.addWidget(self.ligne)
        self.lay.addSpacing(8)
        self.lay.addWidget(self.espace)
        self.lay.addSpacing(10)
        self.lay.addWidget(self.maj)
        self.lay.addSpacing(18)
        self.lay.addWidget(self.titre_raccourcis)
        self.lay.addSpacing(10)
        for case in self.cases.values():
            self.lay.addWidget(case)
            self.lay.addSpacing(8)
        self.lay.addStretch()
        self.verifier()

    def choisir(self):
        d = QFileDialog.getExistingDirectory(self, 'Dossier de destination', self.dossier.text())
        if d:
            self.dossier.setText(str(Path(d)))

    def valide(self):
        return bool(self.dossier.text().strip()) and self._assez

    def verifier(self):
        d = self.dossier.text().strip()
        besoin = self.m['octets'] if self.m else 160 * 1024 * 1024
        libre = inst.espace_libre(d) if d else None
        self._assez = libre is None or libre > besoin
        txt = f'Espace nécessaire : {inst.taille_lisible(besoin)}'
        if libre is not None:
            txt += f'  ·  Disponible : {inst.taille_lisible(libre)}'
        if not self._assez:
            txt += '  ·  espace insuffisant'
        self.espace.setText(txt)
        self.espace.setStyleSheet(f'color: {ROUGE.name()};' if not self._assez else '')
        maj = inst.deja_installe(d, self.m) if d else False
        self.maj.setText('Info Télix est déjà installé dans ce dossier : il sera mis à jour, '
                         'vos réglages sont conservés.')
        self.maj.setVisible(maj)
        self.rappel()

    def choix(self):
        return {cle: case.isChecked() for cle, case in self.cases.items()}

    def entrer(self):
        elements = [self.titre, self.sous, self.titre_dossier, self.ligne, self.espace, self.titre_raccourcis]
        apparition(elements + list(self.cases.values()), pas=70)


class PageInstallation(Page):
    def __init__(self):
        super().__init__()
        self.titre = label('Installation en cours…', 'titre')
        self.sous = label('Préparation', 'sous')
        self.anneau = Anneau()
        self.lignes = [LigneEtape(t) for t, _d, _p, _s in inst.Installation.ETAPES]
        liste = QVBoxLayout()
        liste.setSpacing(4)
        liste.addStretch()
        for l in self.lignes:
            liste.addWidget(l)
        liste.addStretch()
        centre = QHBoxLayout()
        centre.setSpacing(36)
        centre.addWidget(self.anneau)
        centre.addLayout(liste, 1)
        self.mosaique = Mosaique()
        self.fichier = label('', 'mono', wrap=False)
        self.fichier.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.compte = label('', 'petit', wrap=False)
        bas = QHBoxLayout()
        bas.addWidget(self.fichier, 1)
        bas.addWidget(self.compte)

        self.lay.addWidget(self.titre)
        self.lay.addSpacing(8)
        self.lay.addWidget(self.sous)
        self.lay.addSpacing(22)
        self.lay.addLayout(centre)
        self.lay.addStretch()
        self.lay.addWidget(self.mosaique)
        self.lay.addSpacing(12)
        self.lay.addLayout(bas)

    def etape(self, i):
        for k, l in enumerate(self.lignes):
            if k < i and l.etat != 'fait':
                l.changer('fait')
            elif k == i:
                l.changer('actif')
        self.sous.setText(inst.Installation.ETAPES[i][1] + '…')
        apparition([self.sous], duree=350)

    def progres(self, v):
        self.anneau.cible = v
        self.mosaique.cible = v

    def nom_fichier(self, nom, n, total):
        metriques = self.fichier.fontMetrics()
        self.fichier.setText(metriques.elidedText(nom, Qt.ElideMiddle, max(self.fichier.width(), 200)))
        self.compte.setText(f'{n} / {total} fichiers' if total else '')

    def terminer(self, ok):
        for l in self.lignes:
            if l.etat == 'actif':
                l.changer('fait' if ok else 'erreur')
        self.anneau.fini = ok

    def entrer(self):
        apparition([self.titre, self.sous, self.anneau] + self.lignes + [self.mosaique], pas=60)


class PageFin(Page):
    titre_bouton = 'Terminer'

    def __init__(self):
        super().__init__()
        self.coche = GrandeCoche()
        self.titre = label('', 'titre')
        self.titre.setAlignment(Qt.AlignCenter)
        self.texte = label('', 'sous')
        self.texte.setAlignment(Qt.AlignCenter)
        self.lancer = QCheckBox('Lancer Info Télix maintenant')
        self.lancer.setChecked(True)
        self.note = label('', 'info')
        h = QHBoxLayout()
        h.addStretch()
        h.addWidget(self.coche)
        h.addStretch()
        hl = QHBoxLayout()
        hl.addStretch()
        hl.addWidget(self.lancer)
        hl.addStretch()
        self.lay.addStretch()
        self.lay.addLayout(h)
        self.lay.addSpacing(14)
        self.lay.addWidget(self.titre)
        self.lay.addSpacing(8)
        self.lay.addWidget(self.texte)
        self.lay.addSpacing(20)
        self.lay.addLayout(hl)
        self.lay.addStretch()
        self.lay.addWidget(self.note)

    def remplir(self, ok, dossier, message, demo):
        if ok:
            self.titre.setText('Info Télix est installé')
            self.texte.setText(f'L\'application a été installée dans\n{dossier}')
            notes = {
                'windows': 'Pour la désinstaller : Paramètres › Applications › Info Télix.',
                'macos': 'Pour la désinstaller, placez Info Telix.app dans la corbeille.',
                'linux': 'Commande : infotelix  ·  Désinstallation : desinstaller.sh dans le dossier.',
            }
            self.note.setText(notes[inst.SYSTEME] if not demo else 'Mode démonstration : rien n\'a été installé.')
        else:
            self.titre.setText('L\'installation n\'a pas abouti')
            self.texte.setText(message)
            self.note.setText('Aucune modification n\'a été conservée. Vous pouvez relancer l\'installation.')
        self.lancer.setVisible(ok and not demo)
        self.coche.demarrer(not ok)

    def entrer(self):
        apparition([self.titre, self.texte, self.lancer, self.note], delai=700, pas=120)


# ------------------------------------------------------------------ fil

class Travail(QThread):
    etape = Signal(int)
    progres = Signal(float)
    fichier = Signal(str, int, int)
    termine = Signal(bool, str)

    def __init__(self, dossier, choix):
        super().__init__()
        self.inst = inst.Installation(dossier, choix, self.etape.emit, self.progres.emit, self.fichier.emit)

    def run(self):
        try:
            self.inst.executer()
            self.termine.emit(True, '')
        except inst.Annule:
            self.inst.annuler_modifications()
            self.termine.emit(False, 'Installation annulée.')
        except Exception as exc:                      # message montré à l'utilisateur
            self.inst.annuler_modifications()
            self.termine.emit(False, str(exc) or exc.__class__.__name__)


# --------------------------------------------------------------- fenêtre

class Assistant(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName('racine')
        self.m = inst.manifeste()
        self.demo = self.m is None
        version = inst.version()
        self.setWindowTitle('Installation d\'Info Télix')
        icone = QPixmap(str(inst.ressource('data', 'icon.png')))
        self.setWindowIcon(QIcon(icone))
        self.setFixedSize(QSize(880, 560))

        licence_path = inst.ressource('data', 'LICENSE')
        licence = licence_path.read_text(encoding='utf-8') if licence_path.exists() else 'MIT License'

        self.barre = BarreLaterale(icone, version)
        self.pile = QWidget()
        self.pile.setObjectName('pile')
        self.pages = [
            PageAccueil(version, inst.deja_installe(inst.dossier_par_defaut(), self.m)),
            PageLicence(licence, self.maj_boutons),
            None,
            PageInstallation(),
            PageFin(),
        ]
        self.pages[2] = PageOptions(self.m, self.maj_boutons)
        for p in self.pages:
            p.setParent(self.pile)
            p.hide()

        self.b_annuler = QPushButton('Annuler')
        self.b_prec = QPushButton('Précédent')
        self.b_suiv = QPushButton('Suivant')
        self.b_suiv.setObjectName('primaire')
        self.b_suiv.setDefault(True)
        self.b_annuler.clicked.connect(self.close)
        self.b_prec.clicked.connect(lambda: self.aller(self.index - 1))
        self.b_suiv.clicked.connect(self.suivant)
        bas = QHBoxLayout()
        bas.setContentsMargins(40, 14, 28, 14)
        bas.addWidget(self.b_annuler)
        bas.addStretch()
        bas.addWidget(self.b_prec)
        bas.addSpacing(6)
        bas.addWidget(self.b_suiv)
        barre_bas = QFrame()
        barre_bas.setObjectName('barreBas')
        barre_bas.setLayout(bas)

        droite = QVBoxLayout()
        droite.setContentsMargins(0, 0, 0, 0)
        droite.setSpacing(0)
        droite.addWidget(self.pile, 1)
        droite.addWidget(barre_bas)
        racine = QHBoxLayout(self)
        racine.setContentsMargins(0, 0, 0, 0)
        racine.setSpacing(0)
        racine.addWidget(self.barre)
        racine.addLayout(droite, 1)

        self.index = -1
        self.etat = 'saisie'          # saisie, installation, fini
        self.travail = None
        self._glisse = QVariantAnimation(self)
        self._glisse.setDuration(460)
        self._glisse.setEasingCurve(QEasingCurve.OutCubic)
        self._glisse.valueChanged.connect(lambda v: self.pages[self.index].move(int(v), 0))
        QTimer.singleShot(0, lambda: self.aller(0))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        for p in self.pages:
            p.resize(self.pile.size())

    def aller(self, i):
        sens = 1 if i >= self.index else -1
        if 0 <= self.index < len(self.pages):
            self.pages[self.index].hide()
        self.index = i
        page = self.pages[i]
        page.resize(self.pile.size())
        page.move(60 * sens, 0)
        page.show()
        self._glisse.stop()
        self._glisse.setStartValue(60 * sens)
        self._glisse.setEndValue(0)
        self._glisse.start()
        page.entrer()
        self.barre.aller(i)
        self.maj_boutons()

    def maj_boutons(self):
        if not hasattr(self, 'b_suiv') or self.index < 0:
            return
        page = self.pages[self.index]
        self.b_suiv.setText(page.titre_bouton)
        self.b_prec.setVisible(self.index in (1, 2))
        self.b_annuler.setVisible(self.etat != 'fini')
        if self.index == 1:
            self.b_suiv.setEnabled(self.pages[1].accepte.isChecked())
        elif self.index == 2:
            self.b_suiv.setEnabled(self.pages[2].valide())
        elif self.index == 3:
            self.b_suiv.setEnabled(False)
            self.b_suiv.setText('Installation…')
        else:
            self.b_suiv.setEnabled(True)

    def suivant(self):
        if self.index == 2:
            return self.installer()
        if self.index == 4:
            if self.pages[4].lancer.isVisible() and self.pages[4].lancer.isChecked():
                inst.lancer(self.dossier)
            self.etat = 'fini'
            return self.close()
        self.aller(self.index + 1)

    def installer(self):
        self.dossier = self.pages[2].dossier.text().strip()
        self.etat = 'installation'
        self.aller(3)
        self.barre.occupe = True
        page = self.pages[3]
        self.travail = Travail(self.dossier, self.pages[2].choix())
        self.travail.etape.connect(page.etape)
        self.travail.progres.connect(page.progres)
        self.travail.fichier.connect(page.nom_fichier)
        self.travail.termine.connect(self.fin)
        QTimer.singleShot(650, self.travail.start)

    def fin(self, ok, message):
        page = self.pages[3]
        page.terminer(ok)
        self.barre.occupe = False
        if not ok and message == 'Installation annulée.':
            self.etat = 'fini'
            return self.close()
        page.titre.setText('Installation terminée' if ok else 'Installation interrompue')
        self.barre.erreur = not ok

        def montrer():
            self.etat = 'fini'
            self.pages[4].remplir(ok, self.dossier, message, self.demo)
            self.aller(4)
        QTimer.singleShot(1100 if ok else 400, montrer)

    def closeEvent(self, e):
        if self.etat == 'fini':
            return e.accept()
        question = ('Voulez-vous interrompre l\'installation ? Les fichiers déjà copiés seront retirés.'
                    if self.etat == 'installation' else 'Voulez-vous quitter l\'installation d\'Info Télix ?')
        boite = QMessageBox(QMessageBox.Question, 'Quitter l\'installation', question,
                            QMessageBox.Yes | QMessageBox.No, self)
        boite.button(QMessageBox.Yes).setText('Quitter')
        boite.button(QMessageBox.No).setText('Continuer')
        boite.setDefaultButton(QMessageBox.No)
        if boite.exec() != QMessageBox.Yes:
            return e.ignore()
        if self.etat == 'installation' and self.travail and self.travail.isRunning():
            self.travail.inst.stop = True
            self.b_annuler.setEnabled(False)
            self.pages[3].sous.setText('Annulation…')
            return e.ignore()                 # la fenêtre se ferme à la fin du retour arrière
        e.accept()


def main():
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    app = QApplication(sys.argv[:1])
    app.setApplicationName('Installation d\'Info Télix')
    app.setStyle('Fusion')
    app.setStyleSheet(feuille_de_style())
    fenetre = Assistant()
    fenetre.show()
    return app.exec()
