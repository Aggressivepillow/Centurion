FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PG_DEMO_DB=/data/demo.sqlite3
WORKDIR /app
# The audited wheel set is Linux x86-64 / CPython 3.12 only.
COPY requirements.txt requirements-constraints.txt requirements-lock-linux.txt ./
RUN python -m venv /opt/guardian-venv && \
    /opt/guardian-venv/bin/python -m pip download --no-cache-dir --only-binary=:all: --no-deps --require-hashes -r requirements-lock-linux.txt --dest /tmp/verified-wheels && \
    /opt/guardian-venv/bin/python -m pip install --no-cache-dir --no-index --find-links /tmp/verified-wheels --only-binary=:all: --upgrade 'pip==26.3.1' && \
    /opt/guardian-venv/bin/python -m pip install --no-cache-dir --no-index --find-links /tmp/verified-wheels --only-binary=:all: -r requirements.txt && \
    /opt/guardian-venv/bin/python -m pip check && \
    rm -rf /tmp/verified-wheels && \
    groupadd -g 10001 guardian && useradd -u 10001 -g guardian -M guardian && mkdir /data && chown guardian:guardian /data
ENV PATH="/opt/guardian-venv/bin:${PATH}"
COPY privacy_guardian ./privacy_guardian
USER 10001:10001
EXPOSE 8765
CMD ["python","-m","uvicorn","privacy_guardian.web:app","--host","0.0.0.0","--port","8765"]
