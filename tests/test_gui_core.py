import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from dataclasses import replace
import math
import time
import pytest
from PyQt6.QtWidgets import QApplication
from gui.protocol import parse_line, Framer, SequenceTracker, Packet
from gui.thermal_analysis import derivative, estimate
from gui.performance_analysis import statistics, sample_timing, latest_sample_period
from gui.serial_handler import SerialWorker


@pytest.mark.parametrize('line', ['DATA1,1,500,25000,500','DATA2,1,500,25000,-1000,-1,-1,500','TRACE,1,ACQ,1,100,180','TRACE,1,TX,1,180,300','TRACE2,PROC,1,500,20'])
def test_packets(line): assert parse_line(line).seq==1


@pytest.mark.parametrize('line',['DATA1,1,0,nan,500','DATA1,-1,0,0,500','DATA1,1,0,25000,100','DATA2,1,0,25000,1,-2,0,500','DATA2,1,0,25000,0,2147483648,0,500','TRACE,1,ACQ,1,200,100','TRACE,2,ACQ,1,1,2','TRACE2,TX,1,1,2','TRACE2,PROC,1,10,20,100','DATA1,1,0,0,500,extra'])
def test_invalid(line):
    with pytest.raises(ValueError): parse_line(line)


def test_units_and_sentinels():
    p=parse_line('DATA2,1,1000,25000,-1000,2000,4000,500')
    assert (p.time_s,p.temp_c,p.derivative,p.tau_s,p.rise_s,p.period_s)==(1,25,-1,2,4,.5)
    assert parse_line('DATA1,1,0,-1,250').temp_c is None
    assert parse_line('DATA2,1,0,25000,-1,-1,-1,500').derivative==-.001
    assert parse_line('TRACE2,PROC,1,12000,30').duration_s==.00003
    trace=parse_line('TRACE2,PROC,1,12000,30,250')
    assert trace.duration_s==.00003 and trace.period_s==.25


def test_fragment_multiple_overflow():
    f=Framer(32)
    assert f.feed(b'DATA1,1,')==[]
    assert f.feed(b'0,25000,500\r\nhello\n')==['DATA1,1,0,25000,500','hello']
    assert f.feed(b'x'*33+b'DATA1,2,0,0,500\nOK\n')==['OK']
    assert f.overflows==1 and len(f.buffer)==0


def test_sequence_gap_duplicate_reorder_reset():
    t=SequenceTracker(); assert t.update(0,0)=='ok'
    assert t.update(3,1.5)=='gap' and t.loss==2
    assert t.update(3,1.5)=='duplicate'
    assert t.update(2,1)=='reorder' and t.loss==1
    assert t.update(2,1)=='duplicate'
    assert t.update(0,0)=='reset' and t.resets==1


def test_derivative_and_timing():
    a=Packet('DATA1',1,0,0,25,.5); b=replace(a,seq=1,time_s=.5,temp_c=26,period_s=.25); c=replace(b,seq=2,time_s=.76)
    assert derivative(a,b)==2
    assert derivative(a,replace(b,seq=4)) is None
    assert derivative(a,replace(b,time_s=0)) is None
    actual,error=sample_timing([a,b,c]); assert actual==pytest.approx([.5,.26]); assert error==pytest.approx([0,.01])
    assert latest_sample_period([a,b,c])==pytest.approx(.26)
    assert latest_sample_period([a,replace(c,seq=4)]) is None
    assert latest_sample_period([a,replace(b,time_s=0)]) is None
    assert statistics([1,2,3])['std']==pytest.approx(math.sqrt(2/3))


@pytest.mark.parametrize('initial,final',[(25,40),(40,25)])
def test_thermal_heating_cooling(initial,final):
    data=[Packet('DATA1',1,i,i*.25,round((initial+(final-initial)*(1-math.exp(-i*.25/3)))*4)/4,.25) for i in range(100)]
    result=estimate(data,initial,final,0)
    assert result['tau']==pytest.approx(3,abs=.1)
    assert result['rise']==pytest.approx(3*math.log(9),abs=.3)
    assert estimate(data,None,final,0)['tau'] is None
    assert estimate(data[:3],initial,final,0)['tau'] is None
    assert estimate([data[0],data[-1]],initial,final,0)['tau'] is None


