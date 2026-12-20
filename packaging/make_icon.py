"""Génère packaging/icon.png (256 x 256) à partir de l'icône de l'application."""
import os
import sys

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from PySide6.QtWidgets import QApplication  # noqa: E402

from infotelix.window import app_icon  # noqa: E402

app = QApplication([])
out = os.path.join(os.path.dirname(__file__), 'icon.png')
app_icon().pixmap(256, 256).save(out, 'PNG')
print(out)
