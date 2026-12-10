FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /simulator

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

RUN groupadd --system meter \
    && useradd --system --gid meter meter

COPY --chown=meter:meter meter.py .

USER meter

CMD ["python", "meter.py"]
