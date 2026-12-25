import pytest
from scripts.recorder import *
import eeg_core.session as core

def packet(p):
    return b'\xaa\xaa'+bytes([len(p)])+p+bytes([255-sum(p)%256])

def raw(n):
    return b'\x80\x02'+n.to_bytes(2,'big',signed=True)

@pytest.mark.parametrize('n',[-32768,-3,1,32767])
def test_split(n):
    p = Parser()
    data = packet(raw(n))
    assert not list(p.feed(data[:5]))
    assert list(p.feed(data[5:]))==[('raw',n)]

def test_rows():
    data = packet(b'\x55\x02\x02\x83\x02ab\x04\x05\x02\x00'+raw(-2))+packet(raw(8))
    assert list(Parser().feed(data))==[('quality',0),('raw',-2),('raw',8)]

@pytest.mark.parametrize('bad,key',[(packet(raw(4))[:-1]+b'c','checksum'),(b'\xaa\xaa\xff','length'),(packet(b'\x80\x02a'),'rows'),(packet(b'\x55'),'rows')])
def test_resync(bad,key):
    p = Parser()
    assert list(p.feed(bad+packet(raw(1))))==[('raw',1)]
    assert p.errors[key]

@pytest.mark.parametrize('q,t,s',[(None,None,'Unknown'),(0,3,'0'),(0,3.1,'Stale'),(200,1,'200')])
def test_quality(q,t,s):
    assert quality(q,t)==s

@pytest.mark.parametrize('subject,label',[('S02',1),('S01',0)])
def test_lock(subject,label):
    with pytest.raises(ValueError):
        validate(subject,1,label)

@pytest.fixture
def dest(tmp_path,monkeypatch):
    monkeypatch.setattr(core,'plot',lambda *args:None)
    return tmp_path

def test_phases(dest):
    a = Trial(1,1,1,'mock',Counter(),dest)
    for j in range(1024):
        t = a.start+j/512
        a.tick(t)
        if j==512:
            assert a.phase=='wait'
            a.change('stimulus',t)
        a.add(t,utc(),j%30,0,0)
    a.tick(a.start+2)
    assert a.phase=='done'
    m = a.finish(Counter(),9)
    assert m['status']=='PASS' and m['actual_sampling_rate']==512
    assert 'PASS' in review(next(dest.glob('*.json')))

def test_partial(dest,monkeypatch):
    key = uuid.uuid4()
    monkeypatch.setattr(uuid,'uuid4',lambda:key)
    a = Trial(4,1,1,'mock',Counter(),dest)
    a.add(a.start,utc(),-77,200,1)
    a.finish(Counter())
    with pytest.raises(FileExistsError):
        Trial(4,1,1,'mock',Counter(),dest)
    with a.path.open() as f:
        row = next(csv.DictReader(f))
        assert list(row)==FIELDS and row['raw_eeg']=='-77' and row['valid_signal']=='0'

def test_disconnect(dest):
    ready = threading.Event()
    class Mock:
        in_waiting = 1
        closed = False
        def read(self,n):
            ready.wait(2)
            if not self.in_waiting:
                raise serial.SerialException('removed')
            self.in_waiting = 0
            return packet(b'\x02\x00'+raw(42))*2048
        def close(self):
            self.closed = True
    r = Reader('mock',Mock())
    a = r.trial = Trial(1,30,60,'mock',r.parser.errors,dest)
    ready.set()
    while r.thread.is_alive():
        with r.lock:
            list(r.graph)
        time.sleep(.001)
    assert r.ser.closed and r.error=='removed' and r.q is None
    assert r.result['completion']=='disconnect'
    assert len(a.path.read_text().splitlines())==2049 and len(r.graph)==1536

def test_fail():
    m = report([2047]*512,256,{'pilot':1},{'pilot':1},Counter(pilot=512),Counter(checksum=1),1,True,0)
    assert m['status']=='FAIL'
    assert {'flatline','saturation','host gaps','checksum','label mismatch','valid fraction'}<=set(m['reasons'])

def test_plot(tmp_path,monkeypatch):
    monkeypatch.setattr(core,'ROOT',tmp_path)
    (tmp_path/'plots').mkdir()
    plot(list(range(64))*10,'test')
    assert (tmp_path/'plots/test.png').stat().st_size>1000


@pytest.mark.parametrize('good,expected',[(899,'FAIL'),(900,'WARNING'),(949,'WARNING'),(950,'PASS')])
def test_minimum(good,expected):
    m = report(list(range(20))*50,good,{'pilot':2},{'pilot':2},Counter(pilot=1000),Counter(),0,False,0)
    assert m['status']==expected

def test_pilot_warning(monkeypatch):
    x = list(range(24))*321
    x[500:585] = [300]*85
    m = report(x,7306,{'pilot':15.005},{'pilot':15},Counter(pilot=7704),Counter(),0,False,0)
    assert m['checks']['valid fraction'][0]==0.94834
    assert m['status']=='WARNING' and m['checks']['possible blink/EOG samples'][0]==85
    from types import SimpleNamespace
    r = Reader.__new__(Reader)
    r.lock,r.parser = threading.RLock(),Parser()
    r.trial = SimpleNamespace(clip=0,finish=lambda *args:m)
    r.stop()
    assert r.passed and r.pilot_warning
    monkeypatch.setitem(authorize.__globals__,'progress',lambda:{})
    assert not authorize(1,lambda msg:False,r.pilot_warning)
    answers = iter([True,True])
    assert authorize(1,lambda msg:next(answers),r.pilot_warning)
    monkeypatch.setattr(core,'Trial',lambda *args:'started')
    r.port,r.running,r.q = 'mock',True,0
    r.last = r.qt = clock()
    r.begin(1)
    assert r.trial=='started'

@pytest.mark.parametrize('clip',range(1,7))
def test_any_clip_first(monkeypatch,clip):
    monkeypatch.setitem(authorize.__globals__,'progress',lambda:{})
    assert authorize(clip,lambda msg: trial_id(clip) in msg)

def test_any_order_and_repeat(monkeypatch):
    done = {6:'first'}
    monkeypatch.setitem(authorize.__globals__,'progress',lambda:done)
    monkeypatch.setitem(authorize.__globals__,'review',lambda f:'checked '+f)
    prompts = []
    assert authorize(3,lambda msg:prompts.append(msg) or True)
    assert 'checked first' in prompts[0] and 'T06_negative' in prompts[0]
    done[3]='second'
    for i in (6,5,1,4,2):
        assert authorize(i,lambda msg:trial_id(i) in msg)
    with pytest.raises(ValueError):
        authorize(7,lambda msg:True)
