

import json
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
import logging
from src.data.data_loader import InstagramDataLoader, DatabaseConfig, LoaderConfig
from src.scoring.profile.authority_scorer import AuthorityScorer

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
        config1 = {
            "enabled": "true",
            "version": "1.0",
            "description": "Score d'autorité basé sur vérification et professionnalisme",
            "normalization": "minmax",
            "weights": {
                "verified": 0.4,
                "business": 0.3,
                "external_url": 0.2,
                "profile_completeness": 0.1
            },
            "parameters": {
                "verified_bonus": 0.8, 
                "business_bonus": 0.6
                
            }
        }
        scorer = AuthorityScorer(config1)
        output = []
        
        result = {
            "username": myuser.get("name") or myuser.get("username"),
            "authity_score": scorer.calculate(myuser),
            "breakdown": scorer.get_authority_breakdown(myuser),
            "analysis": scorer.analyze_authority_level(myuser)
        }
        output.append(result)

        # Export vers JSON bien formaté
        with open("authority_scores.json", "w", encoding="utf-8") as f:
            json.dump(output, f, indent=4, ensure_ascii=False)

        print("✅ JSON généré: authority_scores.json")

    except Exception as e:
        print(f"❌ Erreur lors du test de performance: {e}")
        return False
    
if __name__ == "__main__":
    test_influence_scorer()