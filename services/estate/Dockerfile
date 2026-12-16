FROM python:3.12-slim

ENV PIP_INDEX_URL=https://packagefeedproxy.microsoft.io/pypi/simple \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app

RUN useradd --create-home --uid 10001 estate && chown -R estate /srv
USER estate

EXPOSE 8001

CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8001","--proxy-headers"]
