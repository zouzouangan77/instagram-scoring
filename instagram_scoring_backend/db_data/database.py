"""
Configuration centralisée pour les connexions base de données et cache.
Utilise les variables d'environnement définies dans .env
"""

import os
from typing import Dict, Any


def get_database_config() -> Dict[str, Any]:
    """
    Récupère la configuration de la base de données depuis les variables d'environnement.
    
    Returns:
        Configuration PostgreSQL
    """
    return {
        'type': os.environ.get('DB_TYPE', 'postgresql'),
        'host': os.environ.get('DB_HOST', 'localhost'),
        'port': int(os.environ.get('DB_PORT', 5434)),
        'database': os.environ.get('DB_NAME', 'instagram_scraping_db'),
        'username': os.environ.get('DB_USER', 'user-app-insta'),
        'password': os.environ.get('DB_PASSWORD', 'AedrtPOKD14')
    }


def get_redis_config() -> Dict[str, Any]:
    """
    Récupère la configuration Redis depuis les variables d'environnement.
    
    Returns:
        Configuration Redis
    """
    return {
        'host': os.environ.get('REDIS_HOST', 'localhost'),
        'port': int(os.environ.get('REDIS_PORT', 6379)),
        'db': int(os.environ.get('REDIS_DB', 0)),
        'password': os.environ.get('REDIS_PASSWORD', None)
    }


def get_celery_config() -> Dict[str, Any]:
    """
    Récupère la configuration Celery depuis les variables d'environnement.
    
    Returns:
        Configuration Celery
    """
    return {
        'broker_url': os.environ.get('CELERY_BROKER_URL', 'redis://localhost:6379/1'),
        'result_backend': os.environ.get('CELERY_RESULT_BACKEND', 'redis://localhost:6379/2')
    }


def test_database_connection() -> bool:
    """
    Teste la connexion à PostgreSQL en gérant les encodages non UTF-8.
    """
    import psycopg2

    config = get_database_config()

    try:
        conn = psycopg2.connect(
            host=config['host'],
            port=config['port'],
            database=config['database'],
            user=config['username'],
            password=config['password'],
            connect_timeout=5,
            options='-c client_encoding=LATIN1'  # ✅ ajoute cette ligne
        )
        conn.close()
        return True
    except UnicodeDecodeError as e:
        print(f"⚠️  Erreur d'encodage PostgreSQL (message non UTF-8) : {e}")
        print("   💡 Essaie de vérifier l’encodage de la base : il doit être UTF8.")
        return False
    except Exception as e:
        print(f"❌ Erreur connexion PostgreSQL: {e}")
        return False




def test_redis_connection() -> bool:
    """
    Teste la connexion à Redis.
    
    Returns:
        True si connexion réussie, False sinon
    """
    try:
        import redis
        config = get_redis_config()
        
        client = redis.Redis(
            host=config['host'],
            port=config['port'],
            db=config['db'],
            password=config['password'],
            socket_connect_timeout=5
        )
        
        client.ping()
        client.close()
        return True
    except Exception as e:
        print(f"❌ Erreur connexion Redis: {e}")
        return False


if __name__ == "__main__":
    """Test des connexions."""
    print("🧪 Test des connexions...")
    print()
    
    print("1️⃣ Test PostgreSQL...")
    if test_database_connection():
        print("   ✅ PostgreSQL OK")
    else:
        print("   ❌ PostgreSQL ÉCHEC")
    
    print()
    print("2️⃣ Test Redis...")
    if test_redis_connection():
        print("   ✅ Redis OK")
    else:
        print("   ❌ Redis ÉCHEC")
    
    print()
    print("📋 Configuration actuelle:")
    print(f"   DB:    {get_database_config()['host']}:{get_database_config()['port']}")
    print(f"   Redis: {get_redis_config()['host']}:{get_redis_config()['port']}")