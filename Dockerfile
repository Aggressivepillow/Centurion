FROM python:3.12-alpine@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PG_DEMO_DB=/data/demo.sqlite3
WORKDIR /app
RUN apk upgrade --no-cache && apk add --no-cache libffi
COPY requirements.txt requirements-constraints.txt requirements-lock-dashboard.txt ./
RUN python -m venv /opt/guardian-venv && \
    /opt/guardian-venv/bin/python -m pip download --no-cache-dir --only-binary=:all: --no-deps --require-hashes -r requirements-lock-dashboard.txt --dest /tmp/verified-wheels && \
    python -m pip install --no-cache-dir --no-index --find-links /tmp/verified-wheels --only-binary=:all: --upgrade 'setuptools==84.2.1' && \
    /opt/guardian-venv/bin/python -m pip install --no-cache-dir --no-index --find-links /tmp/verified-wheels --only-binary=:all: --upgrade 'pip==26.3.1' && \
    /opt/guardian-venv/bin/python -m pip install --no-cache-dir --no-index --find-links /tmp/verified-wheels --only-binary=:all: -r requirements.txt && \
    /opt/guardian-venv/bin/python -m pip check && \
    rm -rf /tmp/verified-wheels && \
    addgroup -g 10001 guardian && adduser -D -H -u 10001 -G guardian guardian && mkdir /data && chown guardian:guardian /data
ENV PATH="/opt/guardian-venv/bin:${PATH}"
COPY privacy_guardian ./privacy_guardian
USER 10001:10001
EXPOSE 8765
CMD ["python","-m","uvicorn","privacy_guardian.web:app","--host","0.0.0.0","--port","8765"]
