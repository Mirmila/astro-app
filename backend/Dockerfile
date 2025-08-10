FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
WORKDIR /app

# deps
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# código + efemérides
COPY app /app/app
COPY app/ephe /app/app/ephe

ENV EPHE_PATH=/app/app/ephe
# Em produção troque pelo domínio da Vercel (ex.: https://seu-site.vercel.app)
ENV ALLOWED_ORIGINS=*

EXPOSE 8000
# Gunicorn com workers UVicorn (mais estável p/ prod)
CMD ["gunicorn","-k","uvicorn.workers.UvicornWorker","-w","2","-b","0.0.0.0:8000","app.main:app"]
