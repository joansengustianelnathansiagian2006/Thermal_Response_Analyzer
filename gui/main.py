"""Run from the project root: python gui/main.py [--demo]."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PyQt6.QtWidgets import QApplication
import pyqtgraph as pg
from gui.dashboard import Dashboard
from gui.theme import apply_theme


def main():
    app=QApplication(sys.argv)
    apply_theme(app)
    window=Dashboard(demo='--demo' in sys.argv); window.show()
    return app.exec()


if __name__=='__main__': sys.exit(main())
