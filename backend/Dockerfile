FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /srv/app

COPY requirements.lock .

RUN pip install --no-cache-dir -r requirements.lock

RUN groupadd --system carbon && \
    useradd --system --gid carbon carbon

COPY --chown=carbon:carbon app ./app

USER carbon

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
