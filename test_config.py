"""
Script de test pour vérifier la configuration Docker.
"""

import os
import sys
from pathlib import Path

# Ajouter le projet au path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

def load_env():
    env_file = PROJECT_ROOT / '.env'
    if env_file.exists():
        print(f"✅ Fichier .env trouvé: {env_file}")
        load_dotenv(env_file)
        print("✅ Variables d'environnement chargées\n")
    else:
        print(f"⚠️  Fichier .env introuvable: {env_file}\n")


def test_all():
    """Test complet de la configuration"""
    print("=" * 60)
    print("🧪 TEST DE CONFIGURATION DOCKER")
    print("=" * 60)
    print()
    
    # Charger .env
    load_env()
    
    # Test de la config centralisée
    try:
        from db_data.database import (
            get_database_config,
            get_redis_config,
            test_database_connection,
            test_redis_connection,
          
        )
        
       
        print()
        
        print("1️⃣  Test PostgreSQL...")
        if test_database_connection():
            print("   ✅ PostgreSQL OK\n")
        else:
            print("   ❌ PostgreSQL ÉCHEC\n")
        
        print("2️⃣  Test Redis...")
        if test_redis_connection():
            print("   ✅ Redis OK\n")
        else:
            print("   ❌ Redis ÉCHEC\n")
        
    except Exception as e:
        print(f"❌ Erreur: {e}")
        import traceback
        traceback.print_exc()
    
    print("=" * 60)

if __name__ == "__main__":
    test_all()