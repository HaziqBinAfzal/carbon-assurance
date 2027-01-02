FROM python:3.12-slim

WORKDIR /srv/intelligence

COPY intelligence/requirements.lock .

RUN pip install --no-cache-dir -r requirements.lock

RUN groupadd --system carbon && \
    useradd --system --gid carbon carbon

COPY intelligence/ .

ENV PYTHONUNBUFFERED=1
ENV TF_CPP_MIN_LOG_LEVEL=2
ENV CUDA_VISIBLE_DEVICES=-1
ENV TF_NUM_INTRAOP_THREADS=4
ENV TF_NUM_INTEROP_THREADS=2

USER carbon

CMD ["python", "scope3/train.py"]
