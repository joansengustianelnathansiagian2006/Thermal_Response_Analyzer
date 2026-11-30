"""One bounded producer queue and background reader per USB serial port."""
from queue import Queue, Full
from threading import Event
import time
import serial
from serial.tools import list_ports
from PyQt6.QtCore import QThread, pyqtSignal
from .protocol import Framer


def available_ports():
    return [(p.device, p.description) for p in list_ports.comports()]


class SerialWorker(QThread):
    status = pyqtSignal(int, str)

    def __init__(self, board, port, raw_path, serial_factory=None):
        super().__init__()
        self.board, self.port, self.raw_path = board, port, raw_path
        self.queue = Queue(maxsize=4096)
        self.stop_event = Event()
        self.dropped = 0
        self.factory = serial_factory or serial.Serial

    def stop(self):
        self.stop_event.set()

    def run(self):
        handle = None
        try:
            self.raw_path.parent.mkdir(parents=True, exist_ok=True)
            with self.raw_path.open('ab', buffering=0) as raw:
                while not self.stop_event.is_set():
                    try:
                        handle = self.factory(port=None, baudrate=115200, timeout=0.1)
                        handle.dtr = False
                        handle.rts = False
                        handle.port = self.port
                        handle.open()
                        framer = Framer()
                        self.status.emit(self.board, f'{self.port}: terhubung; menunggu telemetry')
                        while not self.stop_event.is_set():
                            chunk = handle.read(min(handle.in_waiting or 1, 4096))
                            if not chunk:
                                continue
                            raw.write(chunk)
                            for line in framer.feed(chunk):
                                try:
                                    self.queue.put_nowait((time.time(), line))
                                except Full:
                                    self.dropped += 1
                            if framer.overflows:
                                self.status.emit(self.board, f'Frame overflow: {framer.overflows}')
                                framer.overflows = 0
                    except (serial.SerialException, OSError) as exc:
                        self.status.emit(self.board, f'{self.port}: {exc}; reconnect 2 s')
                    finally:
                        if handle is not None:
                            handle.close()
                            handle = None
                    self.stop_event.wait(2)
        except OSError as exc:
            self.status.emit(self.board, f'Logging gagal: {exc}')
        finally:
            self.status.emit(self.board, f'{self.port}: terputus')
