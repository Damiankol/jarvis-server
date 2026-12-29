"""Profile-scoped memory. Commands never originate from note contents."""
import json,os,re,time,websocket
import pairing,home
from contextlib import closing

def setup(db):
    for sql in [
        'profiles(id integer primary key autoincrement,name text unique,control integer default 0)',
        'members(phone integer primary key,profile integer)',
        'memory(id integer primary key autoincrement,owner integer,kind text,body text,done integer default 0,created integer)']:
        db.execute('create table if not exists '+sql)

def identity(db,header):
    if not pairing.authorized(db,header):return None
    return db.execute('select p.id,p.name,p.control from profiles p join members m on p.id=m.profile join phones t on t.id=m.phone where t.hash=?',(pairing.digest(header[7:]),)).fetchone()

def clean(s,n):
    if not isinstance(s,str) or not 0<len(s.strip())<=n:raise ValueError()
    return s.strip()

def admin(db,f):
    with db:
        setup(db)
        op=f['op']
        if op=='createProfile':
            name=clean(f['name'],40)
            if any(home.norm(name)==home.norm(x[0]) for x in db.execute('select name from profiles')):return dict(error='Taki profil już istnieje.')
            db.execute('insert into profiles(name) values(?)',(name,))
        if op=='bindProfile':
            phone=int(f['phone']);pid=int(f['profile'])
            if not db.execute('select 1 from phones where id=?',(phone,)).fetchone():raise ValueError()
            if pid and not db.execute('select 1 from profiles where id=?',(pid,)).fetchone():raise ValueError()
            db.execute('delete from members where phone=?',(phone,))
            if pid:db.execute('insert into members values(?,?)',(phone,pid))
        if op=='controlProfile':
            db.execute('update profiles set control=? where id=?',(int(f.get('allow') is True),int(f['profile'])))
        return dict(profiles=db.execute('select id,name,control from profiles').fetchall(),phones=db.execute('select t.id,t.label,m.profile from phones t left join members m on m.phone=t.id').fetchall())

def pipeline(stage,data):
    # The preferred Assist pipeline handles STT and intent in separate runs.
    deadline=time.monotonic()+17
    with closing(websocket.create_connection('ws://supervisor/core/websocket',timeout=5,suppress_origin=True,redirect_limit=0)) as ws:
        def receive():
            left=deadline-time.monotonic()
            if left<=0:raise TimeoutError()
            ws.settimeout(left)
            return json.loads(ws.recv())
        if receive()['type']!='auth_required':raise ValueError()
        ws.send(json.dumps(dict(type='auth',access_token=os.environ['SUPERVISOR_TOKEN'])))
        if receive()['type']!='auth_ok':raise ValueError()
        audio=stage=='stt'
        ws.send(json.dumps(dict(id=1,type='assist_pipeline/run',start_stage=stage,end_stage=stage,input=dict(sample_rate=16000) if audio else dict(text=data))))
        while True:
            msg=receive()
            if msg.get('success') is False:raise ValueError()
            event=msg.get('event',{});kind=event.get('type');d=event.get('data') or {}
            if kind=='run-start' and audio:
                prefix=bytes([d['runner_data']['stt_binary_handler_id']])
                for i in range(0,len(data),4096):ws.send_binary(prefix+data[i:i+4096])
                ws.send_binary(prefix)
            if kind=='stt-end':return clean(d['stt_output']['text'],1000)
            if kind=='intent-end':
                out=d['intent_output']['response']
                return out.get('speech',{}).get('plain',{}).get('speech') or 'Brak odpowiedzi głosowej Assist. Sprawdź stan urządzenia.'
            if kind in ('error','run-end'):raise ValueError()

def add(db,pid,kind,body):
    body=clean(body,1000)
    if kind=='shop' and any(home.norm(body)==home.norm(x[0]) for x in db.execute("select body from memory where kind='shop' and done=0")):return False
    db.execute('insert into memory(owner,kind,body,created) values(?,?,?,?)',(pid,kind,body,int(time.time())))
    return True

