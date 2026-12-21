FROM python:3.12-slim-trixie@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PG_DEMO_DB=/data/demo.sqlite3
WORKDIR /app
# Apply available security updates for the affected Debian runtime packages.
RUN apt-get update && \
    apt-get upgrade -y --no-install-recommends && \
    dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libc6)" ge '2.41-12+deb13u6' && \
    dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libc-bin)" ge '2.41-12+deb13u6' && \
    for pkg in login.defs passwd; do dpkg --compare-versions "$(dpkg-query -W -f='${Version}' "$pkg")" ge '1:4.17.5-0+deb13u1' || exit 1; done && \
    for pkg in libssl3t64 openssl openssl-provider-legacy; do dpkg --compare-versions "$(dpkg-query -W -f='${Version}' "$pkg")" ge '3.5.10-1~deb13u1' || exit 1; done && \
    dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libzstd1)" ge '1.5.7+dfsg-1+deb13u1' && \
    rm -rf /var/lib/apt/lists/*
# The audited wheel set is Linux x86-64 / CPython 3.12 only.
COPY requirements.txt requirements-constraints.txt requirements-lock-linux.txt ./
RUN python -m venv /opt/guardian-venv && \
    /opt/guardian-venv/bin/python -m pip download --no-cache-dir --only-binary=:all: --no-deps --require-hashes -r requirements-lock-linux.txt --dest /tmp/verified-wheels && \
    python -m pip install --no-cache-dir --no-index --find-links /tmp/verified-wheels --only-binary=:all: --upgrade 'setuptools==84.2.1' && \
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
