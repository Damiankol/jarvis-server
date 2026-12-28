FROM python:3.13-slim
WORKDIR /app
ENV JARVIS_SCHEDULER=1
RUN pip install --no-cache-dir websocket-client==1.9.0 gunicorn==23.0.0 segno==1.6.6 tzdata "Pillow>=11" "pypdfium2>=5,<6"
COPY assistant.py gmina.py home.py layout.py invoices.py documents.py reminders.py finance.py catalog.py pairing.py jarvis.py main.py integrations.py dashboard.html ./
CMD ["gunicorn","--bind","0.0.0.0:8099","--timeout","40","--workers","2","main:app"]