def execute(db,header,f,audio=None):
    setup(db)
    who=identity(db,header)
    if not who:return dict(error='Przypisz telefon w HA → JARVIS → Ustawienia → Domownicy.')
    text=''
    if audio is not None:
        try:text=pipeline('stt',audio)
        except Exception:return dict(answer='Nie rozpoznano mowy. Sprawdź STT preferowanego asystenta HA.')
    elif f['op']=='talk':text=clean(f['text'],1000)
    text=re.sub(r'^(?:jarvis|dżarwis|dżarvis|darwis)[, ]+','',text,flags=re.I).strip()
    with db:
        db.execute('begin immediate')
        if identity(db,header)!=who:return dict(error='Zmieniono profil. Spróbuj ponownie.')
        pid,name,control=who
        op=f['op']
        if op=='remember':
            if f['kind'] not in ('note','shared','shop'):raise ValueError()
            add(db,pid,f['kind'],f['body'])
        if op=='forget':
            db.execute('delete from memory where id=? and owner=?',(int(f['id']),pid))
        if op=='checkShop':
            db.execute("update memory set done=? where id=? and kind='shop'",(int(f.get('done') is True),int(f['id'])))
        if op!='talk':
            rows=db.execute("""select m.id,m.kind,m.body,m.done,p.name,m.owner=?,m.created from memory m join profiles p on p.id=m.owner
                where m.owner=? or m.kind in ('shop','shared') order by m.done,m.id desc""",(pid,pid)).fetchall()
            return dict(name=name,control=bool(control),rows=rows)
        t=text.strip(' .!?')
        def match(pattern):return re.fullmatch(pattern+r'[, :]+(.+)',t,re.I|re.S)
        note=r'(?:(?:dodaj|utwórz|zrób) notatkę|(?:zapamiętaj|zapisz|zanotuj)(?: notatkę)?)(?: dla rodziny| prywatnie)?'
        shopping=r'(?:dodaj|dopisz|wrzuć) (?:do zakupów|do listy zakupów|na listę zakupów)'
        if re.fullmatch(note,t,re.I):return dict(answer='Powiedz na przykład: dodaj notatkę, filtr jest w garażu.')
        if re.fullmatch(shopping,t,re.I):return dict(answer='Powiedz na przykład: dodaj mleko do listy zakupów.')
        m=match(note)
        if m:
            shared='dla rodziny' in t[:m.start(1)].casefold()
            add(db,pid,'shared' if shared else 'note',m[1])
            return dict(answer='Zapisano dla rodziny.' if shared else 'Zapisano prywatnie.')
        m=match(shopping) or re.fullmatch(r'(?:dodaj|dopisz|wrzuć) (.+?) (?:do zakupów|do listy zakupów|na listę zakupów)',t,re.I)
        if m:
            items=[s.strip() for s in re.split(r',| i | oraz ',m[1],flags=re.I) if s.strip()]
            count=sum(add(db,pid,'shop',s) for s in items)
            return dict(answer='Dodano do wspólnej listy. Nowe pozycje: '+str(count))
        m=match(r'(?:kupiłem|kupiłam|kupione)')
        if m:
            for i,b in db.execute("select id,body from memory where kind='shop' and done=0"):
                if home.norm(b)==home.norm(m[1]):
                    db.execute('update memory set done=1 where id=?',(i,))
                    return dict(answer='Oznaczono jako kupione.')
            return dict(answer='Nie znaleziono produktu na liście.')
        if home.norm(t) in ('lista zakupow','co kupic','co mamy kupic','przeczytaj liste zakupow','co jest na liscie zakupow'):
            return dict(answer=', '.join(x[0] for x in db.execute("select body from memory where kind='shop' and done=0")) or 'Lista jest pusta.')
        m=match(r'(?:(?:znajdź|szukaj|sprawdź) w notatkach|pamięć|notatki)')
        if m or home.norm(t) in ('moje notatki','przeczytaj notatki'):
            terms=home.norm(m[1]).split() if m else []
            notes=[b for b, in db.execute("select body from memory where (owner=? or kind='shared') and kind!='shop' order by id desc",(pid,)) if all(k in home.norm(b) for k in terms)]
            return dict(answer='. '.join(notes[:3]) or 'Nie znaleziono notatki.')
        m=match(r'(?:odczytaj encję|encja)')
        if m:
            cards,_=home.read(dict(lamp=os.getenv('LIGHT_ID'),temperature=os.getenv('TEMP_ID'),allow_light=False),True)
            return dict(answer=home.lookup(cards,m[1]))
        if re.match(r'^(?:zapamiętaj|zanotuj|zapisz|notatki|pamięć|dodaj do zakupów|dopisz do zakupów)\b',t,re.I):
            return dict(answer='Podaj treść po poleceniu, np. Zapamiętaj: filtr jest w garażu.')
        if not control:return dict(answer='Sterowanie Assist jest wyłączone dla tego profilu.')
    # Never send notes or shopping records to the control agent.
    try:return dict(answer=pipeline('intent',text))
    except Exception:return dict(answer='Brak potwierdzenia z Assist. Sprawdź stan przed ponowieniem.')
