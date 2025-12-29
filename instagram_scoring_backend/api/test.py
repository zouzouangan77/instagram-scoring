#!/usr/bin/env python3
"""
Script de test rapide pour l'API Instagram Scoring.

Usage:
    python quick_test.py
"""

import requests
import json
from typing import Dict, Any
import time


class ScoringAPITester:
    """Testeur simple pour l'API de scoring."""

    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api/v1"

    def test_health(self) -> bool:
        """Test le health check."""
        print("\n🔍 Test du health check...")
        try:
            response = requests.get(f"{self.base_url}/health")
            response.raise_for_status()
            data = response.json()
            print(f"✅ API Status: {data['status']}")
            return True
        except Exception as e:
            print(f"❌ Erreur: {e}")
            return False

    def test_calculate_score(self) -> bool:
        """Test le calcul de score."""
        print("\n🔍 Test du calcul de score...")

        payload = {
            "user_data": {
                "user_id": "test_user_123",
                "username": "test_influencer",
                "followers_count": 15000,
                "following_count": 500,
                "posts_count": 250
            },
            "use_cache": False,
            "include_metadata": False
        }

        try:
            start_time = time.time()
            response = requests.post(
                f"{self.api_url}/scoring/calculate",
                json=payload
            )
            duration = time.time() - start_time

            response.raise_for_status()
            data = response.json()

            print(f"✅ Scores calculés en {duration:.3f}s:")
            for scorer_name, score in data['scores'].items():
                print(f"   • {scorer_name}: {score:.4f}")

            return True
        except Exception as e:
            print(f"❌ Erreur: {e}")
            return False

    def test_influence_analysis(self) -> bool:
        """Test l'analyse d'influence."""
        print("\n🔍 Test de l'analyse d'influence...")

        payload = {
            "user_id": "test_influencer",
            "followers_count": 50000,
            "following_count": 300,
            "posts_count": 500
        }

        try:
            response = requests.post(
                f"{self.api_url}/scoring/calculate/influence",
                json=payload
            )
            response.raise_for_status()
            data = response.json()

            print(f"✅ Analyse d'influence:")
            print(f"   • Score: {data['influence_score']:.4f}")
            print(f"   • Tier: {data['tier']}")
            print(f"   • Description: {data['tier_description']}")
            print(f"   • Percentile: {data['percentile_estimate']}%")

            if data['recommendations']:
                print(f"\n   📌 Recommandations:")
                for i, rec in enumerate(data['recommendations'], 1):
                    print(f"      {i}. {rec}")

            return True
        except Exception as e:
            print(f"❌ Erreur: {e}")
            return False

    def test_batch_scoring(self) -> bool:
        """Test le calcul en batch."""
        print("\n🔍 Test du calcul en batch...")

        users_data = [
            {
                "user_id": f"batch_user_{i}",
                "followers_count": 10000 + i * 5000,
                "following_count": 500,
                "posts_count": 200 + i * 50
            }
            for i in range(5)
        ]

        payload = {
            "users_data": users_data,
            "batch_size": 10
        }

        try:
            start_time = time.time()
            response = requests.post(
                f"{self.api_url}/scoring/calculate/batch",
                json=payload
            )
            duration = time.time() - start_time

            response.raise_for_status()
            data = response.json()

            print(f"✅ Batch traité en {duration:.3f}s:")
            print(f"   • Total: {data['total_users']} utilisateurs")
            print(f"   • Réussis: {data['successful']}")
            print(f"   • Échecs: {data['failed']}")
            print(f"   • Temps moyen: {duration / data['total_users']:.3f}s/utilisateur")

            return True
        except Exception as e:
            print(f"❌ Erreur: {e}")
            return False

    def test_scorers_list(self) -> bool:
        """Test la liste des scorers."""
        print("\n🔍 Test de la liste des scorers...")

        try:
            response = requests.get(f"{self.api_url}/scorers/list")
            response.raise_for_status()
            data = response.json()

            print(f"✅ Scorers disponibles ({data['total_scorers']}):")
            for scorer in data['scorers']:
                status = "✓" if scorer['enabled'] else "✗"
                print(f"   {status} {scorer['name']} (v{scorer['version']})")

            print(f"\n   Par catégorie:")
            for category, count in data['categories'].items():
                print(f"   • {category}: {count} scorers")

            return True
        except Exception as e:
            print(f"❌ Erreur: {e}")
            return False

    def test_metrics(self) -> bool:
        """Test les métriques."""
        print("\n🔍 Test des métriques...")

        try:
            response = requests.get(f"{self.api_url}/monitoring/stats/summary")
            response.raise_for_status()
            data = response.json()

            print(f"✅ Statistiques système:")
            print(f"   • Calculs totaux: {data['total_calculations']}")
            print(f"   • Taux d'erreur: {data['error_rate_percent']}%")
            print(f"   • Temps moyen: {data['average_execution_time_seconds']:.3f}s")
            print(f"   • Scorers actifs: {data['enabled_scorers']}/{data['total_scorers']}")

            return True
        except Exception as e:
            print(f"❌ Erreur: {e}")
            return False

    def test_custom_score(self) -> bool:
        """Test le calcul de score personnalisé."""
        print("\n🔍 Test du score personnalisé...")

        payload = {
            "user_data": {
                "user_id": "custom_test",
                "followers_count": 25000,
                "following_count": 400,
                "posts_count": 300
            },
            "scorer_weights": {
                "influence": 0.6,
                "engagement": 0.4
            }
        }

        try:
            response = requests.post(
                f"{self.api_url}/scoring/calculate/custom",
                json=payload
            )
            response.raise_for_status()
            data = response.json()

            print(f"✅ Score personnalisé: {data['custom_score']:.4f}")
            print(f"   Composants:")
            for name, component in data['components'].items():
                print(f"   • {name}: {component['score']:.4f} (poids: {component['weight']})")

            return True
        except Exception as e:
            print(f"❌ Erreur: {e}")
            return False

    def run_all_tests(self):
        """Lance tous les tests."""
        print("=" * 60)
        print("🚀 TEST DE L'API INSTAGRAM SCORING")
        print("=" * 60)

        tests = [
            ("Health Check", self.test_health),
            ("Calcul de Score", self.test_calculate_score),
            ("Analyse d'Influence", self.test_influence_analysis),
            ("Calcul en Batch", self.test_batch_scoring),
            ("Liste des Scorers", self.test_scorers_list),
            ("Métriques", self.test_metrics),
            ("Score Personnalisé", self.test_custom_score),
        ]

        results = []
        for test_name, test_func in tests:
            try:
                result = test_func()
                results.append((test_name, result))
            except Exception as e:
                print(f"❌ Erreur inattendue dans {test_name}: {e}")
                results.append((test_name, False))
            time.sleep(0.5)  # Petite pause entre les tests

        # Résumé
        print("\n" + "=" * 60)
        print("📊 RÉSUMÉ DES TESTS")
        print("=" * 60)

        passed = sum(1 for _, result in results if result)
        total = len(results)

        for test_name, result in results:
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"{status} - {test_name}")

        print(f"\n🎯 Résultat: {passed}/{total} tests réussis")

        if passed == total:
            print("\n🎉 Tous les tests sont passés ! L'API fonctionne parfaitement.")
        else:
            print(f"\n⚠️  {total - passed} test(s) ont échoué. Vérifiez les logs.")


def main():
    """Point d'entrée principal."""
    import sys

    # Configuration de l'URL de l'API
    api_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8081"

    print(f"🔗 URL de l'API: {api_url}")

    tester = ScoringAPITester(api_url)
    tester.run_all_tests()


if __name__ == "__main__":
    main()