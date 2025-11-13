#!/bin/bash
# restore-from-backup.sh
# Version finale pour Windows + Git Bash

set -e

echo "🔄 Restauration du backup Docker..."
echo ""

# ==================== CONFIGURATION ====================
BACKUP_DIR="./docker-backup/docker-backup-20251110-122742"
VOLUME_BACKUP="$BACKUP_DIR/volumes/myapp_instagram-scraping-postgres-data.tar.gz"
VOLUME_NAME="instagram-scraping-postgres-data"

# =======================================================

# Vérifier que le fichier backup existe
if [ ! -f "$VOLUME_BACKUP" ]; then
    echo "❌ Fichier backup introuvable : $VOLUME_BACKUP"
    exit 1
fi

echo "✅ Fichier backup trouvé : $VOLUME_BACKUP"
echo "📊 Taille : $(du -h "$VOLUME_BACKUP" | cut -f1)"
echo ""

# Demander confirmation
read -p "⚠️  Continuer la restauration ? (y/N) : " -n 1 -r
echo ""
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "❌ Restauration annulée"
    exit 0
fi

# Vérifier si l'image postgres:17-alpine est disponible
echo ""
echo "🔍 Vérification de l'image postgres:17-alpine..."
if ! docker images postgres:17-alpine | grep -q "17-alpine"; then
    echo "📥 Téléchargement de l'image..."
    docker pull postgres:17-alpine
fi
echo "✅ Image postgres:17-alpine disponible"

# Arrêter les containers qui utilisent le volume
echo ""
echo "🛑 Arrêt des containers existants..."
docker-compose down 2>/dev/null || echo "   Aucun container à arrêter"

# Supprimer le volume existant (si existe)
if docker volume inspect $VOLUME_NAME >/dev/null 2>&1; then
    echo ""
    echo "🗑️  Suppression du volume existant : $VOLUME_NAME"
    docker volume rm $VOLUME_NAME
else
    echo "   Volume n'existait pas"
fi

# Créer le nouveau volume
echo ""
echo "📦 Création du volume : $VOLUME_NAME"
docker volume create $VOLUME_NAME

# Restauration
echo ""
echo "⏳ Restauration des données (1-3 minutes)..."

# Créer un dossier temporaire
TEMP_DIR="./temp_restore_$$"
echo "   📁 Création dossier temporaire : $TEMP_DIR"
mkdir -p "$TEMP_DIR"

# Extraire le backup
echo "   📦 Extraction du backup..."
tar -xzf "$VOLUME_BACKUP" -C "$TEMP_DIR"

# Vérifier que l'extraction a fonctionné
if [ ! "$(ls -A $TEMP_DIR)" ]; then
    echo "❌ Erreur : le dossier temporaire est vide"
    rm -rf "$TEMP_DIR"
    exit 1
fi

echo "   ✅ Extraction réussie"

# Obtenir le chemin absolu (compatible Windows)
# Utiliser pwd pour avoir le chemin complet
CURRENT_DIR=$(pwd)
TEMP_ABS="$CURRENT_DIR/$TEMP_DIR"

# Sur Git Bash Windows, convertir en format /c/Users/... si nécessaire
TEMP_ABS=$(echo "$TEMP_ABS" | sed 's|\\|/|g')

echo "   📋 Copie dans le volume Docker..."
echo "   Source : $TEMP_ABS"

# Copier avec docker run en utilisant le chemin absolu
docker run --rm \
    -v $VOLUME_NAME:/volume \
    -v "/$TEMP_ABS":/backup:ro \
    postgres:17-alpine sh -c "
        echo '🔍 Vérification montage...'
        ls -la /backup | head -10
        echo ''
        echo '📋 Copie des fichiers...'
        cp -rp /backup/* /volume/
        echo '🔐 Changement propriétaire...'
        chown -R 999:999 /volume
        echo '✅ Copie terminée'
    "

if [ $? -eq 0 ]; then
    echo "   ✅ Copie réussie !"
else
    echo "   ❌ Erreur lors de la copie"
    rm -rf "$TEMP_DIR"
    exit 1
fi

# Nettoyer le dossier temporaire
echo ""
echo "🧹 Nettoyage du dossier temporaire..."
rm -rf "$TEMP_DIR"

# Vérifier le contenu du volume
echo ""
echo "🔍 Vérification du contenu du volume..."
docker run --rm -v $VOLUME_NAME:/volume postgres:17-alpine ls -lh /volume/ | head -15

# Vérifier les fichiers critiques PostgreSQL
echo ""
echo "🔍 Vérification des fichiers PostgreSQL..."
docker run --rm -v $VOLUME_NAME:/volume postgres:17-alpine sh -c "
    echo -n 'PG_VERSION: '
    test -f /volume/PG_VERSION && cat /volume/PG_VERSION || echo 'MANQUANT'
    echo -n 'base/: '
    test -d /volume/base && echo 'OK' || echo 'MANQUANT'
    echo -n 'global/: '
    test -d /volume/global && echo 'OK' || echo 'MANQUANT'
"

# Vérifier la taille des données
echo ""
echo "📊 Calcul de la taille des données..."
VOLUME_SIZE=$(docker run --rm -v $VOLUME_NAME:/volume postgres:17-alpine du -sh /volume 2>/dev/null | cut -f1)
echo "📊 Taille totale des données restaurées : $VOLUME_SIZE"

echo ""
echo "🎉 Restauration terminée avec succès !"
echo ""
echo "📋 Informations du volume restauré :"
echo "   Nom du volume : $VOLUME_NAME"
echo "   Taille        : $VOLUME_SIZE"
echo "   Image utilisée: postgres:17-alpine"
echo ""
echo "📋 Prochaines étapes :"
echo "   1. Lancer : ./start-docker.sh"
echo "   2. Tester : ./test-docker.sh"
echo ""