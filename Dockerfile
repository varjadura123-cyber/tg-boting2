FROM python:3.11-slim

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

COPY bot.py /app/bot.py
COPY .env /app/.env

RUN mkdir -p /data
VOLUME ["/data"]

ENV FFMPEG_CMD=ffmpeg
ENV YTDLP_CMD=yt-dlp
ENV BASE_DIR=/data

CMD ["python", "bot.py"]
