from datetime import datetime
from dataclasses import asdict
from pathlib import Path
import csv
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]


class SessionLog:
    def __init__(self, synthetic=False):
        self.synthetic = synthetic
        self.id = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        base = ROOT/'data'/'synthetic' if synthetic else ROOT/'data'
        self.raw_dir = base/'raw'/self.id
        self.raw_dir.mkdir(parents=True)
        processed = base/'processed'
        processed.mkdir(parents=True, exist_ok=True)
        self.path = processed/f'{self.id}.csv'
        self.file = self.path.open('w', newline='', encoding='utf-8')
        self.writer = None
        self.count = 0
        self.metadata = {'synthetic': synthetic, 'protocol': 'legacy-unversioned', 'baud': 115200,
                         'clock_sync': False, 'firmware_final_temperature_c':40,
                         'deadline_available':False, 'sequential_baseline_available':False}
        self.write_metadata()

    def write_metadata(self):
        (self.raw_dir/'metadata.json').write_text(json.dumps(self.metadata, indent=2), encoding='utf-8')

    def append(self, packet, host_time, status, epoch):
        row = dict(host_receive_unix_s=host_time, epoch=epoch, sequence_status=status, **asdict(packet))
        if self.writer is None:
            self.writer = csv.DictWriter(self.file, fieldnames=list(row))
            self.writer.writeheader()
        self.writer.writerow(row)
        self.count += 1
        if self.count % 20 == 0:
            self.file.flush()

    def export(self, target):
        self.file.flush()
        if Path(target).resolve() != self.path.resolve():
            shutil.copyfile(self.path, target)

    def close(self):
        self.file.flush()
        self.file.close()
