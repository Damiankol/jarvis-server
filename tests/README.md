# Isolated regression tests

From the repository root with Python 3.13 run

```sh
python -m pip install -r tests/requirements.txt
python -m playwright install --with-deps chromium
python -m unittest discover -s jarvis -v
python tests/journeys.py
LEDGER=lifecycle.jsonl python tests/probes.py
LEDGER=edges.jsonl python tests/edges.py
```

For a quick critical pass run
```sh
python tests/journeys.py Journey.test_two_tabs Journey.test_lamp_slow Journey.test_qr Journey.test_cancel_pending Journey.test_focus
```

The browser receives the actual ingress document from main.app in memory at fixture.invalid. Each case uses a new browser context, fake credentials, a temporary SQLite database, controlled dates and mocked HA states and services. No browser route forwards traffic. Missing browser controls fail the run. Synthetic traces are saved in journeys.jsonl. The Android JavaScript bridge is emulated in one case. This is not a physical Android or live HA test. The tests never need repository secrets. Never supply real credentials.

Run on push, pull requests and manually in Actions. A failed run does not roll back an already published add-on. Use branch protection to require a passing check before merging if desired.
