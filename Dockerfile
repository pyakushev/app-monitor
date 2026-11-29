FROM python:3.12-slim

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

RUN useradd --system --no-create-home --shell /usr/sbin/nologin app
USER app

COPY app/ ./app/

EXPOSE 8000

CMD ["uvicorn", "--host", "0.0.0.0", "app:app"]
