import csv, json, os, time, threading, uuid
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter, deque
import numpy as np
import serial
from .protocol import Parser

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'dataset/raw/S01'
C = json.loads((ROOT/'config.yaml').read_text())
CLIPS = (1,2,3,4,5,6)
FIELDS = 'timestamp subject_id trial_id poor_signal raw_eeg phase label sample_index segment_id phase_elapsed_sec quality_age_sec valid_signal monotonic_elapsed_sec'.split()
clock = time.monotonic

def utc():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')

def trial_id(i):
    return f"T{i:02}_{'positive' if i<=3 else 'negative'}"

def validate(subject, i, label):
    if subject != 'S01' or i not in CLIPS or label != int(i<=3):
        raise ValueError('S01 only / invalid clip or label')

def quality(q, age):
    return 'Unknown' if q is None else 'Stale' if age>C['stale'] else str(q)

def report(raw, good, durations, plan, counts, errors, gaps, mismatch, baseline):
    x = np.asarray(raw, dtype=float)
    n = len(x)
    rate = n/max(sum(durations.values()),1e-9)
    coverage = good/max(n,1)
    lo,hi = C['rate']
    rates = {p: counts[p]/max(durations.get(p,0),1e-9) for p in plan}
    flat = bool(n and np.diff(np.r_[-1,np.flatnonzero(np.diff(x)),n-1]).max()>=256)
    ref = x[:baseline] if baseline else x
    blink = muscle = 0
    if n:
        center = np.median(ref)
        sigma = max(1,1.4826*np.median(abs(ref-center)))
        blink = int(np.sum(abs(x-center)>6*sigma))
        muscle = int(np.sum(abs(np.diff(x))>6*sigma))
    checks = {
        'rate Hz': (round(rate,3), all(lo<=r<=hi for r in [rate,*rates.values()])),
        'valid fraction': (round(coverage,5), coverage>=C['coverage']),
        'coverage target': (f"{C['target']:.0%}", coverage>=C['target']),
        'checksum': (errors['checksum'], not errors['checksum']),
        'length/row errors': (errors['length']+errors['rows'], not sum(errors[k] for k in ('length','rows'))),
        'host gaps': (gaps, gaps==0),
        'flatline': (flat, not flat),
        'saturation': (int(np.sum(abs(x)>=2047)), not np.any(abs(x)>=2047)),
        'possible blink/EOG samples': (blink, blink==0),
        'possible EMG jumps': (muscle, muscle==0),
        'samples': (dict(counts), all(lo*s<=counts[p]<=hi*s for p,s in plan.items())),
        'seconds': ({p:round(s,3) for p,s in durations.items()}, all(abs(durations.get(p,0)-s)<=.1 for p,s in plan.items())),
        'label mismatch': (mismatch, mismatch is False)}
    reasons = [k for k,(_,ok) in checks.items() if not ok]
    fail = any(k for k in reasons if not k.startswith('possible') and k!='coverage target')
    return dict(status='FAIL' if fail else 'WARNING' if reasons else 'PASS',
                reasons=reasons, checks=checks, phase_rates=rates, actual_sampling_rate=rate,
                invalid_fraction=1-coverage, samples=n, parser_errors={k:errors[k] for k in ('checksum','length','rows')})

