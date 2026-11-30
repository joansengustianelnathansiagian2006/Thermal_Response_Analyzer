from pathlib import Path
import os
from PyQt6.QtGui import QFont, QFontDatabase
import pyqtgraph as pg


def apply_theme(app):
    # The Windows offscreen Qt plugin may not enumerate system fonts.
    fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    for name in ('segoeui.ttf','segoeuib.ttf'):
        if (fonts/name).exists(): QFontDatabase.addApplicationFont(str(fonts/name))
    app.setFont(QFont('Segoe UI',9))
    app.setStyle('Fusion')
    app.setStyleSheet('''QWidget { background:#111b28; color:#e0e8f2; font-family:Segoe UI; font-size:12px; }
    QPushButton,QComboBox,QLineEdit,QDoubleSpinBox { background:#253449; border:1px solid #3e526b; border-radius:4px; padding:5px; }
    QPushButton:hover { background:#36526e; } QTabBar::tab { padding:9px 20px; background:#202c3b; }
    QTabBar::tab:selected { background:#325675; } QHeaderView::section { background:#253449; padding:4px; }
    QTableWidget { gridline-color:#304158; }''')
    pg.setConfigOptions(background='#0c1420',foreground='#b9cadc',antialias=True)
