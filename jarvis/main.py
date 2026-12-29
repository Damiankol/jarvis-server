import os,json,sqlite3,html,datetime,secrets,urllib.parse,jarvis
from pathlib import Path
root=Path(os.getenv('JARVIS_DATA','/data'))
opts=json.loads((root/'options.json').read_text())
os.environ.update(HA_URL='http://supervisor/core',ALLOW_LAN_HTTP='yes',HA_TOKEN=os.environ['SUPERVISOR_TOKEN'],PHONE_TOKEN=opts['phone_token'],GEMINI_KEY=opts['gemini_key'],GEMINI_MODEL=opts['model'],LIGHT_ID=opts['lamp'],TEMP_ID=opts['temperature'],ENABLE_LIGHT='yes' if opts['allow_light'] else 'no')
import assistant,gmina,home,layout,invoices,documents,reminders,finance,integrations,hmac,pairing,catalog
dashboard=Path(__file__).with_name('dashboard.html').read_text()
if os.getenv('JARVIS_SCHEDULER')=='1':
 finance.worker(root/'jarvis.db')
 gmina.worker(root/'jarvis.db',opts)
def app(e,start):
 path=e['PATH_INFO']

 def send(obj,code='200 OK',web=False):
  start(code,[('Content-Type',('text/html' if web else 'application/json')+'; charset=utf-8'),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src data: blob:; base-uri 'none'")])
  return [(obj if web else json.dumps(obj,ensure_ascii=False)).encode()]
 ingress=e.get('REMOTE_ADDR')=='172.30.32.2'
 token=jarvis.get('PHONE_TOKEN')
 header=e.get('HTTP_AUTHORIZATION','')
 db=sqlite3.connect(root/'jarvis.db',timeout=6)
 try:
  pairing.setup(db)
  if path=='/sync' and header.startswith('Pair ') and e['REQUEST_METHOD']=='POST':
   value=pairing.redeem(db,header)
   if value:return send({'token':value})
   return send({'error':'Kod nieaktywny'},'403 Forbidden')
  paired=pairing.authorized(db,header)
  if path=='/voice' and paired and e['REQUEST_METHOD']=='POST':
   n=int(e.get('CONTENT_LENGTH') or 0)
   if not 2400<=n<=256000 or n%2:return send(dict(answer='Nieprawidłowe nagranie.'),'400 Bad Request')
   session=e.get('HTTP_X_JARVIS_SESSION','')
   if session and len(session)<=32:return send(assistant.dialogue(db,header,e['wsgi.input'].read(n),session))
   result=assistant.execute(db,header,{'op':'talk'},e['wsgi.input'].read(n))
   return send(dict(answer=result.get('answer') or result.get('error')))
  if path in ('/voice','/status'):return jarvis.app(e,start,paired)
  phone=path=='/sync' and (paired or (len(token)>=32 and hmac.compare_digest(header.encode(),('Bearer '+token).encode())))
  if not (ingress or phone):return send({'error':'Odmowa dostępu'},'403 Forbidden')
  with db:
   db.execute('create table if not exists items(id integer primary key autoincrement, title text, day text, cents integer, owner text, done integer default 0)')
   db.execute('create table if not exists config(id integer primary key, secret text)')
   db.execute('insert or ignore into config values(1,?)',(secrets.token_hex(24),))
   db.execute('create table if not exists requests(uid text primary key)')
   key=db.execute('select secret from config').fetchone()[0]
  if ingress and e['REQUEST_METHOD']=='GET' and path in ('','/'):
   return send(dashboard.replace('__CSRF__',key),web=True)
  if e['REQUEST_METHOD']!='POST' or path!='/sync':return send({},'404 Not Found')
  n=int(e.get('CONTENT_LENGTH') or 0)
  if not 0<n<(6800000 if ingress or paired else 8192):raise ValueError()
  f=json.loads(e['wsgi.input'].read(n))
  if not isinstance(f,dict):raise ValueError()
  if not phone and f.get('key')!=key:return send({'error':'Odśwież panel'},'403 Forbidden')
  op=f.get('op')
  scope=1
  if paired:
   device=db.execute('select id from phones where hash=?',(pairing.digest(header[7:]),)).fetchone()
   if not device:return send(dict(error='Telefon odłączony'),'403 Forbidden')
   scope=-device[0]
  if op=="wanas":
   if phone and not paired:return send({"error":"Sparuj urządzenie przez QR."},"403 Forbidden")
   from wanas import snapshot
   return send(snapshot(opts))
  personal={'phoneEdit':'layoutEdit','phoneSave':'layoutSave','phonePreview':'panelPreview'}
  if op in personal:
   if not paired:return send(dict(error='Sparuj telefon przez QR.'),'403 Forbidden')
   return send(home.run(db,dict(f,op=personal[op]),opts,scope))
  if op in ('profiles','bindProfile','createProfile','controlProfile'):
   if phone or not ingress:return send(dict(error='Wymagany panel HA'),'403 Forbidden')
   return send(assistant.admin(db,f))
  if op in ('memory','remember','forget','checkShop','talk'):
   if not paired:return send(dict(error='Sparuj telefon kodem QR.'),'403 Forbidden')
   return send(assistant.execute(db,header,f))
  if op=='lampSet' and paired:
   assistant.setup(db)
   member=assistant.identity(db,header)
   if not member or not member[2]:return send(dict(error='Brak zgody na sterowanie w profilu.'),'403 Forbidden')
  if op in ("tiles","tilesSave","tilesList","lampSet","layoutEdit","layoutSave","panelPreview","series","entities","entityRead"):
   if op=='series' and not ingress:
    with db:shown={x['id'] for b in layout.load(db,scope)['blocks'] if b['kind']=='panel' for x in b['items']}
    if not paired or not isinstance(f.get('ids'),list) or not all(isinstance(i,str) and i in shown for i in f['ids']):return send({"error":"Encja nie jest na ekranie Dom"},"403 Forbidden")
   if not ((ingress and not phone) or (paired and op in ("tiles","lampSet","series","entities","entityRead"))):return send({"error":"Wymagany panel HA lub parowanie QR"},"403 Forbidden")
   return send(home.run(db,f,opts,scope))
  if op in ('scan','photo','forgetPhoto','invoice','match','previewPdf') or f.get('photo'):
   if not (paired or (ingress and not phone)):return send({'error':'Sparuj urządzenie kodem QR.'},'403 Forbidden')
   if op in ('scan','previewPdf'):
    try:
     if op=='previewPdf':return send(documents.pdf_page(documents.clean(f['photo']),int(f.get('page',0))))
     return send(documents.analyze(f['photo']))
    except ValueError as ex:return send(dict(error=str(ex)))
   if op in ('photo','forgetPhoto'):
    with db:
     documents.setup(db)
     if op=='forgetPhoto':
      db.execute('delete from documents where item=?',(int(f['id']),))
      return send({'removed':True})
     row=db.execute('select photo from documents where item=?',(int(f['id']),)).fetchone()
     if row and row[0].startswith(b'%PDF-'):return send(documents.pdf_page(row[0],int(f.get('page',0))))
     return send({'photo':documents.encode(row[0])} if row else {'error':'Brak załącznika.'})
  elif n>=(131072 if ingress and not phone else 8192):raise ValueError()
  if op in ('rule','rules','dropRule'):
   if not ingress or phone:return send({'error':'Tylko panel HA'},'403 Forbidden')
   with db:
    db.execute('begin immediate')
    reminders.setup(db)
    return send(reminders.manage(db,f))
  if op=='poll' and not paired:return send({'error':'Wymagane parowanie QR'},'403 Forbidden')
  if op in ('preview','import','catalog'):
   if not ingress or phone or f.get('key')!=key:return send({'error':'Tylko panel HA'},'403 Forbidden')
   try:return send(catalog.run(db,f))
   except ValueError as ex:return send({'error':str(ex)})
   except catalog.csv.Error:return send({'error':'Nieprawidłowy format CSV'})
  if op in ('invite','cancel','revoke','devices'):
   if not ingress or phone or f.get('key')!=key:return send({'error':'Tylko panel HA'},'403 Forbidden')
   return send(pairing.manage(db,f))
  if op=='diagnostics':return send(jarvis.diagnostics())
  if op in ('ask','mcp','status'):
   try:
    if op=='status':msg=jarvis.action('status')
    else:
     ctx=integrations.snapshot(opts) if op=='mcp' or f.get('share') is True else ''
     if op=='ask' and f.get('share') is True:
      with db:ctx+='\n'+gmina.context(gmina.view(db,opts),finance.today().isoformat())
     msg=ctx if op=='mcp' else integrations.answer(str(f['text'])[:500],ctx)
   except Exception:
    return send({'error':'Sprawdź połączenie i uprawnienia. Przetestuj MCP osobno oraz sprawdź konfigurację Gemini.'})
   return send({'answer':msg})
  with db:
   finance.setup(db)
   reminders.setup(db)
   documents.setup(db)
   now=finance.today()
   if op=='match':return send(dict(choices=invoices.matches(db,f)))
   if op=='invoice':
    error=invoices.save(db,f)
    if error:return send(dict(error=error))
   elif op=='add':
    uid=f['uid']
    if not isinstance(uid,str) or not 8<=len(uid)<=64:raise ValueError()
    day=datetime.date.fromisoformat(f['day']).isoformat()
    title=f['title'].strip()
    cents=f['cents']
    valid_owner=f['owner'] in ['Osoba 1','Osoba 2','Oboje']
    if not valid_owner:
     valid_owner=any(r['owner']==f['owner'] for r in catalog.run(db,{'op':'catalog'})['rows'])
    if not 0<len(title)<=90 or not valid_owner or type(cents)!=int or not 0<=cents<=999999999:raise ValueError()
    repeat=f.get('repeat',0)
    if type(repeat)!=int or repeat not in (0,1,3,6,12):raise ValueError()
    if repeat and not db.execute('select 1 from requests where uid=?',(uid,)).fetchone():
     if not cents or f.get('birthday'):raise ValueError()
     if finance.month(datetime.date.fromisoformat(day))<finance.month(now):return send(dict(error='Wybierz pierwszy termin w bieżącym lub przyszłym miesiącu.'))
     if any(n.casefold()==title.casefold() for n, in db.execute('select title from plans where active=1')):return send(dict(error='Taki cykl już istnieje. Sprawdź Harmonogramy w Opłatach.'))
     if db.execute("select 1 from items where title=? collate nocase and substr(day,1,7)=? and cents>0",(title,day[:7])).fetchone():return send(dict(error='W tym miesiącu istnieje już taka opłata. Wybierz kolejny miesiąc.'))
     if f.get('notify') and not paired:return send(dict(error='Przypomnienia telefonu wymagają parowania QR.'))
    if db.execute('insert or ignore into requests values(?)',(uid,)).rowcount:
     if repeat:
      finance.change(db,dict(op='plan',anchor=day,title=title,owner=f['owner'],step=repeat,cents=cents),now)
      if f.get('notify'):
       for kind,days in [('bill',[0,1,3]),('late',[1])]:
        reminders.manage(db,dict(op='rule',kind=kind,days=days,clock='08:00',targets=[-scope],title=title))
     cur=db.execute('insert into items(title,day,cents,owner) values(?,?,?,?)',(title,day,cents,f['owner']))
     if f.get('photo'):db.execute('insert into documents values(?,?)',(cur.lastrowid,documents.clean(f['photo'])))
     if f.get('birthday'):
      if cents:raise ValueError()
      db.execute('insert into birthdays values(?,?)',(cur.lastrowid,day))
   elif op=='birthday':
    if not db.execute('select 1 from items where id=? and cents=0 and done=0',(f['id'],)).fetchone():raise ValueError()
    if f['active']:db.execute('insert or ignore into birthdays select id,day from items where id=?',(f['id'],))
    else:db.execute('delete from birthdays where item=?',(f['id'],))
   elif op in ('set','plan','pause'):
    if op=='set':
     current=db.execute('select day,cents,done,paid,payer from items where id=?',(f['id'],)).fetchone()
     if not current:raise ValueError()
     if ('expected' in f and f['expected']!=list(current)) or ('expected' not in f and current[2] and f.get('done') and 'payer' in f):
      return send(dict(error='Wpis zmienił się na innym urządzeniu. Zamknij formularz i odśwież dane.'))
    finance.change(db,f,now)
   elif op not in ('list','poll'):raise ValueError()
   reminders.roll(db,now)
   summary=finance.generate(db,now)
   if op=='poll':
    device=db.execute('select id from phones where hash=?',(pairing.digest(header[7:]),)).fetchone()
    if not device:return send({},'403 Forbidden')
    return send(reminders.poll(db,device[0],summary,waste=(gmina.view(db,opts) or {}).get('pickups',())))
   town=gmina.view(db,opts)
   board=layout.load(db,scope) if paired or not phone else None
  db.row_factory=sqlite3.Row
  return send(dict(**summary,gmina=town,layout=board,plans=[dict(r) for r in db.execute('select * from plans')],people=sorted({r['owner'] for r in catalog.run(db,{'op':'catalog'})['rows']}),items=[dict(x) for x in db.execute('select id,title,day,cents,owner,done,paid,payer,exists(select 1 from birthdays where item=items.id) as birthday,exists(select 1 from documents where item=items.id) as attached from items order by done,day,id')],gemini=bool(opts['gemini_key']),phone=len(token)>=32 or bool(db.execute("select 1 from phones limit 1").fetchone())))
 except (ValueError,TypeError,KeyError,AttributeError,OverflowError):return send({'error':'Niepoprawne dane'},'400 Bad Request')
 finally:db.close()