def plot(raw, name):
    from matplotlib.figure import Figure
    fig = Figure(figsize=(10,5),layout='tight')
    a,b = fig.subplots(2)
    a.plot(np.arange(len(raw))/512,raw,lw=.45)
    a.set(xlabel='Sample index / 512 (s)',ylabel='Raw counts')
    if len(raw)>=8:
        size = min(1024,len(raw))
        b.psd(raw,Fs=512,NFFT=size,noverlap=size//2)
    b.set_xlim(0,100)
    with (ROOT/'plots'/f'{name}.png').open('xb') as f:
        fig.savefig(f,format='png')

class Trial:
    def __init__(self, clip, base, stim, port, errors, folder=DATA):
        self.clip = clip
        self.plan = {'baseline':base,'stimulus':stim} if clip else {'pilot':C['pilot']}
        if any(not 0<s<=7200 for s in self.plan.values()):
            raise ValueError('Duration 1–7200 s')
        self.id = trial_id(clip) if clip else 'pilot'
        self.name = self.id+'_'+uuid.uuid4().hex
        self.path = folder/(self.name+'.partial.csv')
        self.file = None
        if clip:
            if any(folder.glob(self.name+'.*')):
                raise FileExistsError(self.name)
            validate('S01',clip,int(clip<=3))
            self.file = self.path.open('x',newline='',encoding='utf8')
            self.writer = csv.writer(self.file)
            self.writer.writerow(FIELDS)
            self.file.flush()
        self.port = port
        self.errors = errors.copy()
        self.raw, self.counts, self.good = [], Counter(), 0
        self.gaps = self.segment = 0
        self.durations, self.markers = {}, {}
        self.start = clock()
        self.phase = None
        self.change(next(iter(self.plan)), self.start)
        self.last = self.start

    def change(self, phase, t):
        if self.phase:
            self.durations[self.phase] = t-self.at
        self.phase, self.at = phase,t
        self.markers[phase] = utc()
        self.segment += 1

    def tick(self,t):
        if self.phase in self.plan and t-self.at>=self.plan[self.phase]:
            self.change('wait' if self.phase=='baseline' else 'done',t)
            if self.file:
                self.file.flush()

    def add(self,t,stamp,x,q,age):
        if self.phase=='done':
            return
        if t-self.last>C['gap']:
            self.gaps += 1
            self.segment += 1
        self.last = t
        valid = quality(q,age)=='0'
        if self.file:
            label = int(self.clip<=3) if self.phase=='stimulus' else -1
            self.writer.writerow([stamp,'S01',self.id,q,x,self.phase,label,len(self.raw),
                                  self.segment,t-self.at,age,int(valid),t-self.start])
            if len(self.raw)%128==0:
                self.file.flush()
        self.raw.append(x)
        self.counts[self.phase] += 1
        self.good += valid

    def finish(self, errors, score=None, reason='stopped'):
        complete = self.phase=='done' and (not self.clip or score in range(1,10))
        if self.phase!='done':
            self.change('interrupted',clock())
        if self.file:
            self.file.close()
        mismatch = False if not self.clip else None if score is None else (score<=5 if self.clip<=3 else score>=5)
        r = report(self.raw,self.good,self.durations,self.plan,self.counts,errors-self.errors,
                   self.gaps+int(self.at-self.last>C['gap']),mismatch,self.counts['baseline'])
        if not complete:
            r['status']='FAIL'
            r['reasons'].append(reason)
        meta = dict(**r, subject_id='S01',trial_id=self.id,clip_id=self.clip,
                    label=int(self.clip<=3) if self.clip else None,planned_sec=self.plan,
                    actual_sec=self.durations,transitions_utc=self.markers,
                    timing_uncertainty='Host receive UTC, not ADC. Serial buffering and manual marker delay unknown.',
                    self_report_valence=score,label_mismatch=mismatch,port=self.port,
                    device='TGAM 57600 8N1 512 Hz',sample_counts=dict(self.counts),
                    completion='complete' if complete else reason,config=C)
        dest = self.path.parent if self.clip else ROOT/'results'
        with (dest/(self.name+'.json')).open('x',encoding='utf8') as f:
            json.dump(meta,f,indent=2)
        if complete and self.file:
            self.path.rename(dest/(self.name+'.csv'))  # Windows ปฏิเสธชื่อซ้ำ
        if self.raw:
            threading.Thread(target=plot,args=(self.raw,self.name)).start()
        return meta

class Reader:
    def __init__(self,port,source=None):
        self.port = port
        self.ser = source if source is not None else serial.Serial(port,57600,8,'N',1,timeout=.025)
        self.lock = threading.RLock()
        self.parser = Parser()
        self.graph = deque(maxlen=1536)
        self.times = deque()
        self.q = self.qt = self.trial = self.result = None
        self.n = self.gaps = 0
        self.last = clock()
        self.error = ''
        self.running = True
        self.passed = False
        self.pilot_warning = ''
        self.thread = threading.Thread(target=self.run,daemon=True)
        self.thread.start()

    def run(self):
        try:
            while self.running:
                data = self.ser.read(min(4096,self.ser.in_waiting or 1))
                with self.lock:
                    t, stamp = clock(),utc()
                    a = self.trial
                    if a:
                        a.tick(t)
                        if a.phase=='done' and not hasattr(a,'end_errors'):
                            a.end_errors = self.parser.errors.copy()
                    for kind,x in self.parser.feed(data):
                        if kind=='quality':
                            self.q,self.qt = x,t
                            continue
                        self.gaps += int(t-self.last>C['gap'])
                        self.last = t
                        self.graph.append(x)
                        self.times.append(t)
                        self.n += 1
                        if a:
                            a.add(t,stamp,x,self.q,None if self.qt is None else t-self.qt)
                    while self.times and self.times[0]<t-3:
                        self.times.popleft()
        except Exception as exc:
            self.error = str(exc)
        finally:
            self.running = False
            self.q = None
            try:
                self.ser.close()
            finally:
                self.stop(reason='disconnect')

    def begin(self,i=0,b=30,s=60):
        with self.lock:
            if not self.running or self.trial:
                raise ValueError('Connect first / busy')
            if i and (not self.passed or quality(self.q,clock()-self.qt if self.qt else None)!='0' or clock()-self.last>C['gap']):
                raise ValueError('Pilot ≥90% required. Wait for fresh Poor Signal = 0 and live EEG.')
            if not i:
                self.passed = False
                self.pilot_warning = ''
            self.result = None
            self.trial = Trial(i,b,s,self.port,self.parser.errors)

    def mark(self):
        with self.lock:
            if self.trial and self.trial.phase=='wait':
                self.trial.change('stimulus',clock())

    def stop(self,score=None,reason='stopped'):
        with self.lock:
            a,self.trial = self.trial,None
            errors = self.parser.errors.copy()
        if a:
            self.result = a.finish(getattr(a,'end_errors',errors),score,reason)
            if not a.clip:
                self.passed = self.result['status'] in ('PASS','WARNING')
                if self.result['status']=='WARNING':
                    self.pilot_warning = (f"Pilot WARNING • Valid {1-self.result['invalid_fraction']:.3%}\n"
                                          + ', '.join(self.result['reasons']))
            return self.result

    def close(self):
        self.running = False
        self.thread.join()



