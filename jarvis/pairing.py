import hashlib,secrets,time,re,json,segno
from urllib.parse import urlsplit
def digest(token):return hashlib.sha256(token.encode()).hexdigest()
def setup(db):
    with db:
        db.execute('create table if not exists phones(id integer primary key autoincrement, label text not null, created integer not null, hash text unique not null)')
        db.execute('create table if not exists invite(id integer primary key, label text not null, expires integer not null, hash text not null)')
def authorized(db,header):
    return bool(re.fullmatch('Bearer [a-zA-Z0-9_-]{43}',header) and db.execute('select 1 from phones where hash=?',(digest(header[7:]),)).fetchone())
def redeem(db,header):
    if not re.fullmatch('Pair [a-zA-Z0-9_-]{43}',header):return None
    with db:
        db.execute('begin immediate')
        item=db.execute('select label from invite where id=1 and hash=? and expires>?',(digest(header[5:]),int(time.time()))).fetchone()
        if not item:return None
        token=secrets.token_urlsafe(32)
        db.execute('delete from invite')
        db.execute('insert into phones(label,created,hash) values(?,?,?)',(item[0],int(time.time()),digest(token)))
        return token
def manage(db,f):
    op=f['op']
    out={}
    with db:
        if op=='invite':
            url=f['url'].strip().rstrip('/')
            label=f['label'].strip()
            if not (1<=len(label)<=40 and len(url)<220 and re.fullmatch(r'https://[a-zA-Z0-9.-]+(:[0-9]{1,5})?',url) and urlsplit(url).hostname and urlsplit(url).port!=0):raise ValueError()
            secret=secrets.token_urlsafe(32)
            qr=segno.make_qr(json.dumps(dict(jarvis=1,url=url,pair=secret),separators=(',',':')),error='m')
            out['grid']=[''.join(map(str,row)) for row in qr.matrix]
            db.execute('insert or replace into invite values(1,?,?,?)',(label,int(time.time())+120,digest(secret)))
        elif op=='cancel':db.execute('delete from invite')
        elif op=='revoke':db.execute('delete from phones where id=?',(int(f['id']),))
        row=db.execute('select expires from invite').fetchone()
        out['remaining']=max(0,row[0]-int(time.time())) if row else 0
        out['devices']=db.execute('select id,label,created from phones order by id desc').fetchall()
    return out
