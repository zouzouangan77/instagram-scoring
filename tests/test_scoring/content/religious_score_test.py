

import json
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
import logging
from src.data.data_loader import InstagramDataLoader, DatabaseConfig, LoaderConfig
from src.scoring.content.religious_scorer import ReligiousScorer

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

def test_influence_scorer():
    try:
        config=create_loader_config()
        cache_manager = SimpleCacheManager()
        loader = InstagramDataLoader(config, cache_manager)
        #users = loader.load_all_users(limit=5)
        myuser = loader.load_user_by_username(username="gavi_pierre_junior")
        posts = loader.get_posts(user_id="gavi_pierre_junior")
        config1 = {
            "enabled": "true",
            "version": "1.0",
            "description": "Score de contenu religieux basé sur NLP",
            "normalization": "sigmoid",
            "min_score": 0.0,
            "max_score": 1.0,
            "weights": {
                "bio_keywords": 0.1 ,      # Mots-clés religieux dans bio
                "content_analysis": 0.6,   # Analyse NLP du contenu
                "hashtags": 0.3 ,         # Hashtags religieux
                "semantic_similarity": 0.0  # Similarité sémantique BERT
            },
            "parameters": {
               "bert_model": "distilbert-base-multilingual-cased",
               "confidence_threshold": 0.7,
               "max_posts_analyze": 1000
            }
        }
        scorer = ReligiousScorer(config1)
        output = []
        result = {
            "username": myuser.get("name") or myuser.get("username"),
            "religious_score": scorer.calculate(myuser,posts),
            "breakdown": scorer.get_religiosity_breakdown(myuser,posts),
           
        }
        output.append(result)

        # Export vers JSON bien formaté
        with open("religious_scores.json", "w", encoding="utf-8") as f:
            json.dump(output, f, indent=4, ensure_ascii=False)

        print("✅ JSON généré: religious_scores.json")

    except Exception as e:
        print(f"❌ Erreur lors du test de performance: {e}")
        return False
    
if __name__ == "__main__":
    test_influence_scorer()