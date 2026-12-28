import datetime as dt,hashlib,re,json,unicodedata
import finance,catalog,documents

def norm(s):
    s=unicodedata.normalize('NFKD',s.casefold().replace('ł','l'))
    return ' '.join(re.findall('[a-z0-9]+',''.join(c for c in s if not unicodedata.combining(c))))

def setup(db):
    db.execute('create table if not exists invoice_keys(k text primary key,item integer not null)')

def matches(db,r):
    try:d=dt.date.fromisoformat(r['day'])
    except (ValueError,TypeError,KeyError):return []
    period=finance.month(d)
    cats={norm(x['title']):x for x in catalog.run(db,{'op':'catalog'})['rows']}
    title=norm(str(r.get('title','')))
    seller=norm(str(r.get('seller','')))
    choices=[]
    for name,owner,anchor,step,cents in db.execute('select title,owner,anchor,step,cents from plans where active=1'):
        a=dt.date.fromisoformat(anchor)
        rows=db.execute('select id,day,cents,done,owner from items where title=? collate nocase and substr(day,1,7)=? and cents>0',(name,d.isoformat()[:7])).fetchall()
        if not rows:
            if period<finance.month(a) or (period-finance.month(a))%step:continue
            rows=[(0,finance.due(a,period).isoformat(),cents,0,owner)]
        n=norm(name)
        cat=cats.get(n,{})
        vendors=[norm(cat.get(k,'')) for k in ('seller','issuer')]
        for i,day,cost,done,person in rows:
            reasons=[]
            score=0
            if n and n==title:score+=9;reasons.append('nazwa')
            elif len(n)>=3 and (' '+n+' ') in (' '+title+' '):score+=6;reasons.append('nazwa')
            if any(len(v)>=2 and (v==seller or (' '+v+' ') in (' '+seller+' ') or (' '+v+' ') in (' '+title+' ')) for v in vendors):
                score+=6;reasons.append('dostawca')
            if cost==r.get('cents'):score+=2;reasons.append('kwota')
            if day==d.isoformat():score+=1;reasons.append('termin')
            choices.append(dict(id=i,title=name,owner=person,day=day,cents=cost,done=done,score=score,reason=', '.join(reasons)))
    return sorted(choices,key=lambda x:-x['score'])

def keys(f):
    digest=f.get('fingerprint','')
    num=norm(str(f.get('number',''))[:100])
    seller=norm(str(f.get('seller',''))[:100])
    if re.fullmatch('[a-f0-9]{64}',digest):yield 'file:'+digest
    if num and seller:yield 'ref:'+hashlib.sha256(json.dumps([seller,num]).encode()).hexdigest()

def save(db,f):
    setup(db)
    uid=finance.name(f['uid'],64)
    if db.execute('select 1 from requests where uid=?',(uid,)).fetchone():return
    title=finance.name(f['title'],90)
    day=dt.date.fromisoformat(f['day']).isoformat()
    cents=finance.money(f['cents'])
    owner=finance.name(f['owner'])
    refs=list(keys(f))
    if any(db.execute('select 1 from invoice_keys where k=?',(key,)).fetchone() for key in refs):
        return 'Ta faktura została już zapisana. Sprawdź listę opłat.'
    target=f.get('target')
    item=0
    if target:
        found=next((x for x in matches(db,f) if x['title']==target['title'] and x['id']==target['id']),None)
        if not found or found['cents']!=target['cents'] or found['day']!=target['day']:return 'Rachunek uległ zmianie. Otwórz ponownie propozycję.'
        item=found['id']
        title,owner=found['title'],found['owner']
        if found['done']:return 'Rachunek jest już opłacony.'
        if item and db.execute('select 1 from invoice_keys where item=?',(item,)).fetchone():return 'Do tego rachunku już przypisano fakturę.'
    if not item and any(norm(n)==norm(title) for n, in db.execute('select title from items where cents>0 and substr(day,1,7)=?',(day[:7],))):
        return 'Istnieje już opłata o tej nazwie w tym miesiącu. Wybierz pasujący cykl lub sprawdź wpis.'
    if item and f.get('photo') and db.execute('select 1 from documents where item=?',(item,)).fetchone():
        return 'Ten wpis ma już załącznik. Odznacz zapis dokumentu lub najpierw usuń poprzedni załącznik.'
    raw=documents.clean(f['photo']) if f.get('photo') else None
    if item:db.execute('update items set day=?,cents=? where id=?',(day,cents,item))
    else:item=db.execute('insert into items(title,day,cents,owner) values(?,?,?,?)',(title,day,cents,owner)).lastrowid
    db.execute('insert into requests values(?)',(uid,))
    db.executemany('insert into invoice_keys values(?,?)',[(key,item) for key in refs])
    if raw:db.execute('insert into documents values(?,?)',(item,raw))
