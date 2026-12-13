FROM python:3.12-slim

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
    
WORKDIR /app    

COPY requirements.txt .
RUN python -m pip install -r requirements.txt

RUN useradd --system --shell /sbin/nologin --no-create-home app
USER app
    
COPY *.py ./app/

EXPOSE 8080

CMD ["uvicorn", "--host", "0.0.0.0", "--port", "8080", "app:app"]
