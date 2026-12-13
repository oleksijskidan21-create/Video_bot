
#!/bin/sh
set -eu

: "${TELEGRAM_API_ID:?Set TELEGRAM_API_ID in Railway Variables}"
: "${TELEGRAM_API_HASH:?Set TELEGRAM_API_HASH in Railway Variables}"

exec /usr/local/bin/telegram-bot-api \
  --api-id="${TELEGRAM_API_ID}" \
  --api-hash="${TELEGRAM_API_HASH}" \
  --local \
  --http-ip-address=0.0.0.0 \
  --http-port=8081 \
  --dir=/data
