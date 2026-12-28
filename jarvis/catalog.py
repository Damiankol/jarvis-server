import csv,io,datetime,json
from decimal import Decimal,InvalidOperation
FIELDS=['Nazwa','Odpowiada','Cykl','Ostatnia kwota','Rodzaj kwoty','Sprzedawca','Wystawca','Podstawa','Ważne do','Uwagi','Terminy odczytu']
def parse(raw):
    reader=csv.reader(io.StringIO(raw.lstrip('\ufeff')),delimiter=';',strict=True)
    if next(reader,None)!=FIELDS:raise ValueError('Nieprawidłowy nagłówek CSV.')
    rows=[]
    for i,line in enumerate(reader,2):
        if not line:continue
        try:
            if len(line)!=11 or any(len(x)>400 or '\0' in x for x in line):raise ValueError()
            title,owner,cycle,cost,kind,seller,issuer,basis,end,note,dates=[x.strip() for x in line]
            if not 0<len(title)<=90 or not 1<=len(owner)<=40 or cycle not in ['miesięcznie','kwartalnie','półrocznie','rocznie']:raise ValueError()
            cents=None
            if cost:
                if len(cost)>12 or not cost.replace(',','.',1).replace('.','',1).isdigit():raise ValueError()
                val=Decimal(cost.replace(',','.'))*100
                if not 0<=val<=999999999 or int(val)!=val:raise ValueError()
                cents=int(val)
            events=[]
            if end:events.append([datetime.date.fromisoformat(end).isoformat(),'Koniec ważności • '+title])
            for d in dates.split(',') if dates else []:
                events.append([datetime.date.fromisoformat(d.strip()).isoformat(),'Podaj stan licznika • '+title])
            if len(events)>16 or len(rows)>=200:raise ValueError()
            rows.append(dict(title=title,owner=owner,cycle=cycle,cents=cents,kind=kind,seller=seller,issuer=issuer,basis=basis,note=note,events=events))
        except (ValueError,InvalidOperation):raise ValueError('Sprawdź wiersz '+str(i)+'.')
    if not rows:raise ValueError('Brak pozycji.')
    return rows

def run(db,f):
    db.execute('create table if not exists catalog(name text primary key, record text not null)')
    if f['op']=='catalog':
        return dict(rows=[json.loads(r[0]) for r in db.execute('select record from catalog order by rowid')])
    rows=parse(f['csv'])
    save=f['op']=='import'
    result=dict(rows=rows,added=0,events=0)
    with db:
        if save:db.execute('begin immediate')
        known={x[0] for x in db.execute('select name from catalog')}
        for r in rows:
            name=r['title'].casefold()
            if name in known:
                r['skip']=True
                continue
            known.add(name)
            result['added']+=1
            if save:db.execute('insert into catalog values(?,?)',(name,json.dumps(r,ensure_ascii=False)))
            for day,title in r['events']:
                if db.execute('select 1 from items where day=? and title=?',(day,title)).fetchone():continue
                result['events']+=1
                if save:db.execute('insert into items(title,day,cents,owner) values(?,?,0,?)',(title,day,r['owner']))
    return result
