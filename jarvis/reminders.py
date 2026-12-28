import datetime as dt,json,re,calendar,finance
from zoneinfo import ZoneInfo
TYPES={'bill':'Płatność','late':'Zaległość','birthday':'Urodziny','event':'Wydarzenie','waste':'Odpady'}

def setup(db):
    db.execute('create table if not exists birthdays(item integer primary key, original text)')
    db.execute('create table if not exists alerts(id integer primary key autoincrement, kind text, clock text, days text, targets text, title text)')

def roll(db,today):
    for i,raw,day,done in db.execute('select b.item,b.original,i.day,i.done from birthdays b join items i on b.item=i.id'):
        d=dt.date.fromisoformat(raw)
        year=max(today.year,int(day[:4])+int(done))
        def anniversary(y):
            return dt.date(y,d.month,min(d.day,calendar.monthrange(y,d.month)[1]))
        nxt=anniversary(year)
        if nxt<today:nxt=anniversary(year+1)
        if nxt.isoformat()!=day:db.execute('update items set day=?,done=0 where id=?',(nxt.isoformat(),i))

def manage(db,f):
    devices=dict(db.execute('select id,label from phones'))
    if f['op']=='dropRule':
        db.execute('delete from alerts where id=?',(int(f['id']),))
    if f['op']=='rule':
        kind,clock,days,targets,title=(f[k] for k in ('kind','clock','days','targets','title'))
        if kind not in TYPES or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',clock):raise ValueError()
        if not isinstance(days,list) or not days or len(days)>32 or any(type(d)!=int or not 0<=d<=31 for d in days):raise ValueError()
        if not isinstance(targets,list) or not targets or any(type(t)!=int or t not in devices for t in targets):raise ValueError()
        if not isinstance(title,str) or len(title)>90:raise ValueError()
        if kind=='late' and (len(days)!=1 or not days[0]):raise ValueError()
        data=(kind,clock,json.dumps(sorted(set(days))),json.dumps(sorted(set(targets))),title.strip())
        if f.get('id'):db.execute('update alerts set kind=?,clock=?,days=?,targets=?,title=? where id=?',(*data,int(f['id'])))
        else:db.execute('insert into alerts(kind,clock,days,targets,title) values(?,?,?,?,?)',data)
    return dict(devices=list(devices.items()),rules=[dict(id=i,kind=k,clock=c,days=json.loads(d),targets=json.loads(t),title=n) for i,k,c,d,t,n in db.execute('select * from alerts')])

def poll(db,device,summary,stamp=None,waste=()):
    now=stamp or dt.datetime.now(ZoneInfo('Europe/Warsaw'))
    today=now.date()
    enabled=[r for r in manage(db,{'op':'rules'})['rules'] if device in r['targets'] and r['clock']<=now.strftime('%H:%M')]
    notices={}
    def add(title,day,cents,birthday=False,kind=None):
        delta=(dt.date.fromisoformat(day)-today).days
        kind=kind or (('late' if delta<0 else 'bill') if cents else ('birthday' if birthday else 'event'))
        for rule in enabled:
            if kind!=rule['kind'] or (rule['title'] and rule['title'].casefold()!=title.casefold()):continue
            if kind=='late':
                step=rule['days'][0]
                if step and (-delta-1)%step:continue
            elif delta not in rule['days']:continue
            label=('Po terminie • '+str(-delta)+' dni' if delta<-1 else 'Wczoraj minął termin' if delta==-1 else 'Dziś' if delta==0 else 'Jutro' if delta==1 else 'Za '+str(delta)+' dni')
            amount=(' · %d,%02d zł'%(cents//100,cents%100)) if cents else ''
            key=json.dumps([today.isoformat(),kind,title,day],ensure_ascii=False)
            notices[key]=dict(key=key,heading=TYPES[kind]+' · '+label,body=title+amount+' · '+day)
    for title,day,cents,b in db.execute('select title,day,cents,b.item from items i left join birthdays b on i.id=b.item where done=0'):
        add(title,day,cents,b)
    for x in summary['forecast']:add(x['title'],x['day'],x['cents'])
    for x in waste:add(x['title'],x['day'],0,kind='waste')
    # A 31-day lead can cross the entire month of February.
    end=today+dt.timedelta(days=31)
    m=finance.month(end)
    if m==finance.month(today)+2:
        for title,anchor,step,cents in db.execute('select title,anchor,step,cents from plans where active=1'):
            start=dt.date.fromisoformat(anchor)
            day=finance.due(start,m)
            if start<=day<=end and (m-finance.month(start))%step==0:
                if not db.execute('select 1 from items where title=? collate nocase and substr(day,1,7)=? and cents>0',(title,day.isoformat()[:7])).fetchone():
                    add(title,day.isoformat(),cents)
    return dict(date=today.isoformat(),alerts=list(notices.values()))
