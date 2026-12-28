import os,json,sqlite3,html,datetime,secrets,urllib.parse,jarvis
from pathlib import Path
from decimal import Decimal
root=Path(os.getenv('JARVIS_DATA','/data'))
opts=json.loads((root/'options.json').read_text())
os.environ.update(HA_URL='http://supervisor/core',ALLOW_LAN_HTTP='yes',HA_TOKEN=os.environ['SUPERVISOR_TOKEN'],PHONE_TOKEN=opts['phone_token'],GEMINI_KEY=opts['gemini_key'],GEMINI_MODEL=opts['model'],LIGHT_ID=opts['lamp'],TEMP_ID=opts['temperature'],ENABLE_LIGHT='yes' if opts['allow_light'] else 'no')
def app(e,start):
 if e['PATH_INFO'] in ('/voice','/status'):return jarvis.app(e,start)
 def send(s,code='200 OK'):
  start(code,[('Content-Type','text/html; charset=utf-8'),('Cache-Control','no-store'),('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'")])
  return [s.encode()]
 if e.get('REMOTE_ADDR')!='172.30.32.2':return send('Tylko przez Home Assistant','403 Forbidden')
 db=sqlite3.connect(root/'jarvis.db',timeout=6)
 try:
  with db:
   db.execute('create table if not exists items(id integer primary key autoincrement, title text, day text, cents integer, owner text, done integer default 0)')
   db.execute('create table if not exists config(id integer primary key, secret text)')
   db.execute('insert or ignore into config values(1,?)',(secrets.token_hex(24),))
   key=db.execute('select secret from config').fetchone()[0]
  if e['REQUEST_METHOD']=='POST':
   try:
    n=int(e.get('CONTENT_LENGTH') or 0)
    if not 0<n<4096:raise ValueError()
    f=dict(urllib.parse.parse_qsl(e['wsgi.input'].read(n).decode()))
    if f.get('key')!=key:return send('Odśwież panel','403 Forbidden')
    with db:
     if 'id' in f:
      db.execute('update items set done=? where id=?',(int(f['done'])%2,int(f['id'])))
     else:
      day=datetime.date.fromisoformat(f['day']).isoformat()
      name=f['title'].strip()
      if not 0<len(name)<=90 or f['owner'] not in ['Osoba 1','Osoba 2','Oboje']:raise ValueError()
      amount=Decimal(f.get('amount','0').replace(',','.'))*100
      if not 0<=amount<=999999999 or int(amount)!=amount:raise ValueError()
      db.execute('insert into items(title,day,cents,owner) values(?,?,?,?)',(name,day,int(amount),f['owner']))
   except Exception:return send('Sprawdź dane i wróć do formularza.','400 Bad Request')
   start('303 See Other',[('Location','./')]);return [b'']
  items=db.execute('select * from items order by done,day,id').fetchall()
  token=f'<input type=hidden name=key value="{key}">'
  total=sum(x[3] for x in items if not x[5])
  money=lambda x: f'{x//100},{x%100:02d} zł'
  page=f'''<!doctype html><html lang=pl><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>JARVIS</title>
  <style>body{{background:#071526;color:#ecfeff;font:16px system-ui;max-width:560px;margin:auto;padding:20px}}h2,small{{color:#6beafa}}article,form{{background:#102943;padding:15px;margin:12px 0;border-radius:16px;overflow-wrap:anywhere}}input,select,button{{box-sizing:border-box;width:100%;margin:5px 0 12px;padding:12px;border:0;border-radius:9px;font:inherit}}button{{background:#6beafa;color:#09253a;font-weight:600;margin-bottom:0}}</style>
  <h2>J A R V I S　/　DOM</h2><small>OTWARTE OPŁATY • WSZYSTKIE TERMINY</small><h1>{money(total)}</h1>
  <details><summary>＋ Dodaj opłatę lub wydarzenie</summary>
  <form method=post>{token}Nazwa<input name=title required maxlength=90>Data<input type=date required name=day>Kwota w zł • pusta dla wydarzeń<input name=amount type=number min=0.01 step=0.01 max=9999999.99>Odpowiada<select name=owner><option>Oboje</option><option>Osoba 1</option><option>Osoba 2</option></select><button>Zapisz</button></form></details>'''
  for i,t,d,a,o,b in items:
   page+=f'<form method=post>{token}<input type=hidden name=id value={i}><small>{d} · {o}</small><h3>{html.escape(t)}</h3>{money(a) if a else "Wydarzenie"} {"✓" if b else ""}<button name=done value={1-b}>{"Przywróć" if b else "Opłacono" if a else "Wykonano"}</button></form>'
  return send(page if items else page+'<p>Brak wpisów. Dodaj pierwszy termin.</p>')
 finally:db.close()
