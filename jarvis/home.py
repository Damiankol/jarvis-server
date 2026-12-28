import json,time,threading,datetime
import jarvis,layout,re
from zoneinfo import ZoneInfo
lock=threading.Lock()
cache=None
classes={'temperature':'Temperatura','humidity':'Wilgotność','power':'Moc','energy':'Energia','battery':'Bateria','carbon_dioxide':'CO₂','pm25':'PM2.5','pressure':'Ciśnienie','illuminance':'Światło','aqi':'Jakość powietrza','water':'Woda','gas':'Gaz','monetary':'Koszt'}
binary={'smoke':'Dym','gas':'Gaz','carbon_monoxide':'Czad','moisture':'Zalanie','door':'Drzwi','window':'Okno','garage_door':'Garaż','opening':'Otwarcie','battery':'Bateria','problem':'Problem','motion':'Ruch','occupancy':'Obecność'}
weather={'sunny':'Słonecznie','cloudy':'Pochmurno','partlycloudy':'Częściowe zachmurzenie','rainy':'Deszcz','pouring':'Ulewa','snowy':'Śnieg','clear-night':'Pogodna noc','fog':'Mgła','windy':'Wiatr','lightning':'Burza','lightning-rainy':'Burza z deszczem'}
plain={'on':'Włączone','off':'Wyłączone','home':'W domu','not_home':'Poza domem','locked':'Zamknięty','unlocked':'Otwarty','playing':'Odtwarza','paused':'Pauza','idle':'Bezczynny','cleaning':'Sprząta','docked':'W stacji','above_horizon':'Nad horyzontem','below_horizon':'Pod horyzontem','active':'Aktywny'}
domains={'sensor':'Czujnik','binary_sensor':'Czujnik','switch':'Przełącznik','input_boolean':'Przełącznik','input_number':'Liczba','number':'Liczba','counter':'Licznik','input_select':'Wybór','select':'Wybór','person':'Osoba','device_tracker':'Lokalizacja','fan':'Wentylator','lock':'Zamek','vacuum':'Odkurzacz','media_player':'Multimedia','humidifier':'Nawilżacz','water_heater':'Podgrzewacz','sun':'Słońce','timer':'Minutnik'}
def finite(v):
    try:v=float(v)
    except (ValueError,TypeError):return None
    return v if v==v and abs(v)<1e15 else None

def generic(e):
    # Encje spoza automatycznego doboru. Widoczne tylko po świadomym dodaniu do okienka.
    key=e['entity_id'];domain=key.split('.')[0]
    # Unrecognized HA domains still provide a readable state.
    a=e.get('attributes') or {}
    state=str(e.get('state','unknown'));unit=str(a.get('unit_of_measurement') or '')[:10]
    off=state in ('unavailable','unknown','None','')
    num=None if off else finite(state) if domain in ('sensor','input_number','number','counter') else None
    value=plain.get(state,state[:60])
    if num is not None:value=layout.pretty(num,None)+(' '+unit if unit else '')
    elif a.get('device_class')=='timestamp':
        try:value=datetime.datetime.fromisoformat(state.replace('Z','+00:00')).astimezone(ZoneInfo('Europe/Warsaw')).strftime('%d.%m, %H:%M')
        except ValueError:pass
    return dict(id=key,unit=unit,active=False,controllable=False,label=str(a.get('friendly_name') or key)[:80],kind=domains.get(domain,domain),value='Brak danych' if off else value,warning=False,rank=200,offline=off,num=num,numeric=num is not None,extra=True)

