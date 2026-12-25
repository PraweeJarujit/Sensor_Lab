import argparse
from serial.tools.list_ports import comports
from eeg_core.session import *

def progress():
    done = {}
    for f in DATA.glob('T*.json'):
        try:
            m = json.loads(f.read_text())
            if m['completion']=='complete' and m['status']!='FAIL' and f.with_suffix('.csv').exists():
                done[m['clip_id']] = f
        except (ValueError,KeyError):
            continue
    return done

def review(f):
    m = json.loads(f.read_text())
    validate(m['subject_id'],m['clip_id'],m['label'])
    counts = Counter()
    with f.with_suffix('.csv').open() as stream:
        rows = csv.DictReader(stream)
        if rows.fieldnames!=FIELDS:
            raise ValueError('CSV schema')
        for i,r in enumerate(rows):
            p = r['phase']
            counts[p]+=1
            if (r['subject_id']!='S01' or r['trial_id']!=m['trial_id'] or int(r['sample_index'])!=i
                or int(r['label'])!=(m['label'] if p=='stimulus' else -1)
                or not -32768<=int(r['raw_eeg'])<=32767):
                raise ValueError('CSV mismatch')
    if not counts['baseline'] or not counts['stimulus'] or counts!=Counter(m['sample_counts']) or sum(counts.values())!=m['samples']:
        raise ValueError('Counts mismatch')
    return summary(m)

def summary(m):
    return m['trial_id']+'  '+m['status']+'  •  Pilot thresholds (unoptimized)\n'+'\n'.join(
        ('OK   ' if ok else 'CHECK   ')+k+'   '+str(v) for k,(v,ok) in m['checks'].items())

def authorize(i,ask,warning=''):
    done = progress()
    if i not in CLIPS:
        raise ValueError('Choose clip 1–6')
    if len(done)==1 and i not in done:
        first = next(iter(done))
        if not ask(review(done[first])+'\nยืนยันผลตรวจ CSV และ JSON ของ '+trial_id(first)+' ก่อนเก็บต่อ?'):
            return False
    if warning and not ask(warning+'\nยืนยันบันทึกต่อแม้มีคำเตือนหรือไม่?'):
        return False
    return ask('ผู้ทดลองยินยอมและพร้อมเริ่ม '+trial_id(i)+' แล้วหรือไม่?')

def cli(args):
    if args.clip:
        validate(args.subject,args.clip,int(args.label=='positive') if args.label else int(args.clip<=3))
    r = Reader(args.port)
    try:
        r.begin()
        while r.running:
            time.sleep(.1)
            a = r.trial
            if not a:
                break
            if a.phase=='wait':
                input('เมื่อเริ่มเล่นคลิป กด Enter ')
                r.mark()
            elif a.phase=='done':
                if not a.clip:
                    print(summary(r.stop()))
                    if not args.clip or not r.passed or not authorize(args.clip,lambda msg:input(msg+' [y/N] ')=='y',r.pilot_warning):
                        return
                    r.begin(args.clip,args.baseline,args.duration)
                else:
                    score = ''
                    while score not in list('123456789'):
                        score = input('Valence 1–9: ')
                    print(summary(r.stop(int(score))))
                    return
            else:
                print(f'{a.phase} {a.plan[a.phase]-(clock()-a.at):.1f}s  samples {r.n}  poor {r.q}',end='\r')
        print('Disconnected',r.error)
    finally:
        r.close()

