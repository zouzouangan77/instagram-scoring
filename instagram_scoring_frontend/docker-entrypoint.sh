#!/bin/sh
set -e

# Remplacer la variable d'environnement dans index.html
if [ -z "$NG_APP_API_BASE_URL" ]; then
  NG_APP_API_BASE_URL="http://localhost:8081/api/instagram_scoring"
fi

sed -i "s|%NG_APP_API_BASE_URL%|$NG_APP_API_BASE_URL|g" /usr/share/nginx/html/index.html

# Exécuter la commande CMD
exec "$@"
