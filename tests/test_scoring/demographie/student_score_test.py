"""
Test du StudentScorer avec bonnes pratiques.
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

from src.scoring.demographie.student_scorer import StudentScorer
from src.utils.config_manager import config_manager
from src.utils.cache_manager import cache_manager

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class StudentScorerTester:
    """
    Classe pour tester le StudentScorer avec une architecture propre.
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
        scorer_config = config_manager.get_scorer_config('student')
        self.scorer = StudentScorer(scorer_config)
        
        logger.info("✅ StudentScorerTester initialisé")
    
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
            
            # 3. Calculer le score
            logger.info("📊 Calcul du score étudiant...")
            student_score = self.scorer.calculate_safe(user, posts)
            
            if student_score is None:
                logger.error("❌ Erreur lors du calcul du score")
                return None
            
            # 4. Obtenir le détail
            breakdown = self.scorer.get_student_breakdown(user, posts)
            
            # 5. Construire le résultat
            result = {
                'username': username,
                'user_id': user.id,
                'nb_followers': user.nbFollowers,
                'nb_posts_analyzed': len(posts),
                'student_score': student_score,
                'breakdown': breakdown,
                'scorer_metrics': self.scorer.get_metrics()
            }
            
            logger.info(f"✅ Score calculé: {student_score:.4f}")
            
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
                      output_file: str = "student_scores.json") -> None:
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
        print("  🎓 RÉSUMÉ DES SCORES ÉTUDIANTS")
        print("="*80 + "\n")
        
        for i, result in enumerate(results, 1):
            print(f"{i}. {result['username']}")
            print(f"   Score étudiant: {result['student_score']:.4f}")
            print(f"   Followers: {result.get('nb_followers', 0):,}")
            print(f"   Posts analysés: {result['nb_posts_analyzed']}")
            
            if 'breakdown' in result and result['breakdown']:
                breakdown = result['breakdown']
                
                # Afficher les composants principaux
                if 'component_scores' in breakdown:
                    components = breakdown['component_scores']
                    print(f"   Composants:")
                    
                    for comp_name, comp_data in components.items():
                        if isinstance(comp_data, dict):
                            score = comp_data.get('score', 0)
                            weight = comp_data.get('weight', 0)
                            contribution = comp_data.get('contribution', 0)
                            print(f"     - {comp_name}: {score:.3f} "
                                  f"(poids: {weight:.2f}, contribution: {contribution:.3f})")
                
                # Afficher les indicateurs détectés
                if 'detected_indicators' in breakdown:
                    indicators = breakdown['detected_indicators']
                    
                    if indicators.get('student_keywords'):
                        keywords = indicators['student_keywords']
                        print(f"   Mots-clés détectés:")
                        if keywords.get('bio'):
                            print(f"     - Bio: {', '.join(keywords['bio'][:5])}")
                        if keywords.get('posts'):
                            print(f"     - Posts: {', '.join(keywords['posts'][:5])}")
                    
                    if indicators.get('academic_contexts'):
                        contexts = indicators['academic_contexts']
                        print(f"   Contextes académiques:")
                        print(f"     - Diplômes: {contexts.get('degrees_mentioned', 0)}")
                        print(f"     - Institutions: {contexts.get('institutions_mentioned', 0)}")
                        print(f"     - Contextes: {contexts.get('academic_contexts', 0)}")
                
                # Afficher l'évaluation de probabilité
                if 'probability_assessment' in breakdown:
                    assessment = breakdown['probability_assessment']
                    print(f"   Évaluation:")
                    print(f"     - Niveau: {assessment.get('level', 'N/A')}")
                    print(f"     - Description: {assessment.get('description', 'N/A')}")
            
            print()
        
        # Statistiques globales
        if results:
            avg_score = sum(r['student_score'] for r in results if r['student_score']) / len(results)
            total_posts = sum(r['nb_posts_analyzed'] for r in results)
            
            print(f"📈 Score moyen: {avg_score:.4f}")
            print(f"📊 Total utilisateurs: {len(results)}")
            print(f"📄 Total posts analysés: {total_posts:,}")
            
            # Distribution des niveaux de probabilité
            from collections import Counter
            levels = []
            for result in results:
                breakdown = result.get('breakdown', {})
                assessment = breakdown.get('probability_assessment', {})
                level = assessment.get('level')
                if level:
                    levels.append(level)
            
            if levels:
                level_counts = Counter(levels)
                print(f"\n🎯 Distribution des probabilités:")
                level_order = ['very_high', 'high', 'moderate', 'low', 'minimal']
                for level in level_order:
                    count = level_counts.get(level, 0)
                    if count > 0:
                        print(f"   - {level}: {count} utilisateur(s)")
            
            # Statistiques sur les indicateurs
            total_bio_keywords = 0
            total_post_keywords = 0
            
            for result in results:
                breakdown = result.get('breakdown', {})
                indicators = breakdown.get('detected_indicators', {})
                keywords = indicators.get('student_keywords', {})
                
                total_bio_keywords += len(keywords.get('bio', []))
                total_post_keywords += len(keywords.get('posts', []))
            
            if total_bio_keywords > 0 or total_post_keywords > 0:
                print(f"\n🔍 Indicateurs détectés:")
                print(f"   - Mots-clés bio: {total_bio_keywords}")
                print(f"   - Mots-clés posts: {total_post_keywords}")
        
        # Stats du cache
        cache_stats = cache_manager.get_stats()
        print(f"\n💾 Cache: {cache_stats.get('size', 0)} entrées, "
              f"hit rate: {cache_stats.get('hit_rate', 0.0):.1%}")


def main():
    """Point d'entrée principal."""
    print("\n" + "="*80)
    print("  🧪 TEST DU STUDENT SCORER")
    print("="*80 + "\n")
    
    try:
        # Initialiser le testeur
        tester = StudentScorerTester()
        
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
        # Décommenter pour tester sur plusieurs utilisateurs
        # results = tester.test_top_users(top_n=5)
        
        # ============================================
        # Option 3: Test sur une liste d'IDs spécifiques
        # ============================================
        # user_ids = ["user_id_1", "user_id_2", "user_id_3"]
        # results = tester.test_users_list(user_ids)
        
        # Afficher le résumé
        tester.print_summary(results)
        
        # Exporter les résultats
        tester.export_results(results, "output/student_scores.json")
        
        print("\n✅ Tests terminés avec succès!")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrompus par l'utilisateur")
    except Exception as e:
        logger.error(f"❌ Erreur fatale: {e}", exc_info=True)


if __name__ == "__main__":
    main()