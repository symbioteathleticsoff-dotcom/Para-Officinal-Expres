#!/bin/sh
set -eu

mkdir -p .vercel-preview
cp web/index.html web/app.js web/style.css .vercel-preview/
if [ -f web/conversation.js ]; then
    cp web/conversation.js .vercel-preview/
fi

if [ -z "${EXPRESS_PREVIEW_API_ORIGIN:-}" ]; then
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
