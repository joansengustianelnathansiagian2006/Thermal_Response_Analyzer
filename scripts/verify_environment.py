"""Verifikasi dependency PC tanpa firmware, GUI proyek, atau akses port fisik."""
import importlib.metadata
import json
import os
import platform
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pyqtgraph as pg
import serial
from serial.tools import list_ports
from PyQt6.QtCore import QT_VERSION_STR, qVersion
from PyQt6.QtWidgets import QApplication


def main():
    app = QApplication([])
    plot = pg.PlotWidget()
    plot.plot(np.arange(10), np.arange(10) ** 2)
    app.processEvents()
    if plot.grab().isNull():
        raise RuntimeError("Qt gagal merender plot offscreen")
    plot.close()
    with serial.serial_for_url("loop://", timeout=1) as port:
        payload = b"thermal-environment-check"
        port.write(payload)
        if port.read(len(payload)) != payload:
            raise RuntimeError("Loopback serial gagal")
    result = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "qt_binding_version": QT_VERSION_STR,
        "qt_runtime": qVersion(),
        "packages": {name: importlib.metadata.version(name) for name in
                     ("pyserial", "PyQt6", "pyqtgraph", "numpy", "pytest")},
        "checks": {"qt_offscreen_render": "PASS", "serial_loopback": "PASS"},
        "ports": [{"port": p.device, "description": p.description,
                   "vid": p.vid, "pid": p.pid} for p in list_ports.comports()],
        "hardware_tested": False,
    }
    root = Path(__file__).resolve().parents[1]
    destination = root / "results" / "environment.local.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