@pytest.fixture(scope='module')
def app():
    from gui.theme import apply_theme
    app=QApplication.instance() or QApplication([])
    apply_theme(app)
    return app


def test_dashboard_synthetic(app,tmp_path):
    from gui.dashboard import Dashboard
    w=Dashboard(demo=True); w.timer.stop(); w.show()
    for _ in range(100): w.demo_tick()
    w.refresh()
    assert w.thermal_follow.isChecked() and w.performance_follow.isChecked()
    assert w.scope.follow.isChecked() and w.scope.timebase.value()==pytest.approx(.0005)
    assert w.temp_plot.getViewBox().viewRange()[0][1]==pytest.approx(24.75)
    w.temp_plot.getViewBox().sigRangeChangedManually.emit([True,False])
    assert not w.thermal_follow.isChecked()
    w.thermal_follow.setChecked(True)
    w.refresh(); assert 'Manual Δt: N/A' in w.analysis_label.text()
    for key,value in [('initial','25'),('final','40'),('onset','2')]: w.inputs[key].setText(value)
    w.confirm.setChecked(True); w.refresh(); w.refresh_performance()
    w.perf_period.setCurrentIndex(1); w.refresh_performance()
    assert w.jitter.getViewBox().viewRange()[0][1]>=200
    assert w.matched==100 and w.invalid==0
    assert w.tabs.count()==3
    w.set_pause(True); before=w.log.count; w.demo_tick(); assert w.log.count>before
    w.markers[0].setValue(2); w.markers[1].setValue(5); w.refresh(); assert '3 s' in w.analysis_label.text()
    w.reset_manual_markers(); w.refresh(); assert 'Manual Δt: N/A' in w.analysis_label.text()
    w.scope.arm()
    for _ in range(6): w.demo_tick()
    assert not w.scope.running
    w.scope.refresh(); assert len(w.scope.events[1])>0
    out=tmp_path/'export.csv'; w.log.export(out); assert 'DATA2' in out.read_text()
    app.processEvents()
    for index in range(3):
        w.tabs.setCurrentIndex(index); app.processEvents()
        assert w.grab().save(str(w.log.raw_dir/f'gui_tab{index+1}.png'))
    w.close()


def test_serial_disconnect_reconnect(app,tmp_path):
    import serial
    class FakeSerial:
        attempts=0
        def __init__(self,**kwargs): self.in_waiting=24; self.reads=0
        def open(self): FakeSerial.attempts+=1
        def read(self,size):
            self.reads+=1
            if self.reads==1: return b'DATA1,1,500,25000,500\n'
            raise serial.SerialException('synthetic unplug')
        def close(self): pass
    workers=[SerialWorker(b,'TEST',tmp_path/f'{b}.raw',FakeSerial) for b in (1,2)]
    for w in workers: w.start()
    deadline=time.monotonic()+3
    while time.monotonic()<deadline and FakeSerial.attempts<4:
        app.processEvents(); time.sleep(.01)
    for w in workers: w.stop(); assert w.wait(1000); assert w.queue.qsize()>=2
    assert FakeSerial.attempts>=4


def test_save_shortcut_and_reset(app,tmp_path,monkeypatch):
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QFileDialog
    from gui.dashboard import Dashboard
    w=Dashboard(demo=True); w.timer.stop(); w.show(); w.activateWindow(); app.processEvents()
    for _ in range(5): w.demo_tick()
    target=tmp_path/'shortcut.csv'
    monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**kw:(str(target),'CSV (*.csv)'))
    QTest.keyClick(w,Qt.Key.Key_S,Qt.KeyboardModifier.ControlModifier); app.processEvents()
    assert target.exists() and 'DATA1' in target.read_text()
    old_path=w.log.path; w.reset_session()
    assert old_path.exists() and not w.samples[1] and w.log.path!=old_path
    w.close()


def test_bounded_history():
    tracker=SequenceTracker()
    for i in range(5000): tracker.update(i,i*.25)
    assert len(tracker.seen)<=2049
    f=Framer(); f.feed(b'x'*100000); assert len(f.buffer)==0


def test_thermal_noise():
    import numpy as np
    rng=np.random.default_rng(11)
    data=[Packet('DATA1',1,i,i*.25,25+15*(1-math.exp(-i*.25/3))+rng.normal(0,.04),.25) for i in range(100)]
    assert estimate(data,25,40,0)['tau']==pytest.approx(3,abs=.15)