def project(e,opts):
    key=e['entity_id']
    domain=key.split('.')[0]
    a=e.get('attributes') or {}
    cls=a.get('device_class','')
    state=str(e.get('state','unknown'))
    unit=str(a.get('unit_of_measurement') or '')[:10]
    off=state in ('unavailable','unknown','None','')
    on=state=='on'
    warn=False
    rank=90
    if domain=='sensor' and (cls in classes or key==opts['temperature'] or unit in ('°C','°F','W','kW','Wh','kWh','%','ppm','hPa','lx','µg/m³','m³')):
        kind=classes.get(cls,'Pomiar')
        try:v=float(state)
        except ValueError:return generic(e)
        value=layout.pretty(v,None)+(' '+unit if unit else '')
        warn=cls=='battery' and v<=15 and not off
        rank={'temperature':12,'humidity':14,'power':15,'energy':19,'carbon_dioxide':20}.get(cls,50)
    elif domain=='binary_sensor' and cls in binary:
        kind=binary[cls]
        opening=cls in ('door','window','opening','garage_door')
        value=('Otwarte' if on else 'Zamknięte') if opening else ('Aktywny' if on else 'Nieaktywny')
        warn=on and cls not in ('motion','occupancy')
        rank=30 if opening else 40
    elif domain=='light':
        kind='Oświetlenie';value='Włączone' if on else 'Wyłączone';rank=25
    elif domain=='weather':
        kind='Pogoda';value=weather.get(state,state[:25]);rank=11
        if a.get('temperature') is not None:value+=' · '+str(a['temperature'])[:6]+str(a.get('temperature_unit','°C'))[:4]
    elif domain=='climate':
        kind='Klimat';rank=18
        value=str(a['current_temperature'])[:6]+' '+str(a.get('temperature_unit','°C')) if a.get('current_temperature') is not None else state[:20]
    elif domain=='cover':
        kind='Osłona';value={'open':'Otwarte','closed':'Zamknięte','opening':'Otwieranie','closing':'Zamykanie'}.get(state,state[:20]);rank=35
    elif domain=='alarm_control_panel':
        kind='Alarm';warn=state=='triggered';value={'triggered':'Alarm!','disarmed':'Rozbrojony','armed_home':'Uzbrojony w domu','armed_away':'Uzbrojony'}.get(state,state[:20]);rank=17
    else:return
    if key in (opts['temperature'],opts['lamp']):rank=9
    if off:value='Brak danych';rank=100
    numeric=domain in ('sensor','climate')
    num=None if off else finite(state) if domain=='sensor' else finite(a.get('current_temperature')) if domain=='climate' else finite(a.get('temperature')) if domain=='weather' else None
    if domain in ('climate','weather'):unit=str(a.get('temperature_unit') or '°C')[:4]
    return dict(id=key,unit=unit,active=domain=='light' and on,controllable=domain=='light' and key==opts['lamp'] and opts.get('allow_light') and state in ('on','off'),label=str(a.get('friendly_name') or key)[:80],kind=kind,value=value,warning=warn,rank=rank,offline=off,num=num,numeric=numeric,extra=False)

def read(opts,force=False):
    global cache
    with lock:
        if not cache or time.monotonic()-cache[0]>(4 if force else 25):
            states=jarvis.ha('states')
            cards={}
            for e in states:
                try:x=project(e,opts) or generic(e)
                except (KeyError,ValueError,TypeError,AttributeError):continue
                if x and (x['id'].split('.')[0] in ('input_text','text') or (e.get('attributes') or {}).get('mode')=='password'):
                    x.update(value='Treść ukryta',num=None,numeric=False)
                if x:cards[x['id']]=x
            cache=(time.monotonic(),cards,datetime.datetime.now(ZoneInfo('Europe/Warsaw')).strftime('%H:%M:%S'))
        return cache[1:]

def norm(s):
    import unicodedata
    plain=unicodedata.normalize('NFKD',s.casefold().replace('ł','l'))
    return ' '.join(re.findall(r'[^\W_]+',''.join(c for c in plain if not unicodedata.combining(c))))

def directory(cards,f):
    q=norm(str(f.get('query',''))[:255])
    group=f.get('domain','')
    start=f.get('offset',0)
    if type(start)!=int or start<0:raise ValueError()
    matches=[]
    groups=set()
    for x in cards.values():
        domain=x['id'].split('.')[0]
        groups.add(domain)
        if group and group!=domain:continue
        if q and not all(t in norm(x['label']+' '+x['id']+' '+x['kind']) for t in q.split()):continue
        matches.append(x)
    matches.sort(key=lambda x:(x['label'].casefold(),x['id']))
    return dict(rows=matches[start:start+50],total=len(matches),count=len(cards),groups=sorted(groups))

def lookup(cards,query):
    q=norm(query)
    if not q:return 'Podaj nazwę encji.'
    found=[x for x in cards.values() if q==norm(x['id'])]
    if not found:found=[x for x in cards.values() if q==norm(x['label'])]
    if not found:found=directory(cards,dict(query=query))['rows']
    if not found:return 'Nie znaleziono encji.'
    if len(found)>1:return 'Kilka wyników. Doprecyzuj nazwę lub ID. '+', '.join(x['id'] for x in found[:3])
    return found[0]['label']+' • '+found[0]['value']

