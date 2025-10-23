import json
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
import logging
from src.data.data_loader import InstagramDataLoader, DatabaseConfig, LoaderConfig
from src.scoring.demographie.geographic_score import GeographicScorer

import os
import yaml


class SimpleCacheManager:
    """
    Gestionnaire de cache simple pour démonstration.
    """

    def __init__(self):
        self._cache = {}
        self._timestamps = {}

    def get(self, key: str) -> Optional[Any]:
        """Récupère une valeur du cache."""
        if key in self._cache:
            return self._cache[key]
        return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Stocke une valeur dans le cache."""
        self._cache[key] = value
        self._timestamps[key] = time.time()

    def clear(self) -> None:
        """Vide le cache."""
        self._cache.clear()
        self._timestamps.clear()

    def size(self) -> int:
        """Retourne la taille du cache."""
        return len(self._cache)


def create_database_config() -> DatabaseConfig:
    """
    Crée la configuration de base de données.
    Récupère les paramètres depuis les variables d'environnement si disponibles.
    """
    return DatabaseConfig(
        type=os.getenv('DB_TYPE', 'postgresql'),
        host=os.getenv('DB_HOST', 'localhost'),
        port=int(os.getenv('DB_PORT', '5432')),
        database=os.getenv('DB_NAME', 'instagram_analyzer'),
        username=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASSWORD', 'Sam7Zou2'),
        sqlite_path=os.getenv('SQLITE_PATH', 'instagram.db')
    )


def create_loader_config() -> LoaderConfig:
    """
    Crée la configuration du loader.
    """
    return LoaderConfig(
        cache_enabled=True,
        cache_ttl_seconds=1800,  # 30 minutes
        batch_size=1000,
        max_retries=3,
        timeout_seconds=30,
        log_level='INFO',
        database=create_database_config()
    )


def test_geographic_scorer():
    try:
        config = create_loader_config()
        cache_manager = SimpleCacheManager()
        loader = InstagramDataLoader(config, cache_manager)

        # Debug: Check what load_user_by_username returns
        myuser = loader.load_user_by_username(username="gavi_pierre_junior")

        # Check if myuser is a string (error case)
        if isinstance(myuser, str):
            print(f"Error: load_user_by_username returned a string: {myuser}")
            return False

        # Check if myuser is None
        if myuser is None:
            print("Error: User 'gavi_pierre_junior' not found")
            return False

        posts = loader.get_posts(user_id="gavi_pierre_junior")


        # Check if posts is valid
        if not isinstance(posts, list):
            print(f"Error: get_posts returned {type(posts)} instead of list")
            return False

        config1 = {
            "target_city": "Toulouse",
            "weights": {
                "post_locations": 0.4,
                "bio_indicators": 0.25,
                "content_indicators": 0.25,
                "hashtags": 0.1,
            },
            "parameters": {
                "max_posts_analyze": 50,
                "fuzzy_match_threshold": 0.8,
            },
        }

        scorer = GeographicScorer(config1)
        output = []

        # Safe extraction of username
        username = "Unknown"
        if isinstance(myuser, dict):
            username = myuser.get("name") or myuser.get("username") or "Unknown"

        # Calculate scores
        activity_score = scorer.calculate(myuser, posts)
        breakdown = scorer.get_geographic_breakdown(myuser,posts)


        result = {
            "username": username,
            "activity_score": activity_score,
            "breakdown": breakdown,

        }
        output.append(result)

        # Export vers JSON bien formaté
        with open("demographic_scores.json", "w", encoding="utf-8") as f:
            json.dump(output, f, indent=4, ensure_ascii=False, default=str)

        print("✅ JSON généré: demographic_scores.json")
        print(f"Score d'activité pour {result['username']}: {result['activity_score']:.3f}")

    except Exception as e:
        print(f"❌ Erreur lors du test d'activité: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    test_geographic_scorer()