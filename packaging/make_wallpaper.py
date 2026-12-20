"""Génère le fond d'écran d'Info Télix : colline verte sous un ciel bleu, flouté.

Création originale (dessinée ici avec QPainter), dans l'esprit des fonds de
bureau de la fin des années 1990. Sortie : src/infotelix/data/fond.jpg (4K).
"""
import os
import random
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QGuiApplication, QImage, QLinearGradient, QPainter,
                           QPainterPath, QRadialGradient)

W, H = 3840, 2160
OUT = os.path.join(os.path.dirname(__file__), '..', 'src', 'infotelix', 'data', 'fond.jpg')


def blur(img, factor=48, passes=3):
    """Flou doux : réductions et agrandissements successifs avec lissage."""
    small = img
    for _ in range(passes):
        small = small.scaled(max(1, small.width() // 2), max(1, small.height() // 2),
                             Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    small = small.scaled(img.width() // factor, img.height() // factor,
                         Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    big = small
    while big.width() < img.width():
        big = big.scaled(min(img.width(), big.width() * 2), min(img.height(), big.height() * 2),
                         Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return big.scaled(img.width(), img.height(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def main():
    QGuiApplication(sys.argv)
    rnd = random.Random(98)
    img = QImage(W, H, QImage.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)

    sky = QLinearGradient(0, 0, 0, H * 0.75)
    sky.setColorAt(0.0, QColor('#1d5fc9'))
    sky.setColorAt(0.45, QColor('#3f8ae6'))
    sky.setColorAt(1.0, QColor('#a9d3f7'))
    p.fillRect(img.rect(), sky)

    # Nuages : amas de taches blanches translucides.
    for cx, cy, size in ((0.18, 0.20, 1.0), (0.55, 0.12, 0.7), (0.80, 0.30, 1.2), (0.38, 0.38, 0.6)):
        for _ in range(26):
            x = (cx + rnd.uniform(-0.09, 0.09) * size) * W
            y = (cy + rnd.uniform(-0.03, 0.03) * size) * H
            r = rnd.uniform(90, 230) * size
            g = QRadialGradient(QPointF(x, y), r)
            g.setColorAt(0.0, QColor(255, 255, 255, 150))
            g.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(QPointF(x, y), r * 1.6, r)

    # Colline lointaine, plus bleutée.
    back = QPainterPath(QPointF(0, H * 0.70))
    back.cubicTo(QPointF(W * 0.35, H * 0.58), QPointF(W * 0.70, H * 0.66), QPointF(W, H * 0.60))
    back.lineTo(W, H)
    back.lineTo(0, H)
    g = QLinearGradient(0, H * 0.58, 0, H)
    g.setColorAt(0.0, QColor('#6fa83a'))
    g.setColorAt(1.0, QColor('#3c7420'))
    p.setBrush(g)
    p.drawPath(back)

    # Colline principale, éclairée par le haut.
    hill = QPainterPath(QPointF(0, H * 0.82))
    hill.cubicTo(QPointF(W * 0.25, H * 0.55), QPointF(W * 0.55, H * 0.52), QPointF(W * 0.78, H * 0.66))
    hill.cubicTo(QPointF(W * 0.88, H * 0.72), QPointF(W * 0.95, H * 0.78), QPointF(W, H * 0.80))
    hill.lineTo(W, H)
    hill.lineTo(0, H)
    g = QLinearGradient(W * 0.3, H * 0.52, W * 0.5, H)
    g.setColorAt(0.0, QColor('#9bd14a'))
    g.setColorAt(0.35, QColor('#5aa82a'))
    g.setColorAt(1.0, QColor('#2a6a14'))
    p.setBrush(g)
    p.drawPath(hill)

    # Lumière rasante sur le sommet.
    glow = QRadialGradient(QPointF(W * 0.42, H * 0.58), W * 0.35)
    glow.setColorAt(0.0, QColor(255, 255, 210, 70))
    glow.setColorAt(1.0, QColor(255, 255, 210, 0))
    p.setClipPath(hill)
    p.fillRect(QRectF(0, 0, W, H), glow)
    p.end()

    out = blur(img)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.save(OUT, 'JPG', 86)
    print(os.path.abspath(OUT), os.path.getsize(OUT))


if __name__ == '__main__':
    main()
