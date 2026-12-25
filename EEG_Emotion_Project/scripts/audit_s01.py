"""Read-only S01 audit. Export a new manifest without altering recordings."""
import csv, hashlib, json
from collections import Counter
from datetime import datetime
from scripts.recorder import DATA, ROOT, review, trial_id

def check(condition, field):
    if not condition:
        raise ValueError(field)

def audit(path, m):
    review(path)
    src = path.with_suffix('.csv')
    clip = m['clip_id']
    check(m['trial_id']==trial_id(clip) and src.stem.startswith(m['trial_id']+'_'), 'trial')
    score = m['self_report_valence']
    check(1<=score<=9 and m['label_mismatch']==(score<=5 if clip<=3 else score>=5),'score')
    phases = ['baseline','wait','stimulus']
    stats = {p:Counter() for p in phases}
    t0, last, prev, seg = {}, 0, 0, 0
    clean = []
    gap = 0
    with src.open() as stream:
        for row in csv.DictReader(stream):
            p = row['phase']
            t = float(row['monotonic_elapsed_sec'])
            stamp = datetime.fromisoformat(row['timestamp']).timestamp()
            sid = int(row['segment_id'])
            check(t>=last and stamp>=prev and sid>=seg,'time/index')
            gap = max(gap,t-last)
            t0.setdefault(p,t-float(row['phase_elapsed_sec']))
            check(abs(t-float(row['phase_elapsed_sec'])-t0[p])<1e-5 and 0<=float(row['phase_elapsed_sec'])<=m['actual_sec'][p],'phase clock')
            valid = row['poor_signal']=='0' and bool(row['quality_age_sec']) and 0<=float(row['quality_age_sec'])<=m['config']['stale']
            sat = abs(int(row['raw_eeg']))>=2047
            check(int(row['valid_signal'])==valid,'valid flag')
            stats[p].update(n=1,valid=int(valid),sat=int(sat))
            if p=='stimulus':
                clean.append(valid and not sat and t-last<=.25 and sid==seg or (not clean and valid and not sat))
            last,prev,seg = t,stamp,sid
    check(list(t0)==phases and abs(t0['stimulus']-sum(m['actual_sec'][p] for p in phases[:2]))<1e-5,'order')
    total = sum(stats.values(),Counter())
    check(total['sat']==m['checks']['saturation'][0] and abs(total['valid']/total['n']+m['invalid_fraction']-1)<1e-7,'quality')
    windows = [all(clean[j:j+2560]) for j in range(0,len(clean)-2559,512)]
    return dict(trial=m['trial_id'],label=m['label'],valence=score,status=m['status'],reasons=m['reasons'],
                start=m['transitions_utc']['baseline'],samples=m['samples'],hz=round(m['actual_sampling_rate'],3),
                max_gap_sec=round(gap,5),errors=m['parser_errors'],phases=stats,duration=m['actual_sec'],
                windows_checked=len(windows),windows_valid_no_saturation=sum(windows),
                files={str(f.relative_to(ROOT).as_posix()):hashlib.sha256(f.read_bytes()).hexdigest() for f in (src,path)})

if __name__=='__main__':
    selected,excluded = [],[]
    for path in sorted(DATA.glob('T*.json')):
        m = json.loads(path.read_text())
        if m['completion']!='complete':
            excluded.append([path.stem,m['completion']])
            continue
        a = audit(path,m)
        selected.append(a)
        print(a['trial'],a['hz'],a['max_gap_sec'],a['errors'],a['phases'],a['windows_valid_no_saturation'],a['windows_checked'])
    check([a['trial'] for a in selected]==[trial_id(i) for i in range(1,7)],'expected one complete pair per clip')
    print('total',sum(a['samples'] for a in selected),sum(a['phases']['stimulus']['n'] for a in selected))
    out = ROOT/'results'/('S01_manifest_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.json')
    with out.open('x',encoding='utf8') as f:
        json.dump(dict(recordings=selected,excluded=excluded,window_note='Diagnostic only: stimulus 2560 samples, step 512, valid and abs(raw)<2047, no host gaps. No EOG/EMG exclusion.'),f,indent=2)
    print(out)
