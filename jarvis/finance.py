import calendar,datetime as dt,sqlite3,threading,logging
from zoneinfo import ZoneInfo

def today():
    return dt.datetime.now(ZoneInfo('Europe/Warsaw')).date()

def month(d):
    return d.year*12+d.month-1

def due(anchor,m):
    year,idx=divmod(m,12)
    return dt.date(year,idx+1,min(anchor.day,calendar.monthrange(year,idx+1)[1]))

def setup(db):
    db.execute('begin immediate')
    db.execute('create table if not exists items(id integer primary key autoincrement,title text,day text,cents integer,owner text,done integer default 0)')
    columns={r[1] for r in db.execute('pragma table_info(items)')}
    for k in ('paid','payer'):
        if k not in columns:db.execute('alter table items add column '+k+' text')
    db.execute('create table if not exists plans(title text collate nocase primary key,owner text,anchor text,step integer,cents integer,active integer)')
    db.execute('create table if not exists generated(title text collate nocase,period integer,primary key(title,period))')

def money(v):
    if type(v)!=int or not 1<=v<=999999999:raise ValueError()
    return v

def name(s,n=40):
    if not isinstance(s,str) or not 0<len(s.strip())<=n:raise ValueError()
    return s.strip()

def change(db,f,now):
    if f['op']=='pause':
        db.execute('update plans set active=0 where title=?',(name(f['title'],90),))
    elif f['op']=='plan':
        start=dt.date.fromisoformat(f['anchor'])
        if not month(now)<=month(start)<=month(now)+120 or f['step'] not in (1,3,6,12):raise ValueError()
        db.execute('insert or replace into plans values(?,?,?,?,?,1)',(name(f['title'],90),name(f['owner']),start.isoformat(),f['step'],money(f['cents'])))
    elif f['op']=='set':
        i=f['id']
        if type(i)!=int or f['done'] not in (0,1):raise ValueError()
        cents,owner,done=db.execute('select cents,owner,done from items where id=?',(i,)).fetchone() or (None,None,None)
        if cents is None:raise ValueError()
        paid=payer=None
        if cents and f['done']:
            if done and 'payer' not in f:return
            paid=dt.date.fromisoformat(f.get('paid',now.isoformat()))
            if paid>now:raise ValueError()
            payer=name(f.get('payer','Nieustalone'))
            cents=money(f.get('cents',cents))
        db.execute('update items set done=?,paid=?,payer=?,cents=? where id=?',(f['done'],paid.isoformat() if paid else None,payer,cents,i))

def generate(db,now):
    m=month(now)
    nxt=due(now.replace(day=1),m+1).isoformat()[:7]
    forecast=[]
    for title,owner,anchor,step,cents in db.execute('select title,owner,anchor,step,cents from plans where active=1'):
        start=dt.date.fromisoformat(anchor)
        for period in range(month(start),m+2,step):
            day=due(start,period).isoformat()
            if period<=m and not db.execute('insert or ignore into generated values(?,?)',(title,period)).rowcount:continue
            if db.execute('select 1 from items where title=? collate nocase and substr(day,1,7)=? and cents>0',(title,day[:7])).fetchone():continue
            if period>m:forecast.append(dict(title=title,day=day,cents=cents))
            else:db.execute('insert into items(title,day,cents,owner) values(?,?,?,?)',(title,day,cents,owner))
    for title,day,cents in db.execute('select title,day,cents from items where done=0 and cents>0 and day like ?',(nxt+'-%',)):
        forecast.append(dict(title=title,day=day,cents=cents))
    return dict(nextMonth=nxt,forecast=sorted(forecast,key=lambda x:x['day']),today=now.isoformat())

def worker(path):
    def tick():
        while True:
            try:
                db=sqlite3.connect(path,timeout=10)
                try:
                    with db:
                        setup(db)
                        generate(db,today())
                finally:db.close()
            except Exception:logging.exception('Błąd harmonogramu')
            threading.Event().wait(900)
    threading.Thread(target=tick,daemon=True).start()