def run(db,f,opts,scope=1):
    if f['op']=='lampSet':
        if not opts.get('allow_light') or f.get('id')!=opts['lamp'] or f.get('state') not in ('on','off'):raise ValueError()
        global cache
        try:
            msg=jarvis.action(f['state'])
            cache=None
            return dict(message=msg)
        except Exception:return dict(error='Nie udało się potwierdzić stanu światła.')
    if f['op']=='layoutSave':
        with db:
            db.execute('begin immediate')
            return layout.save(db,f,scope)
    if f['op']=='series':
        layout.valid(f['ids'],f['hours'])
        try:return layout.series(f['ids'],f['hours'])
        except Exception:return dict(error='Nie udało się pobrać historii z HA.')
    with db:
        board=layout.load(db,scope)
        db.execute('create table if not exists home_roles(id integer primary key, roles text)')
        stored=db.execute('select roles from home_roles where id=1').fetchone()
        roles=json.loads(stored[0]) if stored else {}
        db.execute('create table if not exists home_tiles(id integer primary key, selection text)')
        row=db.execute('select selection from home_tiles where id=1').fetchone()
        pins=json.loads(row[0]) if row else []
        if f['op']=='tilesSave':
            if 'roles' in f:
                roles=f['roles']
                if not isinstance(roles,dict) or any(k not in units or not isinstance(v,str) or not re.fullmatch(r'sensor\.[a-z0-9_]{1,240}',v) for k,v in roles.items()):raise ValueError()
                db.execute('insert or replace into home_roles values(1,?)',(json.dumps(roles),))
            pins=f['pins']
            if not isinstance(pins,list) or len(pins)>12 or any(not isinstance(k,str) or len(k)>255 for k in pins):raise ValueError()
            pins=list(dict.fromkeys(pins))
            db.execute('insert or replace into home_tiles values(1,?)',(json.dumps(pins),))
    try:cards,stamp=read(opts,f.get('force') is True)
    except Exception:return dict(error='Nie udało się odczytać encji HA. Sprawdź połączenie z Home Assistant.')
    if f['op']=='entities':return dict(stamp=stamp,**directory(cards,f))
    if f['op']=='entityRead':return dict(answer=lookup(cards,str(f.get('query',''))[:255]))
    if f['op']=='panelPreview':return dict(items=layout.resolve(layout.panel(f['block']),cards))
    if f['op']!='tiles':
        choices=list(cards.values())
        return dict(board if f['op']=='layoutEdit' else {},roles=roles,pins=pins,choices=sorted(choices,key=lambda x:x['label'].casefold()))
    picked=[]
    if pins:
        picked=[cards.get(k,dict(id=k,label=k,kind='Encja',value='Brak danych',offline=True)) for k in pins]
    else:
        kinds=set()
        for x in sorted(cards.values(),key=lambda x:x['rank']):
            if x['extra'] or x['offline'] or x['kind'] in kinds:continue
            picked.append(x);kinds.add(x['kind'])
            if len(picked)==6:break
    metrics={}
    for role,allowed in units.items():
        key=roles.get(role,opts['temperature'] if role=='inside' else '')
        if key and key in cards and cards[key]['unit'] in allowed:
            metrics[role]=cards[key]
    power=metrics.get('pv')
    history=production(power['id'],power['unit']) if power else []
    return dict(panels=layout.panels(board['blocks'],cards),configured=sorted(k for k,v in roles.items() if v),metrics=metrics,history=history,cards=picked,stamp=stamp,alerts=[x for x in cards.values() if x['warning']])

units={'inside':('°C','°F'),'outside':('°C','°F'),'pv':('W','kW'),'daily':('Wh','kWh')}
samples={}
def production(key,unit):
    if not re.fullmatch(r'sensor\.[a-z0-9_]+',key):return []
    zone=ZoneInfo('Europe/Warsaw')
    now=datetime.datetime.now(zone)
    start=now.replace(hour=0,minute=0,second=0,microsecond=0)
    ident=(key,unit,start.date())
    cached=samples.get(ident)
    if cached and time.monotonic()-cached[0]<180:return cached[1]
    result={}
    try:
        path='history/period/'+start.astimezone(datetime.timezone.utc).isoformat().replace('+00:00','Z')+'?filter_entity_id='+key+'&minimal_response&no_attributes'
        data=jarvis.ha(path)
        for group in data:
            if not group or group[0].get('entity_id')!=key:continue
            for point in group:
                try:
                    moment=datetime.datetime.fromisoformat(point['last_changed'].replace('Z','+00:00')).astimezone(zone)
                    value=float(point['state'])/(1000 if unit=='W' else 1)
                    if start<=moment<=now and 0<=value<100000:
                        result[moment.hour*60+moment.minute]=round(value,3)
                except (KeyError,ValueError,TypeError):continue
    except Exception:return []
    points=sorted(result.items())
    samples.clear()
    samples[ident]=(time.monotonic(),points)
    return points
