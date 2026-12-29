import json
import time
from pathlib import Path

CACHE = Path('/tmp/jarvis-vent.json')

def snapshot(opts, path=CACHE):
    if not opts.get('wanas_enabled'):
        return {'state':'disabled'}
    if not opts.get('wanas_email') or not opts.get('wanas_password'):
        return {'state':'config'}
    try:
        data=json.loads(path.read_text())
    except (OSError,ValueError):
        return {'state':'starting'}
    now=int(time.time())
    for row in data['rows']:
        row['stale']=now-row['at']>150 or data['state']!='ok'
        row.pop('key',None)
    if data['state']=='ok' and all(r['stale'] for r in data['rows']):
        data['state']='stale'
    return data
