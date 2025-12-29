#!/bin/bash
# start-docker.sh
# Script pour démarrer PostgreSQL et Redis

set -e

echo "🐳 Démarrage des services Docker..."
echo ""

# Vérifier que .env existe
if [ ! -f .env ]; then
    echo "⚠️  Fichier .env introuvable !"
    echo ""
    if [ -f .env.example ]; then
        echo "📝 Création depuis .env.example..."
        cp .env.example .env
        echo "✅ Fichier .env créé"
        echo ""
        echo "⚠️  IMPORTANT : Configure les variables dans .env avant de continuer"
        echo "   nano .env"
        exit 1
    else
        echo "❌ Fichier .env.example introuvable également"
        echo "💡 Crée un fichier .env avec les variables nécessaires"
        exit 1
    fi
fi

# Charger les variables d'environnement (filtrer les commentaires et lignes vides)
echo "📄 Chargement des variables d'environnement..."
set -a
source <(grep -v '^#' .env | grep -v '^$' | sed 's/\r$//')
set +a

# Vérifier que docker-compose.yml existe
if [ ! -f docker-compose.yml ]; then
    echo "❌ Fichier docker-compose.yml introuvable !"
    exit 1
fi

# Démarrer les containers
echo ""
echo "🚀 Démarrage des containers..."
docker-compose up -d

if [ $? -ne 0 ]; then
    echo "❌ Erreur lors du démarrage des containers"
    exit 1
fi

# Attendre un peu
echo ""
echo "⏳ Attente que les services démarrent..."
sleep 5

# Vérifier PostgreSQL
echo ""
echo "🔍 Vérification PostgreSQL..."
MAX_ATTEMPTS=30
ATTEMPT=0

while [ $ATTEMPT -lt $MAX_ATTEMPTS ]; do
    if docker-compose exec -T postgres pg_isready -U ${POSTGRES_USER:-postgres} >/dev/null 2>&1; then
        echo "✅ PostgreSQL est prêt !"
        break
    fi
    
    ATTEMPT=$((ATTEMPT + 1))
    if [ $ATTEMPT -eq $MAX_ATTEMPTS ]; then
        echo "❌ PostgreSQL n'a pas démarré après ${MAX_ATTEMPTS} tentatives"
        echo "💡 Vérifie les logs : docker-compose logs postgres"
        exit 1
    fi
    
    echo "   Tentative $ATTEMPT/$MAX_ATTEMPTS - En attente..."
    sleep 2
done

# Afficher la version PostgreSQL
docker-compose exec -T postgres psql -U ${POSTGRES_USER:-postgres} -c "SELECT version();" 2>/dev/null | head -3

# Vérifier Redis
echo ""
echo "🔍 Vérification Redis..."
MAX_ATTEMPTS=15
ATTEMPT=0

while [ $ATTEMPT -lt $MAX_ATTEMPTS ]; do
    if docker-compose exec -T redis redis-cli ping >/dev/null 2>&1; then
        echo "✅ Redis est prêt !"
        break
    fi
    
    ATTEMPT=$((ATTEMPT + 1))
    if [ $ATTEMPT -eq $MAX_ATTEMPTS ]; then
        echo "❌ Redis n'a pas démarré après ${MAX_ATTEMPTS} tentatives"
        echo "💡 Vérifie les logs : docker-compose logs redis"
        exit 1
    fi
    
    echo "   Tentative $ATTEMPT/$MAX_ATTEMPTS - En attente..."
    sleep 2
done

# Afficher la version Redis
docker-compose exec -T redis redis-cli INFO server 2>/dev/null | grep redis_version

# Afficher l'état des containers
echo ""
echo "📊 État des containers :"
docker-compose ps

echo ""
echo "🎉 Tous les services sont opérationnels !"
echo ""
echo "📊 Informations de connexion :"
echo "   PostgreSQL :"
echo "      Host     : ${DB_HOST:-localhost}"
echo "      Port     : ${DB_PORT:-5434}"
echo "      Database : ${DB_NAME:-${POSTGRES_DB:-postgres}}"
echo "      User     : ${DB_USER:-${POSTGRES_USER:-postgres}}"
echo ""
echo "   Redis :"
echo "      Host     : ${REDIS_HOST:-localhost}"
echo "      Port     : ${REDIS_PORT:-6379}"
echo ""
echo "🔧 Commandes utiles :"
echo "   Logs PostgreSQL    : docker-compose logs -f postgres"
echo "   Logs Redis         : docker-compose logs -f redis"
echo "   Logs tous services : docker-compose logs -f"
echo "   Shell PostgreSQL   : docker-compose exec postgres psql -U ${POSTGRES_USER:-postgres} -d ${DB_NAME:-postgres}"
echo "   Shell Redis        : docker-compose exec redis redis-cli"
echo "   Arrêter services   : docker-compose down"
echo "   Redémarrer         : docker-compose restart"
echo "   Tester connexions  : ./test-docker.sh"
echo ""