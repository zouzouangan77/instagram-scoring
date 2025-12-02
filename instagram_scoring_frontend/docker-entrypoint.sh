#!/bin/sh
set -e

# Définir la valeur par défaut si non définie
if [ -z "$NG_APP_API_BASE_URL" ]; then
  NG_APP_API_BASE_URL="https://instagram-scraping-scoring.qxy.fr/api/instagram_scoring"
fi

echo "==================================="
echo "Docker entrypoint configuration:"
echo "NG_APP_API_BASE_URL = $NG_APP_API_BASE_URL"
echo "==================================="

# Remplacer la variable dans index.html
sed -i "s|%NG_APP_API_BASE_URL%|$NG_APP_API_BASE_URL|g" /usr/share/nginx/html/index.html

echo "Configuration injected into index.html"

# Exécuter la commande CMD
exec "$@"
