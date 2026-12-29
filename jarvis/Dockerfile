FROM node:22-bookworm-slim AS vent
WORKDIR /vent
COPY wanas/package*.json /vent/
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund
FROM python:3.13-slim
WORKDIR /app
ENV JARVIS_SCHEDULER=1
RUN pip install --no-cache-dir websocket-client==1.9.0 gunicorn==23.0.0 segno==1.6.6 tzdata "Pillow>=11" "pypdfium2>=5,<6"
COPY startup.py assistant.py gmina.py home.py layout.py invoices.py documents.py reminders.py finance.py catalog.py pairing.py jarvis.py main.py integrations.py dashboard.html ./
COPY --from=vent /usr/local/bin/node /usr/local/bin/node
COPY --from=vent /vent/node_modules ./wanas/node_modules
COPY wanas ./wanas
CMD ["python","startup.py"]
