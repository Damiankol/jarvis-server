import json,time,threading,datetime
import jarvis
from zoneinfo import ZoneInfo
lock=threading.Lock()
cache=None
classes={'temperature':'Temperatura','humidity':'Wilgotność','power':'Moc','energy':'Energia','battery':'Bateria','carbon_dioxide':'CO₂','pm25':'PM2.5','pressure':'Ciśnienie','illuminance':'Światło','aqi':'Jakość powietrza','water':'Woda','gas':'Gaz','monetary':'Koszt'}
binary={'smoke':'Dym','gas':'Gaz','carbon_monoxide':'Czad','moisture':'Zalanie','door':'Drzwi','window':'Okno','garage_door':'Garaż','opening':'Otwarcie','battery':'Bateria','problem':'Problem','motion':'Ruch','occupancy':'Obecność'}
weather={'sunny':'Słonecznie','cloudy':'Pochmurno','partlycloudy':'Częściowe zachmurzenie','rainy':'Deszcz','pouring':'Ulewa','snowy':'Śnieg','clear-night':'Pogodna noc','fog':'Mgła','windy':'Wiatr','lightning':'Burza','lightning-rainy':'Burza z deszczem'}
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
    if domain=='sensor' and (cls in classes or key==opts['temperature'] or unit in ('°C','°F','W','kW','kWh','%','ppm','hPa','lx','µg/m³','m³')):
        kind=classes.get(cls,'Pomiar')
        try:v=float(state)
        except ValueError:off=True;v=0
        value=f'{v:g}'.replace('.',',')+(' '+unit if unit else '')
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
    return dict(id=key,label=str(a.get('friendly_name') or key)[:80],kind=kind,value=value,warning=warn,rank=rank,offline=off)

def read(opts,force=False):
    global cache
    with lock:
        if not cache or time.monotonic()-cache[0]>(4 if force else 25):
            states=jarvis.ha('states')
            cards={}
            for e in states:
                try:x=project(e,opts)
                except (KeyError,ValueError,TypeError,AttributeError):continue
                if x:cards[x['id']]=x
            cache=(time.monotonic(),cards,datetime.datetime.now(ZoneInfo('Europe/Warsaw')).strftime('%H:%M:%S'))
        return cache[1:]

def run(db,f,opts):
    with db:
        db.execute('create table if not exists home_tiles(id integer primary key, selection text)')
        row=db.execute('select selection from home_tiles where id=1').fetchone()
        pins=json.loads(row[0]) if row else []
        if f['op']=='tilesSave':
            pins=f['pins']
            if not isinstance(pins,list) or len(pins)>12 or any(not isinstance(k,str) or len(k)>255 for k in pins):raise ValueError()
            pins=list(dict.fromkeys(pins))
            db.execute('insert or replace into home_tiles values(1,?)',(json.dumps(pins),))
    try:cards,stamp=read(opts,f.get('force') is True)
    except Exception:return dict(error='Nie udało się odczytać encji HA. Sprawdź połączenie z Home Assistant.')
    if f['op']!='tiles':return dict(pins=pins,choices=sorted(cards.values(),key=lambda x:x['label'].casefold()))
    picked=[]
    if pins:
        picked=[cards.get(k,dict(id=k,label=k,kind='Encja',value='Brak danych',offline=True)) for k in pins]
    else:
        kinds=set()
        for x in sorted(cards.values(),key=lambda x:x['rank']):
            if x['offline'] or x['kind'] in kinds:continue
            picked.append(x);kinds.add(x['kind'])
            if len(picked)==6:break
    return dict(cards=picked,stamp=stamp,alerts=[x for x in cards.values() if x['warning']])
