"""
Script de test pour vérifier la récupération des données depuis la base de données.
"""

import sys
from pathlib import Path

# Ajouter le répertoire racine au PYTHONPATH
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

print(f"📂 Chemin du projet ajouté: {project_root}\n")

import logging

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Imports avec gestion d'erreurs détaillée
try:
    print("📦 Import de data_loader...")
    from db_data.loader.data_loader import InstagramDataLoader, DatabaseConfig, LoaderConfig
    print("✅ data_loader importé")
    
    print("📦 Import de user_entity_dto...")
    from db_data.models.user.user_entity_dto import UserEntityDTO
    print("✅ user_entity_dto importé")
    
    print("📦 Import de user_repository...")
    from db_data.repositories.user_repository import UserRepository
    print("✅ user_repository importé")
    
    print("📦 Import de user_service...")
    from db_data.services.user_service import UserService
    print("✅ user_service importé")
    
    print("\n✅ Tous les modules importés avec succès!\n")
    
except ImportError as e:
    print(f"\n❌ Erreur d'import: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)


def create_test_config() -> LoaderConfig:
    """Crée la configuration pour les tests."""
    db_config = DatabaseConfig(
        type='postgresql',
        host='localhost',
        port=5432,
        database='instagram_analyzer',
        username='postgres',
        password='Sam7Zou2'
    )
    
    return LoaderConfig(
        cache_enabled=False,
        cache_ttl_seconds=3600,
        batch_size=100,
        max_retries=3,
        timeout_seconds=30,
        log_level='INFO',
        database=db_config
    )


def print_separator(title: str):
    """Affiche un séparateur visuel."""
    print("\n" + "="*80)
    print(f"  {title}")
    print("="*80 + "\n")


def test_1_database_connection():
    """Test 1: Connexion à la base de données."""
    print_separator("TEST 1: Connexion à la base de données")
    
    try:
        config = create_test_config()
        loader = InstagramDataLoader(config)
        
        query = "SELECT COUNT(*) as count FROM public.\"user\" WHERE enable = %s"
        result = loader.load_from_database(query, params=(True,))
        
        if result and len(result) > 0:
            count = result[0]['count']
            print(f"✅ Connexion réussie!")
            print(f"📊 Nombre d'utilisateurs actifs dans la DB: {count:,}")
            return True
        else:
            print("❌ Aucun résultat retourné")
            return False
            
    except Exception as e:
        print(f"❌ Erreur de connexion: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_2_user_repository():
    """Test 2: Récupération via Repository."""
    print_separator("TEST 2: UserRepository - get_all_users()")
    
    try:
        config = create_test_config()
        loader = InstagramDataLoader(config)
        repository = UserRepository(data_loader=loader)
        
        users = repository.get_all_users(limit=3)
        
        if not users:
            print("⚠️  Aucun utilisateur trouvé")
            return False
        
        print(f"✅ {len(users)} utilisateurs récupérés\n")
        
        for i, user in enumerate(users, 1):
            print(f"👤 Utilisateur {i}:")
            print(f"   ID: {user.id}")
            print(f"   Nom: {user.name}")
            print(f"   Followers: {user.nbFollowers:,}" if user.nbFollowers else "   Followers: N/A")
            print()
        
        return True
        
    except Exception as e:
        print(f"❌ Erreur: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_3_user_service():
    """Test 3: Récupération via Service."""
    print_separator("TEST 3: UserService - list_users()")
    
    try:
        service = UserService()
        users = service.list_users(limit=3)
        
        if not users:
            print("⚠️  Aucun utilisateur trouvé")
            return False
        
        print(f"✅ {len(users)} utilisateurs récupérés\n")
        
        for i, user in enumerate(users, 1):
            print(f"👤 Utilisateur {i}: {user.name} ({user.nbFollowers or 0:,} followers)")
        
        return True
        
    except Exception as e:
        print(f"❌ Erreur: {e}")
        import traceback
        traceback.print_exc()
        return False


def run_tests():
    """Exécute les tests."""
    print("\n" + "="*80)
    print("  🧪 TESTS DE RÉCUPÉRATION DES DONNÉES")
    print("="*80)
    
    tests = [
        ("Connexion DB", test_1_database_connection),
        ("Repository", test_2_user_repository),
        ("Service", test_3_user_service),
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        try:
            results[test_name] = test_func()
        except Exception as e:
            print(f"❌ Erreur dans {test_name}: {e}")
            results[test_name] = False
    
    # Résumé
    print_separator("RÉSUMÉ")
    
    for test_name, success in results.items():
        status = "✅" if success else "❌"
        print(f"{status} {test_name}")
    
    passed = sum(1 for r in results.values() if r)
    total = len(results)
    print(f"\n📊 {passed}/{total} tests réussis")
    
    return all(results.values())


if __name__ == "__main__":
    try:
        success = run_tests()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ Erreur fatale: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)