"""Profile-scoped memory. Commands never originate from note contents."""
import secrets,json,os,re,time,websocket
import pairing,home
from contextlib import closing

def setup(db):
    for sql in [
        'profiles(id integer primary key autoincrement,name text unique,control integer default 0)',
        'members(phone integer primary key,profile integer)',
        'needs(item integer primary key,state text,actor integer,rev integer)',
        'shopping_store(item integer primary key, label text not null)',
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

def pipeline(stage,data,context=None):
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
        req=dict(id=1,type='assist_pipeline/run',start_stage=stage,end_stage=stage,input=dict(sample_rate=16000) if audio else dict(text=data))
        if not audio and context and context.get('assist'):req['conversation_id']=context['assist']
        ws.send(json.dumps(req))
        while True:
            msg=receive()
            if msg.get('success') is False:raise ValueError()
            event=msg.get('event',{});kind=event.get('type');d=event.get('data') or {}
            if not audio and context is not None and kind in ('run-start','intent-end'):
                cid=d.get('conversation_id') or (d.get('intent_output') or {}).get('conversation_id')
                if cid:context['assist']=cid
            if kind=='run-start' and audio:
                prefix=bytes([d['runner_data']['stt_binary_handler_id']])
                for i in range(0,len(data),4096):ws.send_binary(prefix+data[i:i+4096])
                ws.send_binary(prefix)
            if kind=='stt-end':return clean(d['stt_output']['text'],1000)
            if kind=='intent-end':
                out=d['intent_output']['response']
                return out.get('speech',{}).get('plain',{}).get('speech') or 'Brak odpowiedzi głosowej Assist. Sprawdź stan urządzenia.'
            if kind in ('error','run-end'):raise ValueError()

def shop_name(value):
    if not value:return ''
    value=clean(value,48)
    aliases={'lidla':'Lidl','lidl':'Lidl','lidlu':'Lidl','biedronka':'Biedronka','biedronki':'Biedronka','biedronce':'Biedronka','aldi':'Aldi','kaufland':'Kaufland','kauflandu':'Kaufland','kauflandzie':'Kaufland','zabce':'Żabka','zabki':'Żabka','zabka':'Żabka'}
    if not home.norm(value):raise ValueError()
    return aliases.get(home.norm(value),value)

def pending(db,missing=False):
    return db.execute("""select m.id,m.body,coalesce(s.label,'') from memory m left join shopping_store s on s.item=m.id
        left join needs n on n.item=m.id where m.kind='shop' and m.done=0 and coalesce(n.state,'active')!='paused'
        and (?=0 or n.state='missing') order by m.id""",(int(missing),)).fetchall()

def change_need(db,pid,item,state,rev=None):
    if state not in ('active','missing','paused','bought'):raise ValueError()
    row=db.execute("""select m.body,coalesce(s.label,''),coalesce(n.rev,0) from memory m
        left join shopping_store s on s.item=m.id left join needs n on n.item=m.id where m.id=? and m.kind='shop'""",(item,)).fetchone()
    if not row or (rev is not None and row[2]!=rev):
        return 'Lista się zmieniła. Sprawdź aktualny stan produktu.'
    if state in ('active','missing') and any(i!=item and home.norm(b)==home.norm(row[0]) and home.norm(loc)==home.norm(row[1]) for i,b,loc in pending(db)):
        return 'Produkt już jest na aktywnej liście w tym sklepie.'
    db.execute('update memory set done=? where id=?',(int(state=='bought'),item))
    db.execute('insert or replace into needs values(?,?,?,?)',(item,state,pid,row[2]+1))
    return ''

def add(db,pid,kind,body,store=''):
    body=clean(body,1000)
    if kind=='shop':
        store=shop_name(store)
        if any(home.norm(body)==home.norm(b) and home.norm(store)==home.norm(loc) for _,b,loc in pending(db)):return False
        if store:
            store=next((x for x, in db.execute('select distinct label from shopping_store') if home.norm(x)==home.norm(store)),store)
    item=db.execute('insert into memory(owner,kind,body,created) values(?,?,?,?)',(pid,kind,body,int(time.time()))).lastrowid
    if kind=='shop' and store:db.execute('insert into shopping_store values(?,?)',(item,store))
    return True

def dialogue(db,header,audio,token):
    # One-use continuation bound to a paired phone and its current profile.
    setup(db)
    who=identity(db,header)
    if not who:return dict(answer='Przypisz telefon do profilu w ustawieniach JARVIS.')
    phone=pairing.digest(header[7:])
    ctx={}
    with db:
        db.execute('create table if not exists turns(key text primary key, phone text, profile integer, expires real, data text)')
        db.execute('delete from turns where expires<=?',(time.time(),))
        if token!='start':
            row=db.execute('select data from turns where key=? and phone=? and profile=?',(pairing.digest(token),phone,who[0])).fetchone()
            if not row:return dict(answer='Sesja wygasła. Zacznij nową rozmowę.')
            ctx=json.loads(row[0])
        db.execute('delete from turns where phone=?',(phone,))
    result=execute(db,header,{'op':'talk'},audio,ctx,who)
    if 'error' in result:return dict(answer=result['error'])
    if ctx.get('end') or identity(db,header)!=who:return result
    key=secrets.token_hex(16)
    with db:
        db.execute('insert into turns values(?,?,?,?,?)',(pairing.digest(key),phone,who[0],time.time()+150,json.dumps(ctx)))
    return dict(result,session=key)

def execute(db,header,f,audio=None,ctx=None,expected=None):
    setup(db)
    who=identity(db,header)
    if not who:return dict(error='Przypisz telefon w HA → JARVIS → Ustawienia → Domownicy.')
    if expected and expected!=who:return dict(error='Zmieniono profil.')
    text=''
    if audio is not None:
        try:text=pipeline('stt',audio)
        except Exception:
            if ctx is not None:ctx['end']=True
            return dict(answer='Nie rozpoznano mowy. Sprawdź STT preferowanego asystenta HA.')
    elif f['op']=='talk':text=clean(f['text'],1000)
    text=re.sub(r'^(?:jarvis|dżarwis|dżarvis|darwis)[, ]+','',text,flags=re.I).strip()
    with db:
        db.execute('begin immediate')
        if identity(db,header)!=who:return dict(error='Zmieniono profil. Spróbuj ponownie.')
        pid,name,control=who
        op=f['op']
        notice=''
        if op=='remember':
            if f['kind'] not in ('note','shared','shop'):raise ValueError()
            if not add(db,pid,f['kind'],f['body'],f.get('store','')):notice='Produkt już jest na liście.'
        if op=='forget':
            if db.execute('delete from memory where id=? and owner=?',(int(f['id']),pid)).rowcount:
                db.execute('delete from needs where item=?',(int(f['id']),))
                db.execute('delete from shopping_store where item=?',(int(f['id']),))
        if op=='checkShop':
            notice=change_need(db,pid,int(f['id']),f.get('state','bought' if f.get('done') is True else 'active'),f.get('rev'))
        if op!='talk':
            rows=db.execute("""select m.id,m.kind,m.body,m.done,p.name,m.owner=?,m.created,coalesce(s.label,''),coalesce(n.state,case when m.done=1 then 'bought' else 'active' end),coalesce(q.name,''),coalesce(n.rev,0)
                from memory m join profiles p on p.id=m.owner left join shopping_store s on s.item=m.id
                left join needs n on n.item=m.id left join profiles q on q.id=n.actor
                where m.owner=? or m.kind in ('shop','shared') order by m.done,m.id desc""",(pid,pid)).fetchall()
            return dict(name=name,control=bool(control),rows=rows,notice=notice)
        t=text.strip(' .!?')
        def match(pattern):return re.fullmatch(pattern+r'[, :]+(.+)',t,re.I|re.S)
        store=''
        if ctx is not None:
            last_store=ctx.pop('store','')
            topic=ctx.pop('topic',None)
            note_id=ctx.pop('note',None)
            if home.norm(t) in ('koniec','stop','zakoncz','koniec rozmowy','zakoncz rozmowe','przestan sluchac','to wszystko','dziekuje to wszystko'):
                ctx['end']=True
                return dict(answer='Rozmowa zakończona.')
            extra=match(r'(?:i jeszcze|dodaj jeszcze|dopisz jeszcze)')
            if topic=='shop' and extra:
                store=last_store
                t='Dodaj do zakupów '+extra[1]
            append=match(r'(?:dopisz do (?:tej )?notatki|dopisz do niej)')
            if append:
                row=db.execute("select body from memory where id=? and owner=? and kind in ('note','shared')",(note_id,pid)).fetchone()
                if not row:return dict(answer='Nie mam ostatniej notatki w tej rozmowie.')
                body=row[0]+'. '+append[1]
                if len(body)>1000:return dict(answer='Notatka jest za długa.')
                db.execute('update memory set body=? where id=? and owner=?',(body,note_id,pid))
                ctx['note']=note_id
                return dict(answer='Dopisano do notatki.')
        note=r'(?:(?:dodaj|utwórz|zrób) notatkę|(?:zapamiętaj|zapisz|zanotuj)(?: notatkę)?)(?: dla rodziny| prywatnie)?'
        shopping=r'(?:dodaj|dopisz|wrzuć) (?:do zakupów|do listy zakupów|na listę zakupów)'
        if re.fullmatch(note,t,re.I):return dict(answer='Powiedz na przykład: dodaj notatkę, filtr jest w garażu.')
        if re.fullmatch(shopping,t,re.I):return dict(answer='Powiedz na przykład: dodaj mleko do listy zakupów.')
        m=match(note)
        if m:
            shared='dla rodziny' in t[:m.start(1)].casefold()
            add(db,pid,'shared' if shared else 'note',m[1])
            if ctx is not None:ctx['note']=db.execute('select last_insert_rowid()').fetchone()[0]
            return dict(answer='Zapisano dla rodziny.' if shared else 'Zapisano prywatnie.')
        # Parse named stores only in shopping commands, after the note branch.
        suffix=re.fullmatch(r'(.+?) (?:w sklepie |do sklepu |(?:w |do )(?=lidlu?$|lidla$|biedronce$|biedronki$|aldi$|kauflandzie$|kauflandu$|żabce$|żabki$))(.{1,48})',t,re.I)
        command=t
        if suffix and re.match(r'^(?:dodaj|dopisz|wrzuć|kupiłem|kupiłam|kupione|zabrakło|nie było|czego |co |lista |przeczytaj )',t,re.I):
            command=suffix[1]
            store=shop_name(suffix[2])
        def remember_shop():
            if ctx is not None:ctx.update(topic='shop',store=store)
        m=re.fullmatch(shopping+r'[, :]+(.+)',command,re.I) or re.fullmatch(r'(?:dodaj|dopisz|wrzuć) (.+?) (?:do zakupów|do listy zakupów|na listę zakupów)',command,re.I)
        named=re.fullmatch(r'(?:dodaj|dopisz|wrzuć) (?:do |na listę )(Lidla|Lidl|Biedronki|Biedronka|Aldi|Kauflandu|Żabki)[, :]+(.+)',command,re.I)
        short=re.fullmatch(r'(?:dodaj|dopisz|wrzuć) (.+)',command,re.I) if suffix else None
        if named or m or short:
            if named:store=shop_name(named[1])
            body=named[2] if named else (m or short)[1]
            items=[s.strip() for s in re.split(r',| i | oraz ',body,flags=re.I) if s.strip()]
            remember_shop()
            count=sum(add(db,pid,'shop',s,store) for s in items)
            return dict(answer=('Lista '+store+'. ' if store else 'Dodano do wspólnej listy. ')+'Nowe pozycje: '+str(count))
        unavailable=re.fullmatch(r'(?:zabrakło|nie było)[, :]+(.+)',command,re.I)
        m=unavailable or re.fullmatch(r'(?:kupiłem|kupiłam|kupione)[, :]+(.+)',command,re.I)
        if m:
            selected=[]
            for product in re.split(r', | i | oraz ',m[1],flags=re.I):
                value=home.norm(product)
                choices=[(i,home.norm(b)) for i,b,loc in pending(db) if not store or home.norm(store)==home.norm(loc)]
                matches=[i for i,b in choices if b==value]
                if not matches and unavailable:
                    base={'masla':'maslo','mleka':'mleko','chleba':'chleb','sera':'ser'}.get(value)
                    matches=[i for i,b in choices if b==base]
                if len(matches)>1:return dict(answer='Produkt jest w kilku sklepach. Powtórz polecenie z nazwą sklepu.')
                if not matches:return dict(answer='Nie znaleziono produktu na liście. Nie zmieniono zakupów.')
                selected.extend(matches)
            for item in set(selected):change_need(db,pid,item,'missing' if unavailable else 'bought')
            return dict(answer='Zaznaczono braki. Nadal są do kupienia.' if unavailable else 'Oznaczono jako kupione.')
        missing=home.norm(command) in ('czego zabraklo','czego brakuje','czego nie bylo','co nie zostalo kupione')
        if missing or home.norm(command) in ('co jeszcze kupic','co jeszcze trzeba kupic','co zostalo do kupienia','co jeszcze zostalo do kupienia','lista zakupow','co kupic','co mamy kupic','co kupujemy','przeczytaj liste zakupow','co jest na liscie zakupow'):
            remember_shop()
            return dict(answer=', '.join(b if store or not loc else b+' ('+loc+')' for _,b,loc in pending(db,missing) if not store or home.norm(store)==home.norm(loc)) or 'Lista jest pusta.')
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
    try:return dict(answer=pipeline('intent',text) if ctx is None else pipeline('intent',text,ctx))
    except Exception:
        if ctx is not None:ctx['end']=True
        return dict(answer='Brak potwierdzenia z Assist. Sprawdź stan przed ponowieniem.')
