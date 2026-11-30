from collections import deque
import csv
from pathlib import Path
import numpy as np
import pyqtgraph as pg
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox, QDoubleSpinBox, QCheckBox, QFileDialog


class VirtualScope(QWidget):
    def __init__(self):
        super().__init__()
        self.events = {1: deque(maxlen=4000), 2: deque(maxlen=4000)}
        self.running = True
        self.single = False
        self.triggered = False
        self.capture_end = None
        self.export_dir=Path.cwd()/'results'
        self.synthetic=False
        self.layout = QVBoxLayout(self)
        note = QLabel('Rekonstruksi pulsa aktivitas task dari timestamp firmware (bukan tegangan analog). Lebar pulsa = durasi eksekusi; sela antarevent tidak menyatakan idle terukur. Clock CH1/CH2 terpisah; TRACE2 start beresolusi 1 ms.')
        self.layout.addWidget(note)
        bar = QHBoxLayout()
        self.layout.addLayout(bar)
        self.task = QComboBox(); self.task.addItems(['ACQ', 'TX'])
        self.source = QComboBox(); self.source.addItems(['CH1', 'CH2'])
        self.edge = QComboBox(); self.edge.addItems(['Rising', 'Falling'])
        self.mode = QComboBox(); self.mode.addItems(['Auto', 'Normal'])
        self.timebase = QDoubleSpinBox(); self.timebase.setDecimals(6); self.timebase.setRange(.000001,100); self.timebase.setValue(.0005); self.timebase.setSuffix(' s/div')
        self.follow = QCheckBox('Auto-scroll'); self.follow.setChecked(True)
        for w in (QLabel('CH1'),self.task,QLabel('Trigger software'),self.source,self.edge,self.mode,self.timebase,self.follow): bar.addWidget(w)
        controls = QHBoxLayout(); self.layout.addLayout(controls)
        for name, fn in [('Run',self.run_scope),('Stop',self.stop_scope),('Single capture',self.arm),('Clear',self.clear),('Reset view',self.reset_view),('Save trace',self.save)]:
            b=QPushButton(name); b.clicked.connect(fn); controls.addWidget(b)
        self.plots={}; self.curves={}; self.cursors={}; self.labels={}; self.enabled={}
        for board, color in ((1,'#41c9ff'),(2,'#ffbb55')):
            check=QCheckBox(f'CH{board} — '+('FreeRTOS local clock' if board==1 else 'Zephyr local clock'))
            check.setChecked(True); self.enabled[board]=check; self.layout.addWidget(check)
            plot=pg.PlotWidget(); plot.showGrid(x=True,y=True,alpha=.25); plot.setLabel('bottom','Local device time',units='s'); plot.setLabel('left','Task active (0/1)'); plot.setYRange(-.1,1.2)
            plot.getAxis('bottom').enableAutoSIPrefix(False)
            plot.getViewBox().sigRangeChangedManually.connect(lambda _, follow=self.follow: follow.setChecked(False))
            self.layout.addWidget(plot); self.plots[board]=plot
            self.curves[board]=plot.plot(pen=pg.mkPen(color,width=2),connect='finite')
            a=pg.InfiniteLine(.0,movable=True,pen='#a8e6cf',label='A'); b=pg.InfiniteLine(.1,movable=True,pen='#ff8b94',label='B')
            plot.addItem(a,ignoreBounds=True); plot.addItem(b,ignoreBounds=True); self.cursors[board]=(a,b)
            label=QLabel('N/A'); self.layout.addWidget(label); self.labels[board]=label
            a.sigPositionChanged.connect(self.measure); b.sigPositionChanged.connect(self.measure)

    def run_scope(self): self.running=True; self.single=False; self.triggered=False; self.capture_end=None
    def stop_scope(self): self.running=False
    def arm(self): self.running=True; self.single=True; self.triggered=False; self.capture_end=None
    def clear(self):
        for e in self.events.values(): e.clear()
        for curve in self.curves.values(): curve.setData([],[])
        self.triggered=False
        self.measure()

    def add(self,p):
        if not self.running: return
        events=self.events[p.board]
        if events and p.start_s < events[-1].start_s and p.seq <= events[-1].seq:
            events.clear()
        if not events:
            a,b=self.cursors[p.board]; a.setValue(p.start_s); b.setValue(p.start_s+p.duration_s)
        events.append(p)
        wanted = int(self.source.currentText()[-1])
        if p.board==wanted and (wanted==2 or p.task==self.task.currentText()):
            if self.single and self.triggered:
                if p.start_s+p.duration_s >= self.capture_end: self.running=False
            elif self.single or self.mode.currentText()=='Normal':
                self.triggered=True
                t=p.start_s+(p.duration_s if self.edge.currentText()=='Falling' else 0)
                width=self.timebase.value()*10
                self.plots[wanted].setXRange(t-width*.2,t+width*.8,padding=0)
                if self.single: self.capture_end=t+width*.8

    def refresh(self):
        for board in (1,2):
            events=[e for e in self.events[board] if board==2 or e.task==self.task.currentText()]
            self.curves[board].setVisible(self.enabled[board].isChecked())
            x=[]; y=[]
            for e in events:
                # NaN gaps: no invented idle waveform between observed task events.
                x.extend([e.start_s,e.start_s,e.start_s+e.duration_s,e.start_s+e.duration_s,np.nan]); y.extend([0,1,1,0,np.nan])
            self.curves[board].setData(x,y)
            if events and self.running and self.follow.isChecked() and not self.single:
                end=events[-1].start_s+events[-1].duration_s
                self.plots[board].setXRange(end-self.timebase.value()*10,end,padding=0)
        self.measure()

    def measure(self):
        for board in self.labels:
            a,b=self.cursors[board]
            events=[e for e in self.events[board] if board==2 or e.task==self.task.currentText()]
            selected=min(events,key=lambda e:abs(e.start_s-a.value())) if events else None
            duration='N/A' if selected is None else f'{selected.duration_s*1e6:.3f} µs (seq {selected.seq})'
            self.labels[board].setText(f'Cursor Δt = {abs(b.value()-a.value()):.6f} s | Pulse / elapsed duration terdekat A: {duration} | events {len(events)}')

    def reset_view(self):
        for board,plot in self.plots.items():
            plot.enableAutoRange()
            events=list(self.events[board])
            if events:
                a,b=self.cursors[board]; a.setValue(events[-1].start_s); b.setValue(events[-1].start_s+events[-1].duration_s)

    def save(self):
        self.export_dir.mkdir(parents=True,exist_ok=True)
        path,_=QFileDialog.getSaveFileName(self,'Save trace',str(self.export_dir/'trace.csv'),'CSV (*.csv)')
        if path:
            try:
                with open(path,'w',newline='',encoding='utf-8') as f:
                    w=csv.writer(f); w.writerow(['board','task','seq','local_start_s','duration_s','clocks_synchronized','synthetic'])
                    for events in self.events.values():
                        for e in events: w.writerow([e.board,e.task,e.seq,e.start_s,e.duration_s,False,self.synthetic])
            except OSError as exc:
                self.labels[1].setText(f'Gagal menyimpan: {exc}')
