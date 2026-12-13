
# Telegram Bot API Server

Official Telegram Bot API server for AI Movie Hub.

## Railway configuration

Dockerfile path:
telegram-bot-api/Dockerfile

Required variables:
- TELEGRAM_API_ID
- TELEGRAM_API_HASH

Persistent volume mount:
- /data

Internal HTTP port:
- 8081

Do not expose this service publicly.
Use Railway private networking.

The existing Telegram bot must remain unchanged
until the new API server is deployed and tested.
