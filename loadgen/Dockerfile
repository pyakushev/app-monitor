FROM python:3.12-slim
WORKDIR /app

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN python -m pip install -r requirements.txt

RUN useradd --system --no-create-home --shell /sbin/nologin app
USER app
COPY loadgen.py .
CMD ["python", "loadgen.py"]
