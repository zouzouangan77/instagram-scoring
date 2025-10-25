"""
Test du authenticityScorer avec bonnes pratiques.
"""

import sys
from pathlib import Path
import json
import logging
from typing import Dict, Any, List, Optional

# Ajouter le projet au PYTHONPATH
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from db_data.loader.data_loader import InstagramDataLoader, DatabaseConfig, LoaderConfig
from db_data.repositories.user_repository import UserRepository
from db_data.repositories.post_repository import PostRepository
from db_data.services.user_service import UserService
from db_data.services.post_service import PostService
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO

from src.scoring.content.authenticity_scorer import AuthenticityScorer
from src.utils.config_manager import config_manager
from src.utils.cache_manager import cache_manager

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class authenticityScorerTester:
    """
    Classe pour tester le authenticityScorer avec une architecture propre.
    """
    
    def __init__(self):
        """Initialise le testeur."""
        self.loader_config = self._create_loader_config()
        self.data_loader = InstagramDataLoader(self.loader_config, cache_manager)
        
        # Services
        self.user_service = UserService(
            repository=UserRepository(data_loader=self.data_loader)
        )
        self.post_service = PostService(
            repository=PostRepository(data_loader=self.data_loader)
        )
        
        # Scorer
        scorer_config = config_manager.get_scorer_config('authenticity')
        self.scorer = AuthenticityScorer(scorer_config)
        
        logger.info("✅ authenticityScorerTester initialisé")
    
    def _create_loader_config(self) -> LoaderConfig:
        """Crée la configuration du loader depuis l'environnement."""
        import os
        
        db_config = DatabaseConfig(
            type=os.getenv('DB_TYPE', 'postgresql'),
            host=os.getenv('DB_HOST', 'localhost'),
            port=int(os.getenv('DB_PORT', '5432')),
            database=os.getenv('DB_NAME', 'instagram_analyzer'),
            username=os.getenv('DB_USER', 'postgres'),
            password=os.getenv('DB_PASSWORD', 'Sam7Zou2')
        )
        
        return LoaderConfig(
            cache_enabled=True,
            cache_ttl_seconds=1800,  # 30 minutes
            batch_size=1000,
            max_retries=3,
            timeout_seconds=30,
            log_level='INFO',
            database=db_config
        )
    
    def _get_username(self, user) -> str:
        """
        Obtient le username de manière robuste.
        
        Args:
            user: Instance de UserEntity ou UserEntityDTO
            
        Returns:
            Username ou "Unknown"
        """
        # Essayer différents attributs possibles
        for attr in ['username', 'name']:
            if hasattr(user, attr):
                value = getattr(user, attr)
                if value:
                    return value
        return "Unknown"
    
    def test_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Test le scorer sur un utilisateur via son ID.
        
        Args:
            user_id: ID de l'utilisateur
            
        Returns:
            Résultats du scoring ou None
        """
        logger.info(f"🔍 Test pour l'utilisateur ID: {user_id}")
        
        try:
            # 1. Récupérer l'utilisateur via le service
            user = self.user_service.get_user(user_id)
            
            if not user:
                logger.error(f"❌ Utilisateur ID '{user_id}' non trouvé")
                return None
            
            username = self._get_username(user)
            logger.info(f"✅ Utilisateur trouvé: {username} (ID: {user.id})")
            
            # 2. Récupérer les posts
            posts = self.post_service.get_user_posts(user.id)
            logger.info(f"✅ {len(posts)} posts récupérés")
            
            if not posts:
                logger.warning(f"⚠️  Aucun post pour {username}")
                return None
            
            # 3. Calculer le score
            logger.info("📊 Calcul du score de authenticity...")
            authenticity_score = self.scorer.calculate_safe(user, posts)
            
            # 4. Obtenir le détail
            breakdown = self.scorer.get_authenticity_breakdown(user, posts)
            
            # 5. Construire le résultat
            result = {
                'username': username,
                'user_id': user.id,
                'nb_followers': user.nbFollowers,
                'nb_posts_analyzed': len(posts),
                'authenticity_score': authenticity_score,
                'breakdown': breakdown,
                'scorer_metrics': self.scorer.get_metrics()
            }
            
            logger.info(f"✅ Score calculé: {authenticity_score:.4f}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Erreur lors du test: {e}", exc_info=True)
            return None
    
    def test_top_users(self, top_n: int = 5) -> List[Dict[str, Any]]:
        """
        Test le scorer sur les top N utilisateurs par followers.
        
        Args:
            top_n: Nombre d'utilisateurs à tester
            
        Returns:
            Liste des résultats
        """
        logger.info(f"🔍 Test sur les top {top_n} utilisateurs")
        
        try:
            # Récupérer les top utilisateurs via le service
            top_users = self.user_service.get_top_followed_users(top_n=top_n)
            
            if not top_users:
                logger.error("❌ Aucun utilisateur trouvé")
                return []
            
            logger.info(f"✅ {len(top_users)} utilisateurs récupérés")
            
            results = []
            
            for i, user in enumerate(top_users, 1):
                username = self._get_username(user)
                logger.info(f"\n{'='*60}")
                logger.info(f"Test {i}/{len(top_users)}: {username}")
                logger.info(f"{'='*60}")
                
                result = self.test_user_by_id(user.id)
                
                if result:
                    results.append(result)
                
                # Petit délai entre les utilisateurs
                import time
                time.sleep(0.5)
            
            return results
            
        except Exception as e:
            logger.error(f"❌ Erreur lors du test des top users: {e}", exc_info=True)
            return []
    
    def test_users_list(self, user_ids: List[str]) -> List[Dict[str, Any]]:
        """
        Test le scorer sur une liste d'IDs utilisateurs.
        
        Args:
            user_ids: Liste d'IDs utilisateurs
            
        Returns:
            Liste des résultats
        """
        logger.info(f"🔍 Test sur {len(user_ids)} utilisateurs")
        
        results = []
        
        for i, user_id in enumerate(user_ids, 1):
            logger.info(f"\n{'='*60}")
            logger.info(f"Test {i}/{len(user_ids)}: ID {user_id}")
            logger.info(f"{'='*60}")
            
            result = self.test_user_by_id(user_id)
            
            if result:
                results.append(result)
            
            # Petit délai entre les utilisateurs
            import time
            time.sleep(0.5)
        
        return results
    
    def export_results(self, results: List[Dict[str, Any]], 
                      output_file: str = "authenticity_scores.json") -> None:
        """
        Export les résultats vers un fichier JSON.
        
        Args:
            results: Résultats à exporter
            output_file: Chemin du fichier de sortie
        """
        try:
            # Créer le dossier de sortie si nécessaire
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=4, ensure_ascii=False, default=str)
            
            logger.info(f"✅ Résultats exportés: {output_file}")
            
        except Exception as e:
            logger.error(f"❌ Erreur export: {e}")
    
    def print_summary(self, results: List[Dict[str, Any]]) -> None:
        """
        Affiche un résumé des résultats.
        
        Args:
            results: Résultats à résumer
        """
        if not results:
            logger.warning("⚠️  Aucun résultat à afficher")
            return
        
        print("\n" + "="*80)
        print("  📊 RÉSUMÉ DES SCORES DE authenticity")
        print("="*80 + "\n")
        
        for i, result in enumerate(results, 1):
            print(f"{i}. {result['username']}")
            print(f"   Score: {result['authenticity_score']:.4f}")
            print(f"   Followers: {result.get('nb_followers', 0):,}")
            print(f"   Posts analysés: {result['nb_posts_analyzed']}")
            
            if 'breakdown' in result and result['breakdown']:
                breakdown = result['breakdown']
                print(f"   Détails:")
                print(f"     - authenticity positif: {breakdown.get('positive_authenticity', 0):.3f}")
                print(f"     - Émotions spirituelles: {breakdown.get('spiritual_emotions', 0):.3f}")
                print(f"     - Spirituel vs Matériel: {breakdown.get('spiritual_vs_material', 0):.3f}")
            
            print()
        
        # Statistiques globales
        if results:
            avg_score = sum(r['authenticity_score'] for r in results if r['authenticity_score']) / len(results)
            total_posts = sum(r['nb_posts_analyzed'] for r in results)
            
            print(f"📈 Score moyen: {avg_score:.4f}")
            print(f"📊 Total utilisateurs: {len(results)}")
            print(f"📄 Total posts analysés: {total_posts:,}")
        
        # Stats du cache
        cache_stats = cache_manager.get_stats()
        print(f"\n💾 Cache: {cache_stats.get('size', 0)} entrées, "
                f"hit rate: {cache_stats.get('hit_rate', 0.0):.1%}")


def main():
    """Point d'entrée principal."""
    print("\n" + "="*80)
    print("  🧪 TEST DU authenticity SCORER")
    print("="*80 + "\n")
    
    try:
        # Initialiser le testeur
        tester = authenticityScorerTester()
        
        # ============================================
        # Option 1: Test sur un utilisateur spécifique par ID
        # ============================================
        user_id = "gavi_pierre_junior"
        results = []
        result = tester.test_user_by_id(user_id)
        if result:
            results.append(result)
        
        # ============================================
        # Option 2: Test sur les top N utilisateurs
        # ============================================
        #results = tester.test_top_users(top_n=5)
        
        # ============================================
        # Option 3: Test sur une liste d'IDs spécifiques
        # ============================================
        # user_ids = ["id1", "id2", "id3"]
        # results = tester.test_users_list(user_ids)
        
        # Afficher le résumé
        tester.print_summary(results)
        
        # Exporter les résultats
        tester.export_results(results, "output/authenticity_scores.json")
        
        print("\n✅ Tests terminés avec succès!")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrompus par l'utilisateur")
    except Exception as e:
        logger.error(f"❌ Erreur fatale: {e}", exc_info=True)


if __name__ == "__main__":
    main()