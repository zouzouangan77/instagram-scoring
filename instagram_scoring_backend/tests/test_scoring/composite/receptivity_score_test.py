# tests/test_scoring/composite/receptivity_score_test.py

"""
Test du ReceptivityScorer avec gestion complète des erreurs.
"""

import sys
from pathlib import Path

# Ajouter le projet au PYTHONPATH
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))

print(f"✅ PYTHONPATH configuré: {project_root}")

import logging
import json
import traceback
from typing import Dict, Any, List, Optional
from datetime import datetime
from collections import defaultdict
import time

# Configuration du logging AVANT tout import
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('output/receptivity_test.log', mode='w', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)

# Test des imports critiques
print("\n🔍 Test des imports...")

try:
    from db_data.loader.data_loader import InstagramDataLoader, DatabaseConfig, LoaderConfig
    print("✅ Import: data_loader")
except ImportError as e:
    print(f"❌ Erreur import data_loader: {e}")
    traceback.print_exc()
    sys.exit(1)

try:
    from db_data.repositories.user_repository import UserRepository
    from db_data.repositories.post_repository import PostRepository
    print("✅ Import: repositories")
except ImportError as e:
    print(f"❌ Erreur import repositories: {e}")
    traceback.print_exc()
    sys.exit(1)

try:
    from db_data.services.user_service import UserService
    from db_data.services.post_service import PostService
    print("✅ Import: services")
except ImportError as e:
    print(f"❌ Erreur import services: {e}")
    traceback.print_exc()
    sys.exit(1)

try:
    from db_data.models.user.user_entity_dto import UserEntityDTO
    from db_data.models.post.post_entity_dto import PostEntityDTO
    print("✅ Import: DTOs")
except ImportError as e:
    print(f"❌ Erreur import DTOs: {e}")
    traceback.print_exc()
    sys.exit(1)

try:
    from src.scoring.core.score_pipeline import scoring_pipeline
    from src.scoring.core.score_registry import scorer_registry
    print("✅ Import: scoring core")
except ImportError as e:
    print(f"❌ Erreur import scoring core: {e}")
    traceback.print_exc()
    sys.exit(1)

try:
    from src.utils.config_manager import config_manager
    from src.utils.cache_manager import cache_manager
    print("✅ Import: utils")
except ImportError as e:
    print(f"❌ Erreur import utils: {e}")
    traceback.print_exc()
    sys.exit(1)

# Import du ReceptivityScorer
try:
    # Vérifier si le fichier existe
    receptivity_path = project_root / "src" / "scoring" / "composite" / "receptivity_scorer.py"
    if not receptivity_path.exists():
        print(f"❌ Fichier non trouvé: {receptivity_path}")
        print("\n📁 Créer le fichier receptivity_scorer.py dans src/scoring/composite/")
        sys.exit(1)
    
    from src.scoring.composite.receptivity_scorer import ReceptivityScorer
    print("✅ Import: ReceptivityScorer")
except ImportError as e:
    print(f"❌ Erreur import ReceptivityScorer: {e}")
    print(f"\n💡 Vérifier que le fichier existe: src/scoring/composite/receptivity_scorer.py")
    traceback.print_exc()
    sys.exit(1)

print("\n✅ Tous les imports réussis!\n")


