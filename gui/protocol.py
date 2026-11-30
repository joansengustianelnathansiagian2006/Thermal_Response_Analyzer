"""Strict decoder for the existing, unversioned firmware protocol."""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Packet:
    kind: str
    board: int
    seq: int
    time_s: float = 0
    temp_c: float | None = None
    period_s: float = 0
    derivative: float | None = None
    tau_s: float | None = None
    rise_s: float | None = None
    task: str = ''
    start_s: float = 0
    duration_s: float = 0


def optional_ms(value):
    return None if value == -1 else value / 1000


def parse_line(line):
    fields = line.strip().split(',')
    kind = fields[0]
    if kind not in ('DATA1', 'DATA2', 'TRACE', 'TRACE2'):
        return None  # Boot and diagnostic text is preserved in raw logging.
    lengths = {'DATA1': 5, 'DATA2': 8, 'TRACE': 6, 'TRACE2': (5, 6)}
    expected = lengths[kind]
    valid_length = len(fields) in expected if isinstance(expected, tuple) else len(fields) == expected
    if not valid_length:
        raise ValueError('Jumlah field salah')
    numeric = fields[1:] if kind.startswith('DATA') else (fields[3:] if kind == 'TRACE' else fields[2:])
    if any(not re.fullmatch(r'-?\d{1,20}', v) for v in numeric):
        raise ValueError('Field harus integer')
    v = list(map(int, numeric))
    if not 0 <= v[0] <= 0xFFFFFFFF:
        raise ValueError('Sequence di luar uint32')
    if kind.startswith('DATA'):
        seq, ms, temp = v[:3]
        period = v[-1]
        if not 0 <= ms <= 0xFFFFFFFF or not -1 <= temp <= 1023750 or period not in (250, 500):
            raise ValueError('Data sensor di luar kontrak')
        if kind == 'DATA2' and (
            not -2147483648 <= v[3] <= 2147483647
            or not -1 <= v[4] <= 2147483647
            or not -1 <= v[5] <= 2147483647
        ):
            raise ValueError('Hasil analisis invalid')
        return Packet(kind, int(kind[-1]), seq, ms / 1000, optional_ms(temp), period / 1000,
                      v[3] / 1000 if kind == 'DATA2' and temp != -1 else None,
                      optional_ms(v[4]) if kind == 'DATA2' else None,
                      optional_ms(v[5]) if kind == 'DATA2' else None)
    if kind == 'TRACE':
        if fields[1] != '1' or fields[2] not in ('ACQ', 'TX') or not 0 <= v[1] <= v[2] <= 0x7FFFFFFFFFFFFFFF:
            raise ValueError('TRACE invalid')
        return Packet(kind, 1, v[0], task=fields[2], start_s=v[1] / 1e6, duration_s=(v[2]-v[1]) / 1e6)
    if fields[1] != 'PROC' or any(not 0 <= x <= 0xFFFFFFFF for x in v[1:]):
        raise ValueError('TRACE2 invalid')
    if len(fields) == 6 and v[3] not in (250, 500):
        raise ValueError('TRACE2 period invalid')
    return Packet(kind, 2, v[0], period_s=v[3] / 1000 if len(fields) == 6 else 0,
                  task='PROC', start_s=v[1] / 1000, duration_s=v[2] / 1e6)


class Framer:
    """Discard an overlong frame through newline; never parse its truncated tail."""
    def __init__(self, limit=512):
        self.buffer = bytearray()
        self.limit = limit
        self.dropping = False
        self.overflows = 0

    def feed(self, data):
        lines = []
        for byte in data:
            if byte == 10:
                if not self.dropping:
                    lines.append(bytes(self.buffer).decode('ascii', errors='replace').rstrip('\r'))
                self.buffer.clear()
                self.dropping = False
            elif not self.dropping:
                self.buffer.append(byte)
                if len(self.buffer) > self.limit:
                    self.overflows += 1
                    self.buffer.clear()
                    self.dropping = True
        return lines


class SequenceTracker:
    """Bounded reorder window; reset is inferred, not a verified run identifier."""
    def __init__(self):
        self.last = None
        self.timestamp = None
        self.seen = set()
        self.missing = set()
        self.loss = self.duplicates = self.reordered = self.resets = self.received = 0

    def update(self, seq, timestamp):
        if self.last is not None and seq < self.last and timestamp < self.timestamp and (seq == 0 or self.last-seq > 32):
            self.resets += 1
            self.last = None
            self.seen.clear()
            self.missing.clear()
            status = 'reset'
        else:
            status = 'ok'
        if seq in self.seen:
            self.duplicates += 1
            return 'duplicate'
        self.received += 1
        if self.last is not None:
            if seq > self.last + 1:
                self.loss += seq-self.last-1
                self.missing.update(range(max(self.last+1, seq-2048), seq))
                status = 'gap'
            elif seq < self.last:
                self.reordered += 1
                if seq in self.missing:
                    self.missing.remove(seq)
                    self.loss -= 1
                self.seen.add(seq)
                return 'reorder'
        self.last, self.timestamp = seq, timestamp
        self.seen.add(seq)
        self.seen = {s for s in self.seen if s >= seq-2048}
        self.missing = {s for s in self.missing if s >= seq-2048}
        return status
