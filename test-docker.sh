#!/bin/bash
# test-docker.sh
# Script pour tester les connexions PostgreSQL et Redis

set -e

echo "🧪 Test des services Docker..."
echo ""

# Charger les variables d'environnement (filtrer commentaires et lignes vides)
if [ -f .env ]; then
    set -a
    source <(grep -v '^#' .env | grep -v '^$' | sed 's/\r$//')
    set +a
else
    echo "⚠️  Fichier .env introuvable, utilisation des valeurs par défaut"
fi

# Variables avec valeurs par défaut
POSTGRES_USER=${POSTGRES_USER:-postgres}
POSTGRES_DB=${POSTGRES_DB:-postgres}
DB_NAME=${DB_NAME:-$POSTGRES_DB}

# ==================== TEST POSTGRESQL ====================
echo "1️⃣  Test PostgreSQL"
echo "────────────────────────────────────────"

# Vérifier que le container tourne
if ! docker-compose ps postgres | grep -q "Up"; then
    echo "❌ Container PostgreSQL n'est pas démarré"
    echo "💡 Lance : ./start-docker.sh"
    exit 1
fi

# Test de connexion
echo "🔌 Test de connexion..."
if docker-compose exec -T postgres pg_isready -U $POSTGRES_USER >/dev/null 2>&1; then
    echo "✅ PostgreSQL est accessible"
else
    echo "❌ PostgreSQL n'est pas accessible"
    exit 1
fi

# Version PostgreSQL
echo ""
echo "📦 Version PostgreSQL :"
docker-compose exec -T postgres psql -U $POSTGRES_USER -d $DB_NAME -c "SELECT version();" 2>/dev/null | grep PostgreSQL

# Liste des bases de données
echo ""
echo "💾 Bases de données disponibles :"
docker-compose exec -T postgres psql -U $POSTGRES_USER -d postgres -c "\l" 2>/dev/null | grep -E "Name|$DB_NAME|postgres" | head -10

# Nombre de connexions actives
echo ""
echo "🔗 Connexions actives :"
docker-compose exec -T postgres psql -U $POSTGRES_USER -d $DB_NAME -c "SELECT count(*) as connections FROM pg_stat_activity;" 2>/dev/null

# Taille de la base de données
echo ""
echo "📊 Taille de la base de données :"
docker-compose exec -T postgres psql -U $POSTGRES_USER -d $DB_NAME -c "SELECT pg_size_pretty(pg_database_size('$DB_NAME')) AS db_size;" 2>/dev/null

# Liste des tables (si existent)
echo ""
echo "📋 Tables dans la base '$DB_NAME' :"
TABLE_COUNT=$(docker-compose exec -T postgres psql -U $POSTGRES_USER -d $DB_NAME -c "\dt" 2>/dev/null | grep -c "public" || echo "0")

if [ "$TABLE_COUNT" -gt 0 ]; then
    docker-compose exec -T postgres psql -U $POSTGRES_USER -d $DB_NAME -c "\dt" 2>/dev/null | head -20
    echo ""
    echo "✅ $TABLE_COUNT table(s) trouvée(s)"
    
    # Compter les enregistrements par table
    echo ""
    echo "📊 Nombre d'enregistrements par table :"
    docker-compose exec -T postgres psql -U $POSTGRES_USER -d $DB_NAME 2>/dev/null << 'EOF'
SELECT 
    schemaname,
    tablename,
    n_live_tup AS row_count
FROM pg_stat_user_tables
ORDER BY n_live_tup DESC
LIMIT 10;
EOF
else
    echo "ℹ️  Aucune table trouvée (base vide)"
fi

# ==================== TEST REDIS ====================
echo ""
echo "2️⃣  Test Redis"
echo "────────────────────────────────────────"

# Vérifier que le container tourne
if ! docker-compose ps redis | grep -q "Up"; then
    echo "❌ Container Redis n'est pas démarré"
    echo "💡 Lance : ./start-docker.sh"
    exit 1
fi

# Test PING
echo "🔌 Test de connexion..."
REDIS_RESPONSE=$(docker-compose exec -T redis redis-cli ping 2>/dev/null)

if [ "$REDIS_RESPONSE" = "PONG" ]; then
    echo "✅ Redis est accessible (PONG)"
else
    echo "❌ Redis n'est pas accessible"
    exit 1
fi

# Version Redis
echo ""
echo "📦 Version Redis :"
docker-compose exec -T redis redis-cli INFO server 2>/dev/null | grep redis_version

# Informations mémoire
echo ""
echo "💾 Utilisation mémoire :"
docker-compose exec -T redis redis-cli INFO memory 2>/dev/null | grep -E "used_memory_human|maxmemory_human"

# Nombre de clés
echo ""
echo "🔑 Nombre de clés dans Redis :"
for db in 0 1 2; do
    KEYS=$(docker-compose exec -T redis redis-cli -n $db DBSIZE 2>/dev/null | grep -oE '[0-9]+')
    if [ -n "$KEYS" ] && [ "$KEYS" -gt 0 ]; then
        echo "   DB$db : $KEYS clé(s)"
    fi
done

# Test d'écriture/lecture
echo ""
echo "✍️  Test écriture/lecture :"
docker-compose exec -T redis redis-cli SET test_key "Hello from test-docker.sh" >/dev/null 2>&1
TEST_VALUE=$(docker-compose exec -T redis redis-cli GET test_key 2>/dev/null)
if [ "$TEST_VALUE" = "Hello from test-docker.sh" ]; then
    echo "✅ Écriture/Lecture fonctionnent correctement"
    docker-compose exec -T redis redis-cli DEL test_key >/dev/null 2>&1
else
    echo "⚠️  Problème avec l'écriture/lecture"
fi

# ==================== RÉSUMÉ ====================
echo ""
echo "3️⃣  État des containers"
echo "────────────────────────────────────────"
docker-compose ps

echo ""
echo "✅ Tests terminés avec succès !"
echo ""
echo "💡 Commandes utiles :"
echo "   Accéder à PostgreSQL : docker-compose exec postgres psql -U $POSTGRES_USER -d $DB_NAME"
echo "   Accéder à Redis      : docker-compose exec redis redis-cli"
echo "   Voir les logs        : docker-compose logs -f"
echo ""