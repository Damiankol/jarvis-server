import json, os, re, subprocess, time
from pathlib import Path
from wanas import CACHE

def log(text):
    print('[WANAS] '+text,flush=True)

def diagnostic(line):
    # No raw third-party logs, request headers, account or device identifiers.
    m=re.fullmatch(r'WANAS (login|installations|count|details|profiles|gateway_fields|controller_fields|profile_error|translation|mqtt|subscribe|first_packet|online|read|failure) ([a-zA-Z0-9_]{0,40})',line.rstrip('\n'))
    if m:
        log(' '.join(m.groups()).strip())

def monitor(opts):
    config=json.dumps(dict(email=opts['wanas_email'].strip(),password=opts['wanas_password'],
                           serial=str(opts.get('wanas_serial') or '').strip())).encode()
    while True:
        try:
            with subprocess.Popen(['node','wanas/worker.mjs'],stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    env={'PATH':os.environ['PATH'],'HOME':'/tmp'}) as proc:
                proc.stdin.write(config)
                proc.stdin.close()
                for line in proc.stdout:
                    diagnostic(line.decode('utf8','replace'))
                rc=proc.wait()
        except OSError:
            log('Nie udało się uruchomić procesu Node.')
            rc=1
        if rc==2:
            log('Sprawdź konto, numer modułu i profil. Po korekcie uruchom ponownie dodatek.')
            return
        if rc:
            log(f'Proces zakończony ({rc}). Ponowienie za 120 s.')
            time.sleep(120)

if __name__=='__main__':
    CACHE.unlink(missing_ok=True)
    opts=json.loads(Path('/data/options.json').read_text())
    if not opts.get('wanas_enabled'):
        log('2.5.1 · Integracja wyłączona.')
    elif not opts.get('wanas_email','').strip() or not opts.get('wanas_password'):
        log('2.5.1 · Brak adresu e-mail lub hasła.')
    elif os.fork()==0:
        log('2.5.1 · Start, tylko odczyt.')
        monitor(opts)
        os._exit(0)
    os.execvp('gunicorn',['gunicorn','--bind','0.0.0.0:8099','--timeout','40','--workers','2','main:app'])
