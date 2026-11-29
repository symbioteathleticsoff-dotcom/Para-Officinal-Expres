#!/bin/sh
set -eu

mkdir -p .vercel-preview
cp web/index.html web/app.js web/style.css web/para-officinal-logo.png .vercel-preview/
if [ -f web/conversation.js ]; then
    cp web/conversation.js .vercel-preview/
fi

if [ -f preview-photos.json ]; then
    cp -R catalogue-photo .vercel-preview/
fi

simulator_enabled=0
case "${VERCEL_ENV:-}" in
    preview) simulator_enabled=1 ;;
    production)
        if [ "${EXPRESS_PRODUCTION_SIMULATOR:-}" = 1 ]; then
            simulator_enabled=1
            : "${TURSO_DATABASE_URL:?Production simulator requires its dedicated Turso test database}"
            : "${TURSO_AUTH_TOKEN:?Production simulator requires its dedicated Turso test token}"
        fi
        ;;
esac

if [ -z "${EXPRESS_PREVIEW_API_ORIGIN:-}" ] &&
   { [ "$simulator_enabled" != 1 ] || [ -z "${TURSO_DATABASE_URL:-}" ]; }; then
    cat > .vercel-preview/index.html <<'HTML'
<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Para Officinal Express</title>
  <link rel="stylesheet" href="/style.css">
</head>
<body>
  <main>
    <h1>Para Officinal Express</h1>
    <p role="status">Le service de commande de test est indisponible. Le serveur de commande doit être configuré avant de pouvoir préparer une commande simulée.</p>
  </main>
</body>
</html>
HTML
fi

if [ "${VERCEL_ENV:-}" = preview ] &&
   [ "${EXPRESS_SEED_PREVIEW:-}" = 1 ]; then
    python3 -B catalogue.py preview-catalogue.csv
    PYTHONPATH=. python3 -B deployment/seed-vercel-preview.py data/express.sqlite3
    rm -f data/express.sqlite3 data/express.sqlite3-wal data/express.sqlite3-shm
fi
