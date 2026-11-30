"""Actual two-port GUI event-loop test; no firmware writes or synthetic samples."""
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import time
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer
from gui.dashboard import Dashboard
from gui.logger import ROOT
from gui.theme import apply_theme

app=QApplication([])
apply_theme(app)
w=Dashboard(); w.show()
status_history=[]
original_status=w.status
def status(board,message):
    status_history.append({'board':board,'message':message})
    original_status(board,message)
w.status=status
w.connect_board(1); w.connect_board(2)
intervals=[]; last=time.monotonic()
def heartbeat():
    global last
    now=time.monotonic(); intervals.append(now-last); last=now
timer=QTimer(); timer.timeout.connect(heartbeat); timer.start(50)
def finish():
    for b in (1,2): w.disconnect_board(b)
    report={'duration_s':time.monotonic()-w.started,'session_id':w.log.id,'synthetic':False,
            'data_packets':{str(b):len(w.samples[b]) for b in (1,2)},'trace_packets':len(w.traces),
            'matched':w.matched,'invalid':w.invalid,'heartbeat_count':len(intervals),
            'max_heartbeat_interval_s':max(intervals,default=None),
            'loss':{str(b):w.trackers[b].loss for b in (1,2)},'status':w.connection_states,
            'status_history':status_history,
            'temperature_c':{str(b):w.samples[b][-1].temp_c if w.samples[b] else None for b in (1,2)}}
    for i in range(3):
        w.tabs.setCurrentIndex(i); w.refresh(); w.scope.refresh(); w.refresh_performance(); app.processEvents()
        w.grab().save(str(ROOT/'results'/f'gui_live_tab{i+1}.png'))
    (ROOT/'results'/'gui_live_validation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True); w.close(); app.quit()
QTimer.singleShot(15000,lambda:w.set_pause(True))
QTimer.singleShot(18000,lambda:w.set_pause(False))
QTimer.singleShot(22000,lambda:w.disconnect_board(2))
QTimer.singleShot(24000,lambda:w.connect_board(2))
QTimer.singleShot(35000,finish)
app.exec()
