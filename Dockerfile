FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv/app

COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock \
    && pip check

RUN groupadd --system carbon \
    && useradd --system --gid carbon carbon

COPY --chown=carbon:carbon app ./app
COPY --chown=carbon:carbon tests ./tests

USER carbon

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
