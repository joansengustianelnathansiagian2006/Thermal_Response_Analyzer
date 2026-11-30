from collections import deque, OrderedDict
from dataclasses import replace
from queue import Empty
import csv
import math
import time
import numpy as np
import pyqtgraph as pg
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QShortcut, QKeySequence
from PyQt6.QtWidgets import (QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QPushButton,QComboBox,
                            QTabWidget,QLineEdit,QCheckBox,QFileDialog,QTableWidget,QTableWidgetItem,QHeaderView,QDoubleSpinBox)
from .protocol import parse_line, SequenceTracker
from .serial_handler import SerialWorker, available_ports
from .thermal_analysis import derivative, estimate
from .performance_analysis import statistics, sample_timing, latest_sample_period
from .virtual_scope import VirtualScope
from .logger import SessionLog, ROOT


def fmt(value, unit=''):
    return 'N/A' if value is None or not math.isfinite(value) else f'{value:.4g} {unit}'.strip()


class Dashboard(QMainWindow):
    def __init__(self, demo=False):
        super().__init__()
        self.setWindowTitle('Thermal Response Analyzer | Kelompok 3 · Topik 11')
        self.resize(1280,800)
        self.demo=demo; self.log=SessionLog(demo); self.workers={}; self.paused=False
        self.samples={1:deque(maxlen=6000),2:deque(maxlen=6000)}
        self.traces=deque(maxlen=12000); self.trackers={1:SequenceTracker(),2:SequenceTracker()}
        self.pairs=OrderedDict(); self.matched=0; self.invalid=0; self.epochs={1:0,2:0}; self.last_host={}; self.connection_states={}
        self.demo_index=0; self.started=time.monotonic(); self.heartbeat=0
        self.marker_guard=False; self.marker_moved=[False,False]; self.marker_anchor=None
        self.central=QWidget(); self.setCentralWidget(self.central); layout=QVBoxLayout(self.central)
        title=QLabel('THERMAL RESPONSE  /  DUAL ESP32'); title.setStyleSheet('font-size:20px;font-weight:600;padding:6px;'); layout.addWidget(title)
        self.banner=QLabel('SYNTHETIC DEMO — bukan data eksperimen' if demo else 'LIVE — sumber perangkat fisik | status koneksi per-board di bawah')
        self.banner.setStyleSheet('color:#ffbb55;'); layout.addWidget(self.banner)
        ports=QHBoxLayout(); layout.addLayout(ports); self.ports={}; self.states={}
        for board,default in ((1,'COM15'),(2,'COM16')):
            ports.addWidget(QLabel(f'ESP32 #{board}'))
            box=QComboBox(); box.setEditable(True); box.addItem(default); self.ports[board]=box; ports.addWidget(box)
            button=QPushButton('Connect'); button.clicked.connect(lambda _,b=board:self.connect_board(b)); ports.addWidget(button)
            button=QPushButton('Disconnect'); button.clicked.connect(lambda _,b=board:self.disconnect_board(b)); ports.addWidget(button)
            self.states[board]=QLabel('Offline'); ports.addWidget(self.states[board])
        button=QPushButton('Scan ports'); button.clicked.connect(self.scan_ports); ports.addWidget(button)
        self.tabs=QTabWidget(); layout.addWidget(self.tabs,1)
        self.build_thermal(); self.scope=VirtualScope(); self.tabs.addTab(self.scope,'Virtual Oscilloscope'); self.build_performance()
        self.scope.export_dir=ROOT/'data'/'synthetic'/'results' if demo else ROOT/'results'
        self.scope.synthetic=demo
        QShortcut(QKeySequence('Ctrl+S'),self,activated=self.save)
        self.timer=QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(100)
        self.scan_ports(); self.refresh()

    def button(self,layout,title,fn):
        b=QPushButton(title); b.clicked.connect(fn); layout.addWidget(b); return b

    def build_thermal(self):
        tab=QWidget(); layout=QVBoxLayout(tab); self.tabs.addTab(tab,'Thermal Response')
        controls=QHBoxLayout(); layout.addLayout(controls)
        self.button(controls,'Start / resume',lambda:self.set_pause(False)); self.button(controls,'Pause plot',lambda:self.set_pause(True))
        self.button(controls,'Reset session',self.reset_session); self.button(controls,'Save CSV · Ctrl+S',self.save); self.button(controls,'Reset view',self.reset_view); self.button(controls,'Reset markers',self.reset_manual_markers)
        self.thermal_follow=QCheckBox('Auto-scroll'); self.thermal_follow.setChecked(True); controls.addWidget(self.thermal_follow)
        self.thermal_window=QDoubleSpinBox(); self.thermal_window.setRange(1,3600); self.thermal_window.setValue(30); self.thermal_window.setSuffix(' s window'); controls.addWidget(self.thermal_window)
        self.button(controls,'Export PNG',self.save_png)
        self.source=QComboBox(); self.source.addItems(['ESP32 #1','ESP32 #2']); controls.addWidget(self.source)
        self.cards=QLabel(); self.cards.setWordWrap(True); self.cards.setStyleSheet('font-size:14px;padding:8px;background:#202c3b;'); layout.addWidget(self.cards)
        self.temp_plot=pg.PlotWidget(); self.temp_plot.addLegend(); self.temp_plot.setLabel('left','Temperature',units='°C'); self.temp_plot.setLabel('bottom','ESP32 #1 sample time',units='s')
        self.temp_curve=self.temp_plot.plot(pen=pg.mkPen('#41c9ff',width=2),name='Temperature',connect='finite'); layout.addWidget(self.temp_plot,3)
        self.rate_plot=pg.PlotWidget(); self.rate_plot.addLegend(); self.rate_plot.setLabel('left','dT/dt',units='°C/s'); self.rate_plot.setLabel('bottom','ESP32 #1 sample time',units='s'); self.rate_plot.setXLink(self.temp_plot)
        self.rate_curve=self.rate_plot.plot(pen='#ffbb55',name='Python',connect='finite'); self.device_rate=self.rate_plot.plot(pen='#c4a1ff',name='ESP32 #2',connect='finite'); layout.addWidget(self.rate_plot,2)
        for plot in (self.temp_plot,self.rate_plot): plot.showGrid(x=True,y=True,alpha=.2)
        for plot in (self.temp_plot,self.rate_plot):
            plot.getViewBox().sigRangeChangedManually.connect(lambda _, box=self.thermal_follow: box.setChecked(False))
        self.threshold=pg.InfiniteLine(angle=0,pen='#c4a1ff',label='63.2%'); self.temp_plot.addItem(self.threshold,ignoreBounds=True); self.threshold.hide()
        self.auto_markers={}
        for key in ('t10','t63','t90'):
            marker=pg.InfiniteLine(pen=pg.mkPen('#889bb6',style=Qt.PenStyle.DashLine),label=key+' auto')
            self.temp_plot.addItem(marker,ignoreBounds=True); marker.hide(); self.auto_markers[key]=marker
        self.markers=[pg.InfiniteLine(i,movable=True,pen=c,label=n) for i,c,n in ((0,'#7ed9ad','t10 manual'),(1,'#ff8b94','t90 manual'))]
        for i,marker in enumerate(self.markers):
            self.temp_plot.addItem(marker,ignoreBounds=True); marker.hide()
            marker.sigPositionChanged.connect(lambda _, index=i: self.manual_marker_changed(index))
        fields=QHBoxLayout(); layout.addLayout(fields); self.inputs={}
        for key,label in [('initial','T0 (°C)'),('final','Tf (°C)'),('onset','Onset t0 (s)')]:
            fields.addWidget(QLabel(label)); edit=QLineEdit(); edit.setPlaceholderText('Belum ditentukan'); self.inputs[key]=edit; fields.addWidget(edit)
        self.confirm=QCheckBox('Baseline, Tf dan onset terverifikasi'); fields.addWidget(self.confirm)
        self.analysis_label=QLabel(); self.analysis_label.setWordWrap(True); layout.addWidget(self.analysis_label)
        self.firmware_label=QLabel('ESP32 #2: N/A'); self.firmware_label.setWordWrap(True); layout.addWidget(self.firmware_label)

    def build_performance(self):
        tab=QWidget(); layout=QVBoxLayout(tab); self.tabs.addTab(tab,'RTS Performance Analysis')
        bar=QHBoxLayout(); layout.addLayout(bar)
        self.perf_task=QComboBox(); self.perf_task.addItems(['ACQ','TX','PROC']); bar.addWidget(QLabel('Task')); bar.addWidget(self.perf_task)
        self.perf_period=QComboBox(); self.perf_period.addItems(['500 ms','250 ms']); bar.addWidget(QLabel('Periode target')); bar.addWidget(self.perf_period)
        self.button(bar,'Export analysis CSV',self.save_analysis)
        self.performance_follow=QCheckBox('Auto-scroll timing'); self.performance_follow.setChecked(True); bar.addWidget(self.performance_follow)
        label=QLabel('Statistik buffer sesi aktif. Jitter = actual period − target periode sampel sebelumnya.\nDeadline miss: N/A (release/deadline tidak dikirim). Latency lintas board: N/A (clock tidak sinkron). Sequential baseline: N/A (belum tersedia).')
        label.setWordWrap(True); layout.addWidget(label)
        self.table=QTableWidget(0,4); self.table.setHorizontalHeaderLabels(['Metrik','RTS','Sequential baseline','Satuan']); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); layout.addWidget(self.table)
        self.table.setMinimumHeight(230); layout.setStretchFactor(self.table,3)
        self.hist=pg.PlotWidget(); self.hist.setLabel('bottom','Execution elapsed time',units='s'); self.hist.setLabel('left','Count'); self.hist_curve=self.hist.plot(pen='#41c9ff',stepMode='center',fillLevel=0,brush=(65,201,255,65)); layout.addWidget(self.hist)
        self.jitter=pg.PlotWidget(); self.jitter.setLabel('bottom','Interval index'); self.jitter.setLabel('left','Period error',units='s'); self.jitter_curve=self.jitter.plot(pen='#ffbb55'); layout.addWidget(self.jitter)
        self.jitter.getViewBox().sigRangeChangedManually.connect(lambda _: self.performance_follow.setChecked(False))
        self.hist.getViewBox().sigRangeChangedManually.connect(lambda _: self.performance_follow.setChecked(False))
        layout.setStretchFactor(self.hist,2); layout.setStretchFactor(self.jitter,2)

    def scan_ports(self):
        ports=available_ports()
        for box in self.ports.values():
            current=box.currentText(); box.clear()
            for name,description in ports: box.addItem(name); box.setItemData(box.count()-1,description,256)
            box.setCurrentText(current)

    def status(self,board,message):
        self.connection_states[board]=message
        self.states[board].setText(message if len(message)<26 else message[:23]+'…'); self.states[board].setToolTip(message)
        self.statusBar().showMessage(message)

    def connect_board(self,board):
        if self.demo:
            self.statusBar().showMessage('Demo sintetis: jalankan tanpa --demo untuk koneksi hardware.'); return
        port=self.ports[board].currentText().strip()
        if any(b!=board and w.port==port for b,w in self.workers.items()):
            self.statusBar().showMessage('Dua board harus memakai port berbeda'); return
        self.disconnect_board(board)
        self.pairs.clear()
        worker=SerialWorker(board,port,self.log.raw_dir/f'board{board}.serial')
        worker.status.connect(self.status); self.workers[board]=worker; worker.start()
        self.log.metadata[f'port{board}']=port; self.log.write_metadata()

    def disconnect_board(self,board):
        worker=self.workers.pop(board,None)
        if worker:
            worker.stop(); worker.wait(3500)
            while not worker.queue.empty():
                host,line=worker.queue.get_nowait(); self.ingest(board,line,host)
        self.status(board,'Offline')

    def ingest(self,board,line,host=None):
        host=time.time() if host is None else host
        try:
            p=parse_line(line)
            if p is None:
                if line.startswith('ERROR'): self.status(board,line)
                if line.startswith('ESP32 '):
                    self.pairs.clear(); self.samples[board].clear(); self.epochs[board]+=1
                    self.trackers[board]=SequenceTracker(); self.scope.events[board].clear()
                    self.traces=deque((p for p in self.traces if p.board!=board),maxlen=12000)
                    self.confirm.setChecked(False)
                return
            if p.board!=board: raise ValueError('Identitas board tidak sesuai port')
        except ValueError as exc:
            self.invalid+=1; self.statusBar().showMessage(f'Paket ditolak: {exc}'); return
        self.last_host[board]=time.monotonic()
        status='trace'
        if p.kind.startswith('DATA'):
            tracker=self.trackers[board]; status=tracker.update(p.seq,p.time_s)
            if status=='reset':
                self.epochs[board]+=1; self.samples[board].clear(); self.pairs.clear(); self.confirm.setChecked(False)
                self.traces=deque((p for p in self.traces if p.board!=board),maxlen=12000)
                self.scope.events[board].clear()
            if status not in ('duplicate','reorder'):
                if not self.samples[board] and board==self.source.currentIndex()+1:
                    self.reset_manual_markers(p.time_s)
                self.samples[board].append(p)
                # DATA2 carries the source clock. Match both sequence and original sample timestamp.
                key=(p.seq,p.time_s)
                pair=self.pairs.setdefault(key,{})
                pair[board]=p
                if len(pair)==2:
                    if pair[1].temp_c==pair[2].temp_c and pair[1].period_s==pair[2].period_s: self.matched+=1
                    self.pairs.pop(key)
                while len(self.pairs)>2048: self.pairs.popitem(last=False)
        else:
            last=next((e for e in reversed(self.traces) if e.board==board and e.task==p.task),None)
            if last and p.start_s<last.start_s:
                self.traces=deque((e for e in self.traces if e.board!=board),maxlen=12000)
                self.scope.events[board].clear()
            self.traces.append(p); self.scope.add(p)
        self.log.append(p,host,status,self.epochs[board])

    def set_pause(self,paused): self.paused=paused

    def reset_session(self):
        active={b:w.port for b,w in self.workers.items()}
        for b in list(self.workers): self.disconnect_board(b)
        self.log.close(); self.log=SessionLog(self.demo)
        for buffer in self.samples.values(): buffer.clear()
        self.traces.clear(); self.scope.clear(); self.pairs.clear(); self.matched=0; self.invalid=0
        self.trackers={1:SequenceTracker(),2:SequenceTracker()}; self.epochs={1:0,2:0}; self.started=time.monotonic(); self.demo_index=0
        self.confirm.setChecked(False)
        self.reset_manual_markers()
        for edit in self.inputs.values(): edit.clear()
        for b,port in active.items(): self.ports[b].setCurrentText(port); self.connect_board(b)
        self.refresh()

    def demo_tick(self):
        i=self.demo_index; self.demo_index+=1; t=i*.25
        temp=25 if t<2 else 25+15*(1-math.exp(-(t-2)/3))
        mc=round(temp*4)*250; us=int(t*1e6)
        lines=[(1,f'TRACE,1,ACQ,{i},{us},{us+800}'),(1,f'TRACE,1,TX,{i},{us+1000},{us+3500}'),(1,f'DATA1,{i},{int(t*1000)},{mc},250'),
               (2,f'DATA2,{i},{int(t*1000)},{mc},0,-1,-1,250'),(2,f'TRACE2,PROC,{i},{int(t*1000)+12000},35')]
        for board,line in lines:
            with (self.log.raw_dir/f'board{board}.serial').open('a',encoding='ascii') as f: f.write(line+'\n')
            self.ingest(board,line)

    def tick(self):
        self.heartbeat+=1
        if self.demo: self.demo_tick()
        for board,worker in list(self.workers.items()):
            for _ in range(400):
                try: host,line=worker.queue.get_nowait()
                except Empty: break
                self.ingest(board,line,host)
        if self.heartbeat%3==0:
            if not self.paused: self.refresh()
            self.scope.refresh()
            self.refresh_performance()
        for board in self.workers:
            last=self.last_host.get(board)
            if last is not None and time.monotonic()-last>3:
                self.states[board].setText('Tidak ada telemetry >3 s')
            elif last is not None:
                self.states[board].setText('Telemetry aktif')

    def parameters(self):
        try:
            values=[float(self.inputs[k].text()) for k in ('initial','final','onset')]
            return values if all(math.isfinite(v) for v in values) and self.confirm.isChecked() else (None,None,None)
        except ValueError: return (None,None,None)

    def refresh(self):
        board=self.source.currentIndex()+1; samples=list(self.samples[board])
        times=[]; temps=[]; rates=[]
        previous=None
        for p in samples:
            if previous and (p.seq!=previous.seq+1 or p.time_s<=previous.time_s):
                times.append(np.nan); temps.append(np.nan); rates.append(np.nan)
            times.append(p.time_s); temps.append(np.nan if p.temp_c is None else p.temp_c)
            rate=derivative(previous,p); rates.append(np.nan if rate is None else rate); previous=p
        self.temp_curve.setData(times,temps); self.rate_curve.setData(times,rates)
        if samples and self.thermal_follow.isChecked() and not self.paused:
            end=samples[-1].time_s; start=max(0,end-self.thermal_window.value())
            self.temp_plot.setXRange(start,end if end>start else start+self.thermal_window.value(),padding=0)
        data2=list(self.samples[2]); self.device_rate.setData([p.time_s for p in data2],[np.nan if p.derivative is None else p.derivative for p in data2])
        valid=[p.temp_c for p in samples if p.temp_c is not None]; last=samples[-1] if samples else None
        stats=statistics(valid)
        actual_period = latest_sample_period(samples)
        frequency = 1 / actual_period if actual_period else None
        self.cards.setText(f'Actual: {fmt(last.temp_c if last else None,"°C")}   |   Min: {fmt(stats["min"],"°C")}   Max: {fmt(stats["max"],"°C")}   Mean: {fmt(stats["mean"],"°C")}\n'
                           f'Target period: {fmt(last.period_s if last else None,"s")}   |   Measured Δt: {fmt(actual_period,"s")}   Frequency: {fmt(frequency,"Hz")}   |   '+('Fast Sampling' if last and last.period_s==.25 else 'Normal Sampling' if last else 'N/A')+f'   |   seq {last.seq if last else "N/A"}   |   matched {self.matched}')
        initial,final,onset=self.parameters(); result=estimate(samples,initial,final,onset)
        for key,marker in self.auto_markers.items():
            marker.setVisible(result[key] is not None)
            if result[key] is not None: marker.setValue(result[key])
        self.threshold.setVisible(initial is not None)
        if initial is not None: self.threshold.setValue(initial+(1-math.exp(-1))*(final-initial))
        manual_delta=abs(self.markers[1].value()-self.markers[0].value()) if all(self.marker_moved) else None
        self.analysis_label.setText(f'Python τ: {fmt(result["tau"],"s")}   Rise 10–90%: {fmt(result["rise"],"s")}   |   Manual Δt: {fmt(manual_delta,"s")}\nT0/Tf/onset harus diverifikasi; crossing tidak diinterpolasi melewati gap.')
        p=data2[-1] if data2 else None
        self.firmware_label.setText(f'ESP32 #2 estimasi belum tervalidasi — Tf firmware tetap 40 °C; onset otomatis: τ {fmt(p.tau_s if p else None,"s")}, rise {fmt(p.rise_s if p else None,"s")}.')

    def refresh_performance(self):
        task=self.perf_task.currentText(); board=2 if task=='PROC' else 1; target=.5 if self.perf_period.currentIndex()==0 else .25
        samples=list(self.samples[board]); by_seq={p.seq:p for p in samples}
        events=[p for p in self.traces if p.task==task and p.seq in by_seq and by_seq[p.seq].period_s==target]
        actual,jitter=sample_timing(samples,target)
        durations=[p.duration_s for p in events]
        rows=[]
        for name,values in [('Elapsed execution',durations),('Actual sampling period',actual),('Sampling jitter',jitter)]:
            for stat,value in statistics(values).items(): rows.append((name+' '+stat,fmt(value),'N/A','count' if stat=='n' else 's'))
        tracker=self.trackers[board]
        expected=tracker.received+tracker.loss
        rows.append(('Observed packet loss ratio',fmt(100*tracker.loss/expected if expected else None),'N/A','%'))
        rows.append(('Maximum absolute jitter',fmt(max(map(abs,jitter)) if jitter else None),'N/A','s'))
        elapsed=time.monotonic()-self.started
        rows.extend([('Packet loss (observed gaps)',str(tracker.loss),'N/A','packet'),('Duplicate',str(tracker.duplicates),'N/A','packet'),('Reordered',str(tracker.reordered),'N/A','packet'),('Sequence resets inferred',str(tracker.resets),'N/A','count'),('Packet throughput host',fmt(tracker.received/elapsed if elapsed else None),'N/A','packet/s'),('Malformed packets',str(self.invalid),'N/A','packet'),('UI queue drops',str(sum(w.dropped for w in self.workers.values())),'N/A','line'),('Deadline miss','N/A','N/A','release/deadline unavailable'),('Inter-board latency','N/A','N/A','clocks unsynchronized')])
        self.analysis_rows=rows; self.table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,value in enumerate(row): self.table.setItem(i,j,QTableWidgetItem(value))
        if durations:
            lo,hi=min(durations),max(durations)
            padding=max((hi-lo)*.05,1e-6)
            counts,edges=np.histogram(durations,bins=min(30,max(1,len(durations)//5)),range=(max(0,lo-padding),hi+padding)); self.hist_curve.setData(edges,counts)
        else: self.hist_curve.clear()
        self.jitter_curve.setData(list(range(len(jitter))),jitter)
        if self.performance_follow.isChecked():
            self.hist.enableAutoRange()
            if jitter:
                self.jitter.setXRange(max(0,len(jitter)-200),max(200,len(jitter)),padding=0)
                self.jitter.enableAutoRange(axis=pg.ViewBox.YAxis)

    def reset_view(self):
        self.temp_plot.enableAutoRange(); self.rate_plot.enableAutoRange()

    def reset_manual_markers(self, origin=None):
        if origin is None:
            samples=list(self.samples[self.source.currentIndex()+1])
            origin=samples[0].time_s if samples else None
        self.marker_guard=True
        self.marker_moved=[False,False]
        self.marker_anchor=origin
        if origin is None:
            for marker in self.markers: marker.hide()
        else:
            self.markers[0].setValue(origin); self.markers[0].show()
            self.markers[1].setValue(origin); self.markers[1].hide()
        self.marker_guard=False
        self.refresh()

    def manual_marker_changed(self,index):
        if self.marker_guard: return
        self.marker_moved[index]=True
        if index==0 and not self.markers[1].isVisible():
            self.marker_anchor=self.markers[0].value()
            self.marker_guard=True; self.markers[1].setValue(self.marker_anchor); self.marker_guard=False
            self.markers[1].show()
        self.refresh()

    def save(self):
        path,_=QFileDialog.getSaveFileName(self,'Save processed CSV',str(self.log.path),'CSV (*.csv)')
        if path:
            try:
                self.log.metadata['thermal_parameters']=dict(zip(('T0_c','Tf_c','onset_s'),self.parameters())); self.log.write_metadata()
                self.log.metadata['python_estimate']=estimate(self.samples[self.source.currentIndex()+1],*self.parameters())
                self.log.metadata['manual_markers_s']=[m.value() for m in self.markers] if all(self.marker_moved) else None
                self.log.write_metadata()
                self.log.export(path); self.statusBar().showMessage(f'Tersimpan: {path}')
            except OSError as exc: self.statusBar().showMessage(f'Simpan gagal: {exc}')

    def save_analysis(self):
        folder=ROOT/'data'/'synthetic'/'results' if self.demo else ROOT/'results'; folder.mkdir(parents=True,exist_ok=True)
        path,_=QFileDialog.getSaveFileName(self,'Export analysis',str(folder/f'{self.log.id}_analysis.csv'),'CSV (*.csv)')
        if path:
            try:
                self.refresh_performance()
                with open(path,'w',newline='',encoding='utf-8') as f:
                    w=csv.writer(f); w.writerow(['metric','RTS','sequential','unit']); w.writerows(self.analysis_rows)
            except OSError as exc: self.statusBar().showMessage(str(exc))

    def save_png(self):
        from pyqtgraph.exporters import ImageExporter
        path,_=QFileDialog.getSaveFileName(self,'Export temperature plot','','PNG (*.png)')
        if path:
            try: ImageExporter(self.temp_plot.plotItem).export(path)
            except Exception as exc: self.statusBar().showMessage(str(exc))

    def closeEvent(self,event):
        self.timer.stop()
        for board in list(self.workers): self.disconnect_board(board)
        self.log.close(); event.accept()
