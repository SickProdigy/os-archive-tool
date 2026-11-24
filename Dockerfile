FROM python:3.14-slim
WORKDIR /app
COPY archive.py organize.py torrent_client.py catalog.json ./
ENV PYTHONUNBUFFERED=1 ARCHIVE_ROOT=/archive
ENTRYPOINT ["python", "archive.py"]
CMD ["daemon"]
