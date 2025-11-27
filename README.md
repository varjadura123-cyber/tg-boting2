# Telegram Bot Project (Safe packaging)

This archive contains a ready-to-deploy Telegram bot (aiogram) with ffmpeg and yt-dlp support for processing and downloading videos.

Important security note: I DID NOT include any executable files in this archive. The bot code blocks sending executable files (like .exe, .bat, .msi) for safety. If you need to distribute a benign executable, host it externally (S3, private storage) and provide a download link — do not upload executables into the bot project.

## Files included
- bot.py — main bot code
- requirements.txt
- Dockerfile
- .env — example environment (contains the BOT_TOKEN you asked to keep)
- README.md (this file)

## How to deploy on Railway
1. Upload the project to a Git repo or use Railway's Docker deploy.
2. In Railway, add environment variables (if you prefer not to use .env):
   - BOT_TOKEN (required)
   - CHANNEL_ID (optional)
   - CHANNEL_LINK (optional)
   - FILE_PATH (optional; path inside the container to a safe file)
3. Build and deploy. The Dockerfile installs ffmpeg and Python deps.
4. The bot uses long polling (aiogram). Railway containers can run it 24/7.

## If you want to include a file to be downloadable by the bot
Place the file in /data inside the container and set FILE_PATH to /data/yourfile.zip.
Remember: executable file types are blocked by default.
