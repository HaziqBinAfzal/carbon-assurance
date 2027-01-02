FROM python:3.12-slim

WORKDIR /srv/app

RUN pip install --no-cache-dir paho-mqtt==2.1.0 "psycopg[binary]==3.3.11"

RUN groupadd --system carbon && \
    useradd --system --gid carbon carbon

COPY backend/app/services/emissions ./app/services/emissions
COPY backend/app/core/internal_http.py ./app/core/internal_http.py
COPY infrastructure/emissions/simulator.py ./simulator.py
COPY infrastructure/emissions/factors.json /etc/carbon-assurance/factors.json

USER carbon

ENV PYTHONUNBUFFERED=1

CMD ["python", "-m", "app.services.emissions.worker"]
