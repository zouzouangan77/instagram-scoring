"""
Registre centralisé pour tous les scorers du système de scoring Instagram.

Ce module gère l'enregistrement, la découverte et l'instantiation
des scorers disponibles dans le système.
"""

import re
from typing import Dict, Any, Optional, List, Type, Set
from collections import defaultdict, OrderedDict
import logging
import importlib
import inspect
from pathlib import Path

from .base_scorer import BaseScorer
from ...utils.config_manager import config_manager

logger = logging.getLogger(__name__)


class ScorerRegistry:
    """
    Registre centralisé des scorers disponibles.
    
    Fonctionnalités:
    - Enregistrement automatique des scorers
    - Gestion des dépendances entre scores
    - Instantiation configurée des scorers
    - Validation de cohérence
    - Métadonnées des scores
    """
    
    def __init__(self):
        """Initialise le registre des scorers."""
        self._scorers: Dict[str, Type[BaseScorer]] = {}
        self._instances: Dict[str, BaseScorer] = {}
        self._dependencies: Dict[str, Set[str]] = defaultdict(set)
        self._metadata: Dict[str, Dict[str, Any]] = {}
        self._categories: Dict[str, Set[str]] = {
            'content': set(),
            'profile': set(),
            'demographie': set(),
            'composite': set()
        }
        self._synthesizers: Dict[str, str] = {
            'evangelization': 'src.scoring.synthesis.evangelization_synthesis.EvangelizationSynthesizer'
        }
        
        logger.info("✓ ScorerRegistry initialisé")
    
    
    def get_available_synthesizers(self) -> List[str]:
        """
        Retourne la liste des synthesizers disponibles.
        
        Returns:
            Liste des noms de synthesizers
        """
        return list(self._synthesizers.keys())
    
    def get_synthesizer_info(self, synthesizer_name: str) -> Optional[Dict[str, Any]]:
        """
        Récupère les informations d'un synthesizer.
        
        Args:
            synthesizer_name: Nom du synthesizer
            
        Returns:
            Informations du synthesizer ou None
        """
        if synthesizer_name not in self._synthesizers:
            return None
        
        return {
            'name': synthesizer_name,
            'module_path': self._synthesizers[synthesizer_name],
            'type': 'synthesis',
            'description': 'Génère une synthèse structurée au lieu d\'un score'
        }
    
    def register_scorer(self, scorer_class: Type[BaseScorer], 
                       category: str = 'profile',
                       dependencies: Optional[List[str]] = None) -> str:
        """
        Enregistre un scorer dans le registre.
        
        Args:
            scorer_class: Classe du scorer à enregistrer
            category: Catégorie du scorer
            dependencies: Liste des scores requis pour ce scorer
            
        Returns:
            Nom du scorer enregistré
            
        Raises:
            ValueError: Si le scorer est invalide ou déjà enregistré
        """
        if not issubclass(scorer_class, BaseScorer):
            raise ValueError(f"{scorer_class.__name__} doit hériter de BaseScorer")
        
        scorer_name = self._get_scorer_name(scorer_class)
        
        if scorer_name in self._scorers:
            logger.warning(f"⚠ Scorer {scorer_name} déjà enregistré, remplacement")
        
        # Enregistrement
        self._scorers[scorer_name] = scorer_class
        self._categories[category].add(scorer_name)
        
        # Gestion des dépendances
        if dependencies:
            self._dependencies[scorer_name] = set(dependencies)
        
        # Métadonnées
        self._metadata[scorer_name] = self._extract_metadata(scorer_class, category)
        
        logger.info(f"✓ Scorer enregistré: {scorer_name} (catégorie: {category})")
        return scorer_name
    
    def get_scorer(self, scorer_name: str, force_new: bool = False) -> Optional[BaseScorer]:
        """
        Récupère une instance de scorer configurée.
        
        Args:
            scorer_name: Nom du scorer
            force_new: Force la création d'une nouvelle instance
            
        Returns:
            Instance du scorer ou None si non trouvé
        """
        if scorer_name not in self._scorers:
            logger.error(f"✗ Scorer non enregistré: {scorer_name}")
            return None
        
        # Réutilisation d'instance existante
        if not force_new and scorer_name in self._instances:
            return self._instances[scorer_name]
        
        try:
            # Chargement de la configuration
            config = config_manager.get_scorer_config(scorer_name)
            
            # Vérification que le scorer est activé
            if not config.get('enabled', True):
                logger.info(f"⊘ Scorer désactivé: {scorer_name}")
                return None
            
            # Instantiation
            scorer_class = self._scorers[scorer_name]
            instance = scorer_class(config)
            
            # Mise en cache
            self._instances[scorer_name] = instance
            
            logger.debug(f"✓ Instance créée pour {scorer_name}")
            return instance
            
        except Exception as e:
            logger.error(f"✗ Erreur création instance {scorer_name}: {str(e)}")
            return None
    
    def get_available_scorers(self, category: Optional[str] = None,
                            enabled_only: bool = True) -> List[str]:
        """
        Retourne la liste des scorers disponibles.
        
        Args:
            category: Filtrer par catégorie
            enabled_only: Inclure seulement les scorers activés
            
        Returns:
            Liste des noms de scorers
        """
        if category:
            scorers = list(self._categories.get(category, set()))
        else:
            scorers = list(self._scorers.keys())
        
        if enabled_only:
            enabled_scorers = []
            for scorer_name in scorers:
                config = config_manager.get_scorer_config(scorer_name)
                if config.get('enabled', True):
                    enabled_scorers.append(scorer_name)
            return enabled_scorers
        
        return scorers
    
    def get_execution_order(self, scorer_names: Optional[List[str]] = None) -> List[str]:
        """
        Détermine l'ordre d'exécution optimal des scorers selon leurs dépendances.
        
        Args:
            scorer_names: Liste de scorers à ordonner (tous si None)
            
        Returns:
            Liste ordonnée des noms de scorers
            
        Raises:
            ValueError: Si dépendances circulaires détectées
        """
        if scorer_names is None:
            scorer_names = self.get_available_scorers(enabled_only=True)
        
        # Tri topologique des dépendances
        ordered = []
        visited = set()
        visiting = set()
        
        def visit(scorer_name: str):
            if scorer_name in visiting:
                raise ValueError(f"Dépendance circulaire détectée avec {scorer_name}")
            
            if scorer_name in visited:
                return
            
            visiting.add(scorer_name)
            
            # Visiter les dépendances en premier
            for dependency in self._dependencies.get(scorer_name, set()):
                if dependency in scorer_names:  # Seulement si dans la liste demandée
                    visit(dependency)
            
            visiting.remove(scorer_name)
            visited.add(scorer_name)
            ordered.append(scorer_name)
        
        for scorer_name in scorer_names:
            visit(scorer_name)
        
        return ordered
    
    def validate_dependencies(self) -> Dict[str, List[str]]:
        """
        Valide que toutes les dépendances sont satisfaites.
        
        Returns:
            Dictionnaire des erreurs par scorer
        """
        errors = {}
        
        for scorer_name, deps in self._dependencies.items():
            scorer_errors = []
            
            for dependency in deps:
                if dependency not in self._scorers:
                    scorer_errors.append(f"Dépendance non enregistrée: {dependency}")
                elif not config_manager.get_scorer_config(dependency).get('enabled', True):
                    scorer_errors.append(f"Dépendance désactivée: {dependency}")
            
            if scorer_errors:
                errors[scorer_name] = scorer_errors
        
        return errors
    
    def get_scorer_metadata(self, scorer_name: str) -> Optional[Dict[str, Any]]:
        """
        Récupère les métadonnées d'un scorer.
        
        Args:
            scorer_name: Nom du scorer
            
        Returns:
            Métadonnées ou None si scorer non trouvé
        """
        return self._metadata.get(scorer_name)
    
    def get_all_scorer_requirements(self) -> Dict[str, Dict[str, Any]]:
        """
        Récupère les requirements de tous les scorers enregistrés.
        
        Returns:
            Dictionnaire {scorer_name: requirements}
        """
        requirements = {}
        
        for scorer_name, scorer_class in self._scorers.items():
            requirements[scorer_name] = {
                'requires_posts': getattr(scorer_class, 'REQUIRES_POSTS', False),
                'required_user_fields': getattr(scorer_class, 'REQUIRED_USER_FIELDS', []),
                'output_range': getattr(scorer_class, 'OUTPUT_RANGE', (0.0, 1.0)),
                'category': self._metadata.get(scorer_name, {}).get('category', 'unknown'),
                'enabled': config_manager.get_scorer_config(scorer_name).get('enabled', True)
            }
        
        return requirements
    
    def get_scorers_requiring_posts(self) -> List[str]:
        """
        Retourne la liste des scorers qui requièrent des posts.
        
        Returns:
            Liste des noms de scorers
        """
        scorers_with_posts = []
        
        for scorer_name, scorer_class in self._scorers.items():
            if getattr(scorer_class, 'REQUIRES_POSTS', False):
                scorers_with_posts.append(scorer_name)
        
        return scorers_with_posts
    
    def get_registry_summary(self) -> Dict[str, Any]:
        """
        Récupère un résumé de l'état du registre.
        
        Returns:
            Dictionnaire avec les informations du registre
        """
        enabled_scorers = self.get_available_scorers(enabled_only=True)
        dependency_errors = self.validate_dependencies()
        scorers_requiring_posts = self.get_scorers_requiring_posts()
        
        category_counts = {
            cat: len([s for s in scorers if s in enabled_scorers])
            for cat, scorers in self._categories.items()
        }
        
        # Aggrégation des champs requis
        all_required_fields = set()
        for scorer_class in self._scorers.values():
            required_fields = getattr(scorer_class, 'REQUIRED_USER_FIELDS', [])
            all_required_fields.update(required_fields)
        
        return {
            'total_registered': len(self._scorers),
            'total_enabled': len(enabled_scorers),
            'categories': category_counts,
            'has_dependency_errors': len(dependency_errors) > 0,
            'dependency_errors': dependency_errors,
            'instantiated_scorers': list(self._instances.keys()),
            'scorers_requiring_posts': scorers_requiring_posts,
            'total_requiring_posts': len(scorers_requiring_posts),
            'all_required_user_fields': sorted(all_required_fields),
            'enabled_scorers': enabled_scorers
        }
    
    def auto_discover_scorers(self, base_path: Optional[str] = None):
        """
        Découverte automatique des scorers dans les modules.
        
        Args:
            base_path: Chemin de base pour la recherche
        """
        if base_path is None:
            base_path = Path(__file__).parent.parent / "scoring"
        else:
            base_path = Path(base_path)
        
        discovered_count = 0
        
        logger.info(f"🔍 Découverte automatique des scorers dans {base_path}")
        
        # Parcours des dossiers de catégories
        for category_dir in base_path.iterdir():
            if not category_dir.is_dir() or category_dir.name.startswith('_'):
                continue
                
            category_name = category_dir.name
            if category_name == 'core':
                continue
            
            # Import des modules dans cette catégorie
            for py_file in category_dir.glob("*.py"):
                if py_file.name.startswith('_'):
                    continue
                
                try:
                    # Construction du nom de module
                    module_path = f"src.scoring.{category_name}.{py_file.stem}"
                    module = importlib.import_module(module_path)
                    
                    # Recherche des classes BaseScorer
                    for name, obj in inspect.getmembers(module, inspect.isclass):
                        if (issubclass(obj, BaseScorer) and 
                            obj != BaseScorer and
                            obj.__module__ == module.__name__):
                            
                            self.register_scorer(obj, category_name)
                            discovered_count += 1
                            logger.debug(f"  ✓ {name} découvert")
                            
                except Exception as e:
                    logger.warning(f"⚠ Erreur import {py_file}: {str(e)}")
        
        logger.info(f"✓ Découverte automatique: {discovered_count} scorers trouvés")
    
    def _get_scorer_name(self, scorer_class: Type[BaseScorer]) -> str:
        """Extrait un nom normalisé (snake_case) du scorer."""
        name = scorer_class.__name__
        if name.endswith("Scorer"):
            name = name[:-6]
        # Conversion CamelCase → snake_case
        name = re.sub(r'(?<!^)(?=[A-Z])', '_', name).lower()
        return name
    
    def _extract_metadata(self, scorer_class: Type[BaseScorer], 
                         category: str) -> Dict[str, Any]:
        """
        Extrait les métadonnées d'une classe scorer.
        
        IMPORTANT: Utilise les nouvelles constantes de BaseScorer:
        - REQUIRED_USER_FIELDS au lieu de REQUIRED_FIELDS
        - REQUIRES_POSTS pour indiquer si des posts sont nécessaires
        """
        scorer_name = self._get_scorer_name(scorer_class)
        
        # Extraction de la description depuis la docstring
        description = ''
        if scorer_class.__doc__:
            doc_lines = scorer_class.__doc__.strip().split('\n')
            # Prendre la première ligne non-vide
            for line in doc_lines:
                stripped = line.strip()
                if stripped:
                    description = stripped
                    break
        
        return {
            'class_name': scorer_class.__name__,
            'module': scorer_class.__module__,
            'category': category,
            'description': description,
            # CHANGEMENT IMPORTANT: REQUIRED_USER_FIELDS au lieu de REQUIRED_FIELDS
            'required_user_fields': getattr(scorer_class, 'REQUIRED_USER_FIELDS', []),
            'requires_posts': getattr(scorer_class, 'REQUIRES_POSTS', False),
            'output_range': getattr(scorer_class, 'OUTPUT_RANGE', (0.0, 1.0)),
            'dependencies': list(self._dependencies.get(scorer_name, set()))
        }
    
    def validate_scorer_class(self, scorer_class: Type[BaseScorer]) -> Dict[str, Any]:
        """
        Valide qu'une classe scorer est correctement implémentée.
        
        Args:
            scorer_class: Classe à valider
            
        Returns:
            Rapport de validation avec erreurs/warnings
        """
        validation = {
            'valid': True,
            'errors': [],
            'warnings': []
        }
        
        # Vérification héritage
        if not issubclass(scorer_class, BaseScorer):
            validation['valid'] = False
            validation['errors'].append("Doit hériter de BaseScorer")
            return validation
        
        # Vérification méthode calculate
        if not hasattr(scorer_class, 'calculate'):
            validation['valid'] = False
            validation['errors'].append("Méthode calculate() manquante")
        else:
            # Vérification signature
            sig = inspect.signature(scorer_class.calculate)
            params = list(sig.parameters.keys())
            
            if 'user' not in params:
                validation['valid'] = False
                validation['errors'].append(
                    "calculate() doit avoir un paramètre 'user: UserEntityDTO'"
                )
            
            if 'posts' not in params:
                validation['warnings'].append(
                    "calculate() devrait avoir un paramètre 'posts: Optional[List[PostEntityDTO]]'"
                )
        
        # Vérification constantes de classe
        if not hasattr(scorer_class, 'REQUIRED_USER_FIELDS'):
            validation['warnings'].append(
                "Constante REQUIRED_USER_FIELDS non définie"
            )
        
        if not hasattr(scorer_class, 'REQUIRES_POSTS'):
            validation['warnings'].append(
                "Constante REQUIRES_POSTS non définie"
            )
        
        if not hasattr(scorer_class, 'OUTPUT_RANGE'):
            validation['warnings'].append(
                "Constante OUTPUT_RANGE non définie"
            )
        
        # Vérification docstring
        if not scorer_class.__doc__ or not scorer_class.__doc__.strip():
            validation['warnings'].append(
                "Docstring manquante ou vide"
            )
        
        return validation
    
    def clear_instances(self):
        """Vide le cache des instances de scorers."""
        count = len(self._instances)
        self._instances.clear()
        logger.info(f"✓ Cache des instances vidé ({count} instances)")
    
    def reload_scorer(self, scorer_name: str):
        """
        Recharge une instance de scorer avec une nouvelle configuration.
        
        Args:
            scorer_name: Nom du scorer à recharger
        """
        if scorer_name in self._instances:
            del self._instances[scorer_name]
            logger.debug(f"Instance {scorer_name} supprimée du cache")
        
        # Force le rechargement de la configuration
        config_manager.load_config('scoring_config', reload=True)
        
        # Nouvelle instance
        new_instance = self.get_scorer(scorer_name, force_new=True)
        
        if new_instance:
            logger.info(f"✓ Scorer rechargé: {scorer_name}")
        else:
            logger.error(f"✗ Échec rechargement: {scorer_name}")
    
    def unregister_scorer(self, scorer_name: str):
        """
        Désenregistre un scorer du registre.
        
        Args:
            scorer_name: Nom du scorer à désenregistrer
        """
        if scorer_name not in self._scorers:
            logger.warning(f"⚠ Scorer {scorer_name} non enregistré")
            return
        
        # Suppression de toutes les références
        del self._scorers[scorer_name]
        
        if scorer_name in self._instances:
            del self._instances[scorer_name]
        
        if scorer_name in self._dependencies:
            del self._dependencies[scorer_name]
        
        if scorer_name in self._metadata:
            del self._metadata[scorer_name]
        
        # Suppression des catégories
        for category_scorers in self._categories.values():
            category_scorers.discard(scorer_name)
        
        logger.info(f"✓ Scorer désenregistré: {scorer_name}")
    
    def __repr__(self) -> str:
        return (
            f"ScorerRegistry("
            f"registered={len(self._scorers)}, "
            f"instantiated={len(self._instances)}, "
            f"categories={len(self._categories)})"
        )
    
    def list_scorers(self) -> List[str]:
        """
        Retourne la liste simple de tous les scorers enregistrés.
        
        Returns:
            Liste des noms de scorers
        """
        return list(self._scorers.keys())


# Instance globale du registre
scorer_registry = ScorerRegistry()


def register_scorer(category: str = 'profile', 
                   dependencies: Optional[List[str]] = None):
    """
    Décorateur pour enregistrer automatiquement un scorer.
    
    Usage:
        @register_scorer(category='content', dependencies=['influence'])
        class MyScorer(BaseScorer):
            REQUIRED_USER_FIELDS = ['bio', 'username']
            REQUIRES_POSTS = True
            
            def calculate(self, user: UserEntityDTO, posts: Optional[List[PostEntityDTO]]) -> float:
                # ...
                return score
    
    Args:
        category: Catégorie du scorer ('profile', 'content', 'demographie','composite')
        dependencies: Dépendances du scorer (autres scores requis)
    """
    def decorator(scorer_class: Type[BaseScorer]):
        scorer_registry.register_scorer(scorer_class, category, dependencies)
        return scorer_class
    return decorator