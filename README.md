# Telegram Bot API Server for Railway

This folder builds the official `tdlib/telegram-bot-api` server from source and runs it in local mode.

## Railway setup

1. Add this folder to the existing GitHub repository without replacing the current bot files.
2. In the same Railway project and environment as the bot, create a new service from the same GitHub repository.
3. In the new service settings, set the Dockerfile path to `telegram-bot-api/Dockerfile`.
4. Add these Railway Variables:
   - `TELEGRAM_API_ID` — your API ID from my.telegram.org
   - `TELEGRAM_API_HASH` — your API hash from my.telegram.org
5. Add a Railway Volume to this service with mount path `/data`.
6. Do not generate a public domain. The bot should reach this service over Railway private networking.
7. Deploy and inspect logs. The service must start without missing-variable or runtime-library errors.

The server listens on port `8081`. In the bot service, its private base URL will be:

`http://<PRIVATE-DOMAIN-OF-THIS-SERVICE>:8081`

Railway private networking uses `<service-name>.railway.internal` for service-to-service communication. Use the actual private domain shown in Railway settings.

## Important

- Keep the existing bot service running until the local API service has deployed and been checked.
- Do not put `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, or `BOT_TOKEN` in GitHub files or chat messages.
- Do not expose this API server publicly.
- The bot must be logged out from the official Bot API using `logOut` before switching to the local server. We will do that as a separate controlled step after this service is ready.
- Local mode supports uploads up to 2000 MB according to Telegram's official documentation. Actual success also depends on Railway memory, storage, network, and the bot's own limits.