class ReceptivityScorerTester:
    """Testeur pour le ReceptivityScorer."""
    
    def __init__(self, target_city: Optional[str] = None, enable_geographic_filter: bool = False):
        """Initialise le testeur."""
        print(f"🔧 Initialisation du testeur...")
        print(f"   - Ville cible: {target_city or 'Aucune'}")
        print(f"   - Filtre géographique: {'Activé' if enable_geographic_filter else 'Désactivé'}")
        
        try:
            self.loader_config = self._create_loader_config()
            print("✅ Configuration loader créée")
            
            self.data_loader = InstagramDataLoader(self.loader_config, cache_manager)
            print("✅ DataLoader initialisé")
            
            # Services
            self.user_service = UserService(
                repository=UserRepository(data_loader=self.data_loader)
            )
            self.post_service = PostService(
                repository=PostRepository(data_loader=self.data_loader)
            )
            print("✅ Services initialisés")
            
            # Configuration du ReceptivityScorer
            self.target_city = target_city
            self.enable_geographic_filter = enable_geographic_filter
            
            receptivity_config = self._create_receptivity_config()
            self.receptivity_scorer = ReceptivityScorer(receptivity_config)
            print("✅ ReceptivityScorer initialisé")
            
            logger.info(
                f"✅ ReceptivityScorerTester initialisé "
                f"(geo_filter={'ON' if enable_geographic_filter else 'OFF'}, "
                f"target_city={target_city})"
            )
            
        except Exception as e:
            print(f"❌ Erreur lors de l'initialisation: {e}")
            traceback.print_exc()
            raise
    
    def _create_loader_config(self) -> LoaderConfig:
        """Crée la configuration du loader."""
        import os
        
        print("🔑 Chargement des variables d'environnement...")
        
        db_config = DatabaseConfig(
            type=os.getenv('DB_TYPE', 'postgresql'),
            host=os.getenv('DB_HOST', 'localhost'),
            port=int(os.getenv('DB_PORT', '5432')),
            database=os.getenv('DB_NAME', 'instagram_analyzer'),
            username=os.getenv('DB_USER', 'postgres'),
            password=os.getenv('DB_PASSWORD', 'Sam7Zou2')
        )
        
        print(f"   - Type: {db_config.type}")
        print(f"   - Host: {db_config.host}")
        print(f"   - Port: {db_config.port}")
        print(f"   - Database: {db_config.database}")
        print(f"   - User: {db_config.username}")
        
        return LoaderConfig(
            cache_enabled=True,
            cache_ttl_seconds=1800,
            batch_size=1000,
            max_retries=3,
            timeout_seconds=30,
            log_level='INFO',
            database=db_config
        )
    
    def _create_receptivity_config(self) -> Dict[str, Any]:
        """Crée la configuration du ReceptivityScorer."""
        config = {
            'religious_interest': 0.30,
            'community_engagement': 0.25,
            'profile_authenticity': 0.25,
            'activity_level': 0.20,
            'geographic_filter_enabled': self.enable_geographic_filter,
            'target_city': self.target_city,
            'min_geographic_score': 0.5
        }
        
        if self.enable_geographic_filter:
            config['geographic_weight'] = 0.15
        
        return config
    
    def _get_username(self, user) -> str:
        """Obtient le username de manière robuste."""
        for attr in ['username', 'name']:
            if hasattr(user, attr):
                value = getattr(user, attr)
                if value:
                    return value
        return "Unknown"
    
    def test_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Test le scorer sur un utilisateur."""
        print(f"\n{'='*70}")
        print(f"🔍 Test pour l'utilisateur: {user_id}")
        print(f"{'='*70}")
        
        try:
            # 1. Récupérer l'utilisateur
            print("📥 Récupération de l'utilisateur...")
            user = self.user_service.get_user(user_id)
            
            if not user:
                print(f"❌ Utilisateur '{user_id}' non trouvé")
                return None
            
            username = self._get_username(user)
            print(f"✅ Utilisateur trouvé: {username}")
            print(f"   ID: {user.id}")
            print(f"   Bio: {user.biography[:50] if user.biography else 'N/A'}...")
            
            # 2. Récupérer les posts
            print("📥 Récupération des posts...")
            posts = self.post_service.get_user_posts(user.id)
            print(f"✅ {len(posts)} posts récupérés")
            
            if not posts:
                print("⚠️  Aucun post trouvé, analyse limitée")
            
            # 3. Calculer les scores des composants
            print("\n📊 Calcul des scores des composants...")
            
            scorer_names = ['religious', 'engagement', 'authenticity', 'activity']
            if self.enable_geographic_filter:
                scorer_names.append('geographic')
            
            scoring_result = scoring_pipeline.calculate_scores(
                user=user,
                posts=posts,
                scorer_names=scorer_names,
                include_metadata=True
            )
            
            print("✅ Scores des composants:")
            for name, score in scoring_result['scores'].items():
                print(f"   - {name}: {score:.4f}")
            
            # 4. Calculer le score de réceptivité
            print("\n📊 Calcul du score de réceptivité...")
            
            self.receptivity_scorer.set_dependency_scores(scoring_result['scores'])
            receptivity_score = self.receptivity_scorer.calculate_safe(user, posts)
            
            print(f"✅ Score de réceptivité: {receptivity_score:.4f}")
            
            # 5. Construire le résultat
            result = {
                'username': username,
                'user_id': user.id,
                'nb_followers': user.nbFollowers if hasattr(user, 'nbFollowers') else 0,
                'nb_posts_analyzed': len(posts),
                'timestamp': datetime.now().isoformat(),
                'receptivity_score': receptivity_score,
                'component_scores': scoring_result['scores'],
                'classification': self._classify_receptivity(receptivity_score)
            }
            
            return result
            
        except Exception as e:
            print(f"\n❌ ERREUR lors du test: {e}")
            traceback.print_exc()
            return None
    
    def _classify_receptivity(self, score: float) -> Dict[str, str]:
        """Classifie le niveau de réceptivité."""
        if score >= 0.8:
            return {'level': 'very_high', 'description': 'Très haute réceptivité'}
        elif score >= 0.6:
            return {'level': 'high', 'description': 'Haute réceptivité'}
        elif score >= 0.4:
            return {'level': 'moderate', 'description': 'Réceptivité modérée'}
        elif score >= 0.2:
            return {'level': 'low', 'description': 'Faible réceptivité'}
        else:
            return {'level': 'very_low', 'description': 'Très faible réceptivité'}
    
    def print_summary(self, results: List[Dict[str, Any]]) -> None:
        """Affiche un résumé des résultats."""
        if not results:
            print("\n⚠️  Aucun résultat à afficher")
            return
        
        print("\n" + "="*80)
        print("  📊 RÉSUMÉ DES SCORES DE RÉCEPTIVITÉ")
        print("="*80 + "\n")
        
        for i, result in enumerate(results, 1):
            print(f"{i}. {result['username']}")
            print(f"   Score de réceptivité: {result['receptivity_score']:.4f}")
            print(f"   Classification: {result['classification']['description']}")
            print(f"   Followers: {result.get('nb_followers', 0):,}")
            print(f"   Posts analysés: {result['nb_posts_analyzed']}")
            
            print(f"   Composants:")
            for name, score in result['component_scores'].items():
                print(f"     - {name}: {score:.4f}")
            print()
    
    def export_results(self, results: Any, output_file: str = "receptivity_scores.json") -> None:
        """Export les résultats."""
        try:
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=4, ensure_ascii=False, default=str)
            
            print(f"\n✅ Résultats exportés: {output_file}")
            
        except Exception as e:
            print(f"\n❌ Erreur export: {e}")
            traceback.print_exc()


def main():
    """Point d'entrée principal."""
    print("\n" + "="*80)
    print("  🧪 TEST DU RECEPTIVITY SCORER")
    print("="*80 + "\n")
    
    try:
        # Initialiser le testeur
        print("🚀 Initialisation du testeur...\n")
        
        tester = ReceptivityScorerTester(
            target_city=None,
            enable_geographic_filter=False
        )
        
        print("\n" + "="*80)
        print("  TEST: Utilisateur individuel")
        print("="*80)
        
        # Test sur un utilisateur
        user_id = "gavi_pierre_junior"
        result = tester.test_user_by_id(user_id)
        
        if result:
            results = [result]
            tester.print_summary(results)
            tester.export_results(results, "output/receptivity_individual.json")
            print("\n✅ Test terminé avec succès!")
        else:
            print("\n❌ Le test a échoué")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrompus par l'utilisateur")
    except Exception as e:
        print(f"\n❌ ERREUR FATALE: {e}")
        traceback.print_exc()
        
        print("\n🔍 DIAGNOSTIC:")
        print("1. Vérifier que la base de données est accessible")
        print("2. Vérifier que l'utilisateur 'gavi_pierre_junior' existe")
        print("3. Vérifier les logs: output/receptivity_test.log")
        print("4. Vérifier la configuration: config/scoring_config.yaml")


if __name__ == "__main__":
    main()