FROM python:3.13-slim
WORKDIR /app
RUN pip install --no-cache-dir gunicorn==23.0.0
COPY jarvis.py main.py integrations.py dashboard.html ./
CMD ["gunicorn","--bind","0.0.0.0:8099","--timeout","40","--workers","2","main:app"]
