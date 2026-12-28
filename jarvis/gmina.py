"""Terminy odbioru odpadów i ostrzeżenia ze strony gminadabrowa.pl. Tylko odczyt."""
import datetime as dt,html,http.cookiejar,json,logging,re,sqlite3,threading,time,urllib.parse,urllib.request as net
from zoneinfo import ZoneInfo
import jarvis

BASE='https://gminadabrowa.pl'
PAGE=BASE+'/6875/harmonogram-odbioru.html'
NEWS=BASE+'/2019/komunikaty-i-ostrzezenia.html'
EVERY={'waste':6*3600,'news':1800}
RETRY=1800
STALE=48*3600
STAMP=r'(\d\d-\d\d-\d{4} \d\d:\d\d:\d\d)'

def region(opts):
    value=str(opts.get('gmina_rejon') or '')
    return int(value) if re.fullmatch('[1-9]',value) else None

def setup(db):
    db.execute('create table if not exists gmina(name text primary key,data text,ok real,due real not null)')

def client():
    opener=net.build_opener(jarvis.NoRedirect,net.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    opener.addheaders=[('User-Agent','JARVIS-Home')]
    def fetch(url,form=None):
        headers={'X-Requested-With':'XMLHttpRequest','Referer':PAGE} if form else {}
        body=urllib.parse.urlencode(form).encode() if form else None
        with opener.open(net.Request(url,body,headers),timeout=10) as r:
            return r.read(2000000).decode('utf-8')
    return fetch

def text(fragment,limit=90):
    fragment=re.sub(r'(?s)<(script|style)\b.*?</\1>',' ',fragment)
    return ' '.join(html.unescape(re.sub('<[^>]+>',' ',fragment)).split())[:limit]

def waste(fetch,number):
    page=fetch(PAGE)
    token=re.search(r'<meta name="csrf-token" content="([^"]+)"',page)
    choices=page.split('id="garbageArea"')[-1].split('</select>')[0]
    # Identyfikatory na stronie bywają zmieniane, numer w nazwie rejonu pozostaje.
    found=[i for i,n in re.findall(r'<option value="(\d+)"[^>]*>(.*?)</option>',choices,re.S) if re.match(r'REJON\s+%d\b'%number,text(n),re.I)]
    if not token or len(found)!=1:raise ValueError('Nie znaleziono rejonu')
    reply=json.loads(fetch(BASE+'/public/request.php',dict(region=found[0],csrf_token=html.unescape(token.group(1)),Action='REGION',PluginName='garbage_collection')))
    pickups=set()
    for x in reply['region']['disposals']:
        for day in (x.get('current_date'),x.get('next_date')):
            if day:pickups.add((dt.date.fromisoformat(day).isoformat(),text(x['name'])))
    if not pickups:raise ValueError('Pusty harmonogram')
    return [dict(day=d,title=t) for d,t in sorted(pickups)]

def news(fetch,known=()):
    links=re.findall(r'<a href="([^"]+)" class="pageOnPageLink">(?:(?!</a>).)*?<h2 class="pageOnPageHeader">(.*?)</h2>',fetch(NEWS),re.S)[:6]
    if not links:raise ValueError('Brak listy komunikatów')
    known={x['url']:x for x in known}
    result=[]
    for url,title in links:
        url=html.unescape(url)
        if not url.startswith(BASE+'/'):continue
        if url not in known:
            valid=re.search('ważny od '+STAMP+' do '+STAMP,text(fetch(url),200000))
            start,end=[dt.datetime.strptime(v,'%d-%m-%Y %H:%M:%S').isoformat() for v in valid.groups()] if valid else (None,None)
            known[url]=dict(url=url,title=text(title).removeprefix('Ostrzeżenie: '),start=start,end=end)
        result.append(known[url])
    return result

def update(db,opts,fetch=None,clock=time.time):
    number=region(opts)
    if not number:return
    with db:setup(db)
    for kind in EVERY:
        name=kind+(str(number) if kind=='waste' else '')
        now=clock()
        # Dwa procesy gunicorn dzielą bazę. Rezerwacja terminu wybiera jeden z nich.
        with db:
            db.execute('insert or ignore into gmina values(?,null,null,0)',(name,))
            if not db.execute('update gmina set due=? where name=? and due<=?',(now+RETRY,name,now)).rowcount:continue
        try:
            session=fetch or client()
            if kind=='waste':data=waste(session,number)
            else:
                old=db.execute('select data from gmina where name=?',(name,)).fetchone()[0]
                data=news(session,json.loads(old) if old else ())
        except Exception as ex:
            logging.warning('Gmina %s: %s',kind,type(ex).__name__)
            continue
        with db:db.execute('update gmina set data=?,ok=?,due=? where name=?',(json.dumps(data,ensure_ascii=False),now,now+EVERY[kind],name))

def view(db,opts,now=None):
    number=region(opts)
    if not number:return None
    setup(db)
    now=now or dt.datetime.now(ZoneInfo('Europe/Warsaw'))
    today,moment=now.date().isoformat(),now.strftime('%Y-%m-%dT%H:%M:%S')
    rows={n:(json.loads(d),ok) for n,d,ok in db.execute('select name,data,ok from gmina where data is not null')}
    pickups,ok=rows.get('waste'+str(number),([],None))
    warnings,heard=rows.get('news',([],None))
    old=lambda t:t is None or now.timestamp()-t>STALE
    return dict(region=number,pickups=[x for x in pickups if x['day']>=today],ready=ok is not None,stale=old(ok),newsStale=old(heard),
        warnings=[dict(title=x['title'],end=x['end']) for x in warnings if x['start'] and x['start']<=moment<=x['end']])

def context(data,today):
    if not data:return ''
    out=['Dzisiaj jest '+today+'.','Odbiór odpadów (rejon '+str(data['region'])+'): '+('; '.join(x['day']+' '+x['title'] for x in data['pickups']) or 'brak danych')+'.']
    if data['stale']:out.append('Terminy odpadów mogą być nieaktualne.')
    out.append('Aktywne ostrzeżenia gminy: '+('brak danych' if data['newsStale'] else '; '.join(x['title']+' do '+x['end'] for x in data['warnings']) or 'brak')+'.')
    return '\n'.join(out)

def worker(path,opts):
    if not region(opts):return
    def tick():
        while True:
            try:
                db=sqlite3.connect(path,timeout=10)
                try:update(db,opts)
                finally:db.close()
            except Exception:logging.exception('Błąd odczytu danych gminy')
            threading.Event().wait(300)
    threading.Thread(target=tick,daemon=True).start()
