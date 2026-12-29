import json, os, subprocess, time
from pathlib import Path
from wanas import CACHE

def monitor(opts):
    config=json.dumps(dict(email=opts['wanas_email'].strip(),password=opts['wanas_password'],
                           serial=str(opts.get('wanas_serial') or '').strip())).encode()
    while True:
        result=subprocess.run(['node','wanas/worker.mjs'],input=config,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                              env={'PATH':os.environ['PATH'],'HOME':'/tmp'})
        if result.returncode:
            try:
                reason=json.loads(CACHE.read_text())['state']
            except (OSError, ValueError):
                reason='startup'
            if reason in ('login','selection','profile'):
                return
            time.sleep(120)

if __name__=='__main__':
    CACHE.unlink(missing_ok=True)
    opts=json.loads(Path('/data/options.json').read_text())
    if opts.get('wanas_enabled') and opts.get('wanas_email') and opts.get('wanas_password'):
        if os.fork()==0:
            monitor(opts)
            os._exit(0)
    os.execvp('gunicorn',['gunicorn','--bind','0.0.0.0:8099','--timeout','40','--workers','2','main:app'])
