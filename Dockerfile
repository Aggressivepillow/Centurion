FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PG_DEMO_DB=/data/demo.sqlite3
WORKDIR /app
COPY requirements.txt requirements-constraints.txt ./
RUN python -m pip install --no-cache-dir --upgrade 'pip==26.3.1' && python -m pip install --no-cache-dir -r requirements.txt && groupadd -g 10001 guardian && useradd -u 10001 -g guardian -M guardian && mkdir /data && chown guardian:guardian /data
COPY privacy_guardian ./privacy_guardian
USER 10001:10001
EXPOSE 8765
CMD ["python","-m","uvicorn","privacy_guardian.web:app","--host","0.0.0.0","--port","8765"]