def gui(smoke):
    import tkinter as tk
    from tkinter import ttk,messagebox,simpledialog
    root = tk.Tk()
    root.title('EEG Studio   /   S01   •   TGAM')
    root.geometry('890x710')
    shell = ttk.Frame(root,padding=14)
    shell.pack(fill='both',expand=True)
    def row():
        f = ttk.Frame(shell)
        f.pack(fill='x',pady=4)
        return f
    def button(f,title,fn):
        b = ttk.Button(f,text=title,command=fn)
        b.pack(side='left',padx=3)
        return b
    def label(f,title):
        w = ttk.Label(f,text=title)
        w.pack(side='left',padx=6)
        return w
    def alert(e):
        messagebox.showerror('Recorder',str(e))
    r = seen = None
    def refresh():
        ports = [p.device+'   '+p.description for p in comports()]
        port['values'] = ports
        port.set(ports[0] if len(ports)==1 else next((p for p in ports if 'USB' in p),''))
    def disconnect():
        nonlocal r
        if r:
            r.close()
            r = None
    def connect():
        nonlocal r
        try:
            if not r or not r.running:
                r = Reader(port.get().split()[0])
        except Exception as e:
            alert(e)
    def update_progress():
        done = progress()
        total.config(text=f'{len(done)} / 6 clips')
        selected = clip.current()
        clip['values'] = [trial_id(i)+f'   [{int(i<=3)}]'+(' ✓' if i in done else '') for i in CLIPS]
        clip.current(selected if selected>=0 else 0)
    def begin():
        try:
            i = CLIPS[clip.current()]
            if authorize(i,lambda msg:messagebox.askyesno('S01',msg),r.pilot_warning):
                r.begin(i,int(base.get()),int(stim.get()))
        except Exception as e:
            alert(e)
    def finish():
        score = simpledialog.askinteger('S01','Valence 1–9   (5 = neutral)',minvalue=1,maxvalue=9)
        if score and r:
            r.stop(score)
    f = row()
    label(f,'S01    /    RAW EEG').config(font=('Segoe UI',16,'bold'))
    total = label(f,'')
    button(f,'Open dataset',lambda:os.startfile(DATA))
    button(f,'Plots',lambda:os.startfile(ROOT/'plots'))
    f = row()
    port = ttk.Combobox(f,width=38,state='readonly')
    port.pack(side='left')
    refresh()
    button(f,'Refresh',refresh)
    button(f,'Connect',connect)
    button(f,'Disconnect',disconnect)
    status = label(row(),'')
    status.config(font=('Segoe UI',11,'bold'))
    graph = tk.Canvas(shell,bg='#102236',height=175,highlightthickness=0)
    graph.pack(fill='x',pady=5)
    f = row()
    label(f,'เลือกคลิป')
    clip = ttk.Combobox(f,state='readonly',width=23)
    clip.pack(side='left')
    update_progress()
    def seconds(title,key):
        label(f,title)
        w = ttk.Entry(f,width=6)
        w.insert(0,str(C[key]))
        w.pack(side='left')
        return w
    base = seconds('Baseline (s)','baseline')
    stim = seconds('Stimulus (s)','stimulus')
    label(f,'Rest 30–60 s')
    f = row()
    pilot = button(f,f"Pilot {C['pilot']} s",lambda:r.begin())
    start = button(f,'Start recording',begin)
    marker = button(f,'เริ่มเล่นคลิปแล้ว',lambda:r.mark())
    save = button(f,'Valence / Save',finish)
    stop = button(f,'Stop',lambda:r.stop())
    phase = label(row(),'')
    bar = ttk.Progressbar(shell)
    bar.pack(fill='x')
    out = tk.Text(shell,height=14,font=('Consolas',10),wrap='word')
    out.pack(fill='both',expand=True,pady=5)
    out.insert('end','Connect → Pilot (ขั้นต่ำ 90% เป้าหมาย 95%) → Start recording → ยืนยันเมื่อเริ่มคลิป → Valence / Save')
    def draw():
        nonlocal seen
        active = r and r.running
        a = r.trial if active else None
        p = a.phase if a else ''
        for w,on in [(pilot,active and not a),(start,active and r.passed and not a),
                     (marker,p=='wait'),(save,p=='done' and a.clip),(stop,a)]:
            w.config(state='normal' if on else 'disabled')
        graph.delete('all')
        if active:
            with r.lock:
                xs = list(r.graph)
                hz = len(r.times)/3
                q = quality(r.q,clock()-r.qt if r.qt else None)
                msg = f'{r.port} connected    Poor {q}    {hz:.1f} Hz (3s)    Samples {r.n}    Checksum {r.parser.errors["checksum"]}    Gaps {r.gaps}'
            status.config(text=msg,foreground='#006951')
            width = graph.winfo_width()
            for y in (40,87,134):
                graph.create_line(0,y,width,y,fill='#284158')
            scale = max(100,max(map(abs,xs),default=0))
            if len(xs)>1:
                graph.create_line(*[(j*width/1536,87-x*76/scale) for j,x in enumerate(xs)],fill='#54e6c3')
            graph.create_text(8,10,text=f'Raw  ±{scale}   /   1536 samples',anchor='w',fill='white')
        else:
            status.config(text='Disconnected  '+(r.error if r else ''),foreground='#a34226')
        if a and p in a.plan:
            left = max(0,a.plan[p]-clock()+a.at)
            bar['value'] = 100*(1-left/a.plan[p])
            phase.config(text=f'{a.id}    {p.upper()}    {left:.1f} s')
        else:
            bar['value'] = 0
            phase.config(text={'wait':'กดเริ่มเล่นคลิปแล้วเมื่อคลิปเริ่มจริง','done':'กรอก Valence เพื่อบันทึก'}.get(p,'Ready' if active else 'Select receiver'))
        if p=='done' and not a.clip:
            r.stop()
        if r and r.result and seen is not r.result:
            seen = r.result
            out.delete('1.0','end')
            out.insert('end',summary(seen))
            update_progress()
        root.after(80,draw)
    root.protocol('WM_DELETE_WINDOW',lambda:(disconnect(),root.destroy()))
    draw()
    if smoke:
        root.after(600,root.destroy)
    root.mainloop()

if __name__=='__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--port',help='CLI pilot, optionally followed by a trial')
    ap.add_argument('--subject',choices=['S01'],default='S01')
    ap.add_argument('--clip',type=int,choices=CLIPS)
    ap.add_argument('--label',choices=['positive','negative'])
    ap.add_argument('--baseline',type=int,default=C['baseline'])
    ap.add_argument('--duration',type=int,default=C['stimulus'])
    ap.add_argument('--smoke',action='store_true')
    args = ap.parse_args()
    if args.port:
        cli(args)
    else:
        gui(args.smoke)


