"""
📌 Test du GeographicScorer avec bonnes pratiques et architecture propre.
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

from src.scoring.demographie.geographic_scorer import GeographicScorer
from src.utils.config_manager import config_manager
from src.utils.cache_manager import cache_manager

# --------------------------- CONFIG LOGGING ---------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class GeographicScorerTester:
    """
    Classe pour tester le GeographicScorer avec architecture robuste.
    """

    def __init__(self):
        # Loader et services
        self.loader_config = self._create_loader_config()
        self.data_loader = InstagramDataLoader(self.loader_config, cache_manager)

        self.user_service = UserService(UserRepository(self.data_loader))
        self.post_service = PostService(PostRepository(self.data_loader))

        # Scorer
        scorer_config = config_manager.get_scorer_config("geographic")
        self.scorer = GeographicScorer(scorer_config)

        logger.info("✅ GeographicScorerTester initialisé")

    # --------------------------- CONFIGURATION ---------------------------
    def _create_loader_config(self) -> LoaderConfig:
        """Crée la configuration du loader depuis l'environnement."""
        import os

        db_config = DatabaseConfig(
            type=os.getenv("DB_TYPE", "postgresql"),
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "5432")),
            database=os.getenv("DB_NAME", "instagram_analyzer"),
            username=os.getenv("DB_USER", "postgres"),
            password=os.getenv("DB_PASSWORD", "Sam7Zou2"),
        )

        return LoaderConfig(
            cache_enabled=True,
            cache_ttl_seconds=1800,
            batch_size=1000,
            max_retries=3,
            timeout_seconds=30,
            log_level="INFO",
            database=db_config,
        )

    # --------------------------- UTILITAIRES ---------------------------
    def _get_username(self, user: UserEntityDTO) -> str:
        """Obtient le username de manière robuste."""
        for attr in ["username", "name"]:
            if hasattr(user, attr):
                val = getattr(user, attr)
                if val:
                    return val
        return "Unknown"

    # --------------------------- TESTS ---------------------------
    def test_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Test le scorer sur un utilisateur via son ID."""
        logger.info(f"🔍 Test utilisateur ID: {user_id}")

        try:
            user = self.user_service.get_user(user_id)
            if not user:
                logger.error(f"❌ Utilisateur '{user_id}' non trouvé")
                return None

            username = self._get_username(user)
            logger.info(f"✅ Utilisateur trouvé: {username} (ID: {user.id})")

            posts = self.post_service.get_user_posts(user.id)
            logger.info(f"✅ {len(posts)} posts récupérés")

            # Calcul du score
            logger.info("📊 Calcul du score géographique...")
            geographic_score = self.scorer.calculate_safe(user, posts)
            if geographic_score is None:
                logger.error("❌ Erreur lors du calcul du score")
                return None

            breakdown = self.scorer.get_geographic_breakdown(user, posts)

            result = {
                "username": username,
                "user_id": user.id,
                "nb_followers": user.nbFollowers,
                "nb_posts_analyzed": len(posts),
                "geographic_score": geographic_score,
                "breakdown": breakdown,
                "scorer_metrics": self.scorer.get_metrics(),
            }

            logger.info(f"✅ Score calculé: {geographic_score:.4f}")
            return result

        except Exception as e:
            logger.error(f"❌ Erreur lors du test: {e}", exc_info=True)
            return None

    def test_top_users(self, top_n: int = 5) -> List[Dict[str, Any]]:
        """Test le scorer sur les top N utilisateurs par followers."""
        logger.info(f"🔍 Test top {top_n} utilisateurs")
        results = []

        try:
            top_users = self.user_service.get_top_followed_users(top_n=top_n)
            if not top_users:
                logger.error("❌ Aucun utilisateur trouvé")
                return []

            for i, user in enumerate(top_users, 1):
                logger.info(f"\n{'='*60}\nTest {i}/{len(top_users)}: {self._get_username(user)}\n{'='*60}")
                result = self.test_user_by_id(user.id)
                if result:
                    results.append(result)

        except Exception as e:
            logger.error(f"❌ Erreur lors du test top users: {e}", exc_info=True)

        return results

    def test_users_list(self, user_ids: List[str]) -> List[Dict[str, Any]]:
        """Test le scorer sur une liste d'IDs utilisateurs."""
        logger.info(f"🔍 Test sur {len(user_ids)} utilisateurs")
        results = []

        for i, uid in enumerate(user_ids, 1):
            logger.info(f"\n{'='*60}\nTest {i}/{len(user_ids)}: ID {uid}\n{'='*60}")
            result = self.test_user_by_id(uid)
            if result:
                results.append(result)

        return results

    # --------------------------- EXPORT ---------------------------
    def export_results(self, results: List[Dict[str, Any]], output_file: str = "geographic_scores.json"):
        """Export des résultats vers un fichier JSON."""
        try:
            path = Path(output_file)
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=4, ensure_ascii=False, default=str)
            logger.info(f"✅ Résultats exportés: {output_file}")
        except Exception as e:
            logger.error(f"❌ Erreur export: {e}")

    # --------------------------- AFFICHAGE ---------------------------
    def print_summary(self, results: List[Dict[str, Any]]):
        """Affiche un résumé des résultats."""
        if not results:
            logger.warning("⚠️ Aucun résultat à afficher")
            return

        print("\n" + "="*80)
        print("  📊 RÉSUMÉ DES SCORES GÉOGRAPHIQUES")
        print("="*80 + "\n")

        for i, r in enumerate(results, 1):
            print(f"{i}. {r['username']} | Score: {r['geographic_score']:.4f} | Followers: {r.get('nb_followers', 0):,} | Posts: {r['nb_posts_analyzed']}")
        
        avg_score = sum(r['geographic_score'] for r in results) / len(results)
        print(f"\n📈 Score moyen: {avg_score:.4f} | Total utilisateurs: {len(results)}")

        cache_stats = cache_manager.get_stats()
        print(f"💾 Cache: {cache_stats.get('size',0)} entrées, hit rate: {cache_stats.get('hit_rate',0.0):.1%}")


# --------------------------- MAIN ---------------------------
def main():
    """Point d'entrée principal."""
    print("\n" + "="*80)
    print("  🧪 TEST DU GEOGRAPHIC SCORER")
    print("="*80 + "\n")

    tester = GeographicScorerTester()

    # Exemple test utilisateur unique
    user_id = "gavi_pierre_junior"
    results = []
    res = tester.test_user_by_id(user_id)
    if res:
        results.append(res)

    # Affichage et export
    tester.print_summary(results)
    tester.export_results(results, "output/geographic_scores.json")

    print("\n✅ Tests terminés avec succès!")


if __name__ == "__main__":
    main()
