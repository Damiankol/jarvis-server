"""Układ ekranu Dom: kolejność okienek, szablony i ustawienia encji."""
import datetime as dt,json,math,re,threading,time
from zoneinfo import ZoneInfo
import jarvis

BUILTIN={'stats':'left','house':'left','town':'left','production':'right','bills':'right','events':'right'}
TEMPLATES=('list','tiles','room','gauge','bars','chart')
HOURS=(6,24,72,168)
ENTITY=r'[a-z_]{1,40}\.[a-z0-9_]{1,200}'
POINTS=120
samples={}
lock=threading.Lock()

NAV=['home','bills','calendar','reports','settings']
def setup(db):
    db.execute('create table if not exists phone_nav(id integer primary key,nav text)')
    db.execute('create table if not exists home_layout(id integer primary key,blocks text,rev integer)')

def load(db,scope=1):
    setup(db)
    row=db.execute('select blocks,rev from home_layout where id=?',(scope,)).fetchone()
    if scope!=1 and (not row or row[0] is None):
        shared=load(db)
        return dict(shared,rev=str(row[1] if row else 0)+'/'+str(shared['rev']),inherited=True)
    blocks,rev=(json.loads(row[0]),row[1]) if row else ([],0)
    have={b['id'] for b in blocks}
    # Okienka dodane w nowszej wersji pojawią się na końcu swojej kolumny.
    nav=db.execute('select nav from phone_nav where id=?',(scope,)).fetchone()
    return dict(nav=json.loads(nav[0]) if nav else NAV,rev=rev,blocks=blocks+[dict(id=k,kind='builtin',column=c,hidden=False) for k,c in BUILTIN.items() if k not in have])

def number(v):
    if v is None:return None
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>1e9:raise ValueError()
    return v

def words(v,limit,empty=True):
    if not isinstance(v,str):raise ValueError()
    v=' '.join(v.split())
    if len(v)>limit or not (v or empty):raise ValueError()
    return v

def panel(b):
    if b['template'] not in TEMPLATES or b.get('hours',24) not in HOURS:raise ValueError()
    items=[]
    if not isinstance(b['items'],list) or not 1<=len(b['items'])<=(6 if b['template']=='chart' else 12):raise ValueError()
    for x in b['items']:
        if not isinstance(x['id'],str) or not re.fullmatch(ENTITY,x['id']):raise ValueError()
        digits=x.get('digits')
        if digits is not None and (type(digits)!=int or not 0<=digits<=3):raise ValueError()
        item=dict(id=x['id'],label=words(x.get('label',''),40),digits=digits,**{k:number(x.get(k)) for k in ('low','high','min','max')})
        for a,z in (('low','high'),('min','max')):
            if item[a] is not None and item[z] is not None and item[a]>=item[z]:raise ValueError()
        items.append(item)
    if len({x['id'] for x in items})!=len(items):raise ValueError()
    return dict(title=words(b['title'],40),template=b['template'],hours=b.get('hours',24),items=items)

def save(db,f,scope=1):
    blocks=f['blocks']
    if not isinstance(blocks,list) or len(blocks)>30:raise ValueError()
    clean,seen=[],set()
    for b in blocks:
        key=b['id']
        if not isinstance(key,str) or key in seen or b['column'] not in ('left','right') or type(b['hidden'])!=bool:raise ValueError()
        seen.add(key)
        out=dict(id=key,kind='builtin' if key in BUILTIN else 'panel',column=b['column'],hidden=b['hidden'])
        if key not in BUILTIN:
            if not re.fullmatch('p[a-z0-9]{4,20}',key):raise ValueError()
            out.update(panel(b))
        if scope!=1 and b.get('half') is True:out['half']=True
        clean.append(out)
    if f['rev']!=load(db,scope)['rev']:return dict(error='Układ zmienił się w innym oknie. Zamknij edycję i otwórz ją ponownie.')
    reset=scope!=1 and f.get('inherit') is True
    if scope!=1:
        nav=f.get('nav',NAV)
        if not isinstance(nav,list) or not 2<=len(nav)<=5 or any(k not in NAV+['shop','note'] for k in nav) or len(set(nav))!=len(nav) or not {'home','settings'}<=set(nav):raise ValueError()
        db.execute('delete from phone_nav where id=?',(scope,))
        if not reset:db.execute('insert into phone_nav values(?,?)',(scope,json.dumps(nav)))
    revision=int(str(f['rev']).split('/')[0])+1
    db.execute('insert or replace into home_layout values(?,?,?)',(scope,None if reset else json.dumps(clean,ensure_ascii=False),revision))
    return load(db,scope)

def pretty(v,digits):
    text=f'{v:.{3 if digits is None else digits}f}'
    if digits is None:text=text.rstrip('0').rstrip('.')
    return ('0' if text=='-0' else text).replace('.',',')

def resolve(b,cards):
    out=[]
    for x in b['items']:
        card=cards.get(x['id'])
        r=dict(id=x['id'],label=x['label'] or (card['label'] if card else x['id']),offline=not card or card['offline'],value='Brak danych',num=None,unit='',note='',warning=False,min=x['min'],max=x['max'])
        if card:
            r.update({k:card[k] for k in ('value','unit','warning','active','controllable')},num=None if card['offline'] else card['num'])
        if r['num'] is not None:
            if x['digits'] is not None and card['numeric']:r['value']=pretty(r['num'],x['digits'])+(' '+r['unit'] if r['unit'] else '')
            if x['low'] is not None or x['high'] is not None:
                low=x['low'] is not None and r['num']<x['low']
                high=x['high'] is not None and r['num']>x['high']
                r['warning']=low or high
                r['note']='Poniżej '+pretty(x['low'],None) if low else 'Powyżej '+pretty(x['high'],None) if high else ''
        out.append(r)
    return out

def panels(blocks,cards):
    return {b['id']:resolve(b,cards) for b in blocks if b['kind']=='panel' and not b['hidden']}

def valid(ids,hours):
    if type(hours)!=int or hours not in HOURS or not isinstance(ids,list) or not 1<=len(ids)<=6 or any(not isinstance(i,str) or not re.fullmatch(ENTITY,i) for i in ids):raise ValueError()

def series(ids,hours):
    valid(ids,hours)
    ident=(tuple(sorted(ids)),hours)
    with lock:
        cached=samples.get(ident)
        if cached and time.monotonic()-cached[0]<180:return cached[1]
    end=dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    start=end-dt.timedelta(hours=hours)
    iso=lambda t:t.isoformat().replace('+00:00','Z')
    data=jarvis.ha('history/period/'+iso(start)+'?filter_entity_id='+','.join(ident[0])+'&end_time='+iso(end)+'&minimal_response&no_attributes',timeout=12)
    result={i:[] for i in ids}
    first,span=start.timestamp(),hours*3600
    for group in data:
        if not group or group[0].get('entity_id') not in result:continue
        buckets={}
        for p in group:
            try:
                at=dt.datetime.fromisoformat((p.get('last_changed') or p['last_updated']).replace('Z','+00:00')).timestamp()
                value=float(p['state'])
                if not math.isfinite(value):continue
            except (KeyError,ValueError,TypeError):continue
            slot=min(POINTS,max(0,int((at-first)/span*POINTS)))
            buckets.setdefault(slot,[]).append(value)
        result[group[0]['entity_id']]=[[k,round(sum(v)/len(v),3)] for k,v in sorted(buckets.items())]
    answer=dict(start=int(first),end=int(end.timestamp()),slots=POINTS,series=result)
    with lock:
        if len(samples)>40:samples.clear()
        samples[ident]=(time.monotonic(),answer)
    return answer
