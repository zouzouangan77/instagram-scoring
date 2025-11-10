"""
Gestionnaire de configuration pour le système de scoring Instagram.

Ce module gère le chargement, la validation et la mise à jour des configurations
pour tous les scorers et composants du système.
"""

import os
import yaml
import json
from typing import Dict, Any, Optional, Union, List
from pathlib import Path
import logging
from datetime import datetime
from copy import deepcopy

logger = logging.getLogger(__name__)


class ConfigManager:
    """
    Gestionnaire centralisé de configuration pour le système de scoring.
    
    Fonctionnalités:
    - Chargement depuis fichiers YAML/JSON
    - Validation des configurations
    - Gestion des environnements (dev/prod)
    - Hot reload des configurations
    - Interpolation de variables
    """
    
    def __init__(self, config_dir: Optional[str] = None):
        """
        Initialise le gestionnaire de configuration.
        
        Args:
            config_dir: Répertoire contenant les fichiers de configuration
        """
        self.config_dir = Path(config_dir or "configs")
        self._configs: Dict[str, Dict[str, Any]] = {}
        self._file_timestamps: Dict[str, float] = {}
        self._environment = os.getenv('ENVIRONMENT', 'development')
        
        # Configuration par défaut
        self._default_config = {
            'scoring': {
                'enabled': True,
                'version': '1.0',
                'normalization': 'minmax',
                'min_score': 0.0,
                'max_score': 1.0
            }
        }
        
        logger.info(f"ConfigManager initialisé pour environnement: {self._environment}")
    
    def load_config(self, config_name: str, reload: bool = False) -> Dict[str, Any]:
        """
        Charge une configuration depuis un fichier.
        
        Args:
            config_name: Nom du fichier de configuration (sans extension)
            reload: Force le rechargement même si déjà en cache
            
        Returns:
            Configuration chargée
            
        Raises:
            FileNotFoundError: Si le fichier n'existe pas
            yaml.YAMLError: Si erreur de parsing YAML
        """
        # Vérifier le cache si pas de reload forcé
        if not reload and config_name in self._configs:
            if not self._should_reload_file(config_name):
                return deepcopy(self._configs[config_name])
        
        config_path = self._find_config_file(config_name)
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                if config_path.suffix.lower() == '.json':
                    config = json.load(f)
                else:
                    config = yaml.safe_load(f)
            
            # Interpolation des variables d'environnement
            config = self._interpolate_variables(config)
            
            # Fusion avec configuration par défaut
            config = self._merge_with_defaults(config, config_name)
            
            # Validation
            self._validate_config(config, config_name)
            
            # Mise en cache
            self._configs[config_name] = config
            self._file_timestamps[config_name] = os.path.getmtime(config_path)
            
            logger.info(f"Configuration chargée: {config_name}")
            return deepcopy(config)
            
        except Exception as e:
            logger.error(f"Erreur chargement config {config_name}: {str(e)}")
            raise
    
    def get_config(self, config_name: str, key: Optional[str] = None, 
                   default: Any = None) -> Any:
        """
        Récupère une configuration ou une clé spécifique.
        
        Args:
            config_name: Nom de la configuration
            key: Clé spécifique à récupérer (notation pointée supportée)
            default: Valeur par défaut si clé non trouvée
            
        Returns:
            Configuration complète ou valeur de la clé
        """
        try:
            config = self.load_config(config_name)
            
            if key is None:
                return config
            
            # Support notation pointée (ex: "scoring.weights.influence")
            keys = key.split('.')
            value = config
            
            for k in keys:
                if isinstance(value, dict) and k in value:
                    value = value[k]
                else:
                    return default
            
            return value
            
        except Exception as e:
            logger.warning(f"Impossible de récupérer {key} de {config_name}: {str(e)}")
            return default
    
    def get_scoring_config(self) -> Dict[str, Any]:
        """
        Récupère la configuration complète de scoring.
        
        Returns:
            Configuration de tous les scorers
        """
        return self.load_config('scoring_config')
    
    def get_scorer_config(self, scorer_name: str) -> Dict[str, Any]:
        """
        Récupère la configuration d'un scorer spécifique.
        
        Args:
            scorer_name: Nom du scorer
            
        Returns:
            Configuration du scorer avec fallback sur defaults
        """
        config = self.get_scoring_config()
        scorer_config = config.get('scorers', {}).get(scorer_name, {})
        
        # Fusion avec configuration par défaut
        default_scorer_config = deepcopy(self._default_config['scoring'])
        default_scorer_config.update(scorer_config)
        
        return default_scorer_config
    
    def get_weights_config(self) -> Dict[str, Any]:
        """Récupère la configuration des poids pour les scores composites."""
        return self.load_config('weights_config')
    
    def get_thresholds_config(self) -> Dict[str, Any]:
        """Récupère la configuration des seuils de classification."""
        return self.load_config('thresholds_config')
    
    def update_config(self, config_name: str, updates: Dict[str, Any], 
                      persist: bool = False):
        """
        Met à jour une configuration en mémoire.
        
        Args:
            config_name: Nom de la configuration
            updates: Mises à jour à appliquer
            persist: Sauvegarder les changements sur disque
        """
        if config_name not in self._configs:
            self.load_config(config_name)
        
        # Application des mises à jour
        self._deep_update(self._configs[config_name], updates)
        
        # Sauvegarde sur disque si demandé
        if persist:
            self._save_config(config_name)
        
        logger.info(f"Configuration mise à jour: {config_name}")
    
    def reload_all_configs(self):
        """Recharge toutes les configurations depuis les fichiers."""
        config_names = list(self._configs.keys())
        self._configs.clear()
        self._file_timestamps.clear()
        
        for config_name in config_names:
            try:
                self.load_config(config_name)
            except Exception as e:
                logger.error(f"Erreur rechargement {config_name}: {str(e)}")
        
        logger.info("Toutes les configurations rechargées")
    
    def watch_configs(self) -> Dict[str, bool]:
        """
        Vérifie si des fichiers de configuration ont été modifiés.
        
        Returns:
            Dict indiquant quels configs ont changé
        """
        changes = {}
        
        for config_name in self._configs:
            changes[config_name] = self._should_reload_file(config_name)
        
        return changes
    
    def validate_all_configs(self) -> Dict[str, List[str]]:
        """
        Valide toutes les configurations chargées.
        
        Returns:
            Dict avec les erreurs par configuration
        """
        errors = {}
        
        for config_name, config in self._configs.items():
            config_errors = self._validate_config(config, config_name, raise_on_error=False)
            if config_errors:
                errors[config_name] = config_errors
        
        return errors
    
    def _find_config_file(self, config_name: str) -> Path:
        """Trouve le fichier de configuration approprié."""
        # Ordre de priorité des fichiers
        candidates = [
            f"{config_name}.{self._environment}.yaml",
            f"{config_name}.{self._environment}.yml", 
            f"{config_name}.{self._environment}.json",
            f"{config_name}.yaml",
            f"{config_name}.yml",
            f"{config_name}.json"
        ]
        
        for candidate in candidates:
            path = self.config_dir / candidate
            if path.exists():
                return path
        
        raise FileNotFoundError(f"Configuration non trouvée: {config_name}")
    
    def _should_reload_file(self, config_name: str) -> bool:
        """Vérifie si un fichier a été modifié depuis le dernier chargement."""
        if config_name not in self._file_timestamps:
            return True
        
        try:
            config_path = self._find_config_file(config_name)
            current_mtime = os.path.getmtime(config_path)
            return current_mtime > self._file_timestamps[config_name]
        except:
            return False
    
    def _interpolate_variables(self, config: Any) -> Any:
        """Interpolation des variables d'environnement dans la configuration."""
        if isinstance(config, dict):
            return {k: self._interpolate_variables(v) for k, v in config.items()}
        elif isinstance(config, list):
            return [self._interpolate_variables(item) for item in config]
        elif isinstance(config, str) and config.startswith('${') and config.endswith('}'):
            # Format: ${VAR_NAME:default_value}
            var_spec = config[2:-1]
            if ':' in var_spec:
                var_name, default_value = var_spec.split(':', 1)
            else:
                var_name, default_value = var_spec, ''
            
            return os.getenv(var_name, default_value)
        else:
            return config
    
    def _merge_with_defaults(self, config: Dict[str, Any], config_name: str) -> Dict[str, Any]:
        """Fusionne la configuration avec les valeurs par défaut."""
        if config_name == 'scoring_config':
            # Appliquer les defaults aux scorers individuels
            if 'scorers' in config:
                for scorer_name, scorer_config in config['scorers'].items():
                    default_copy = deepcopy(self._default_config['scoring'])
                    default_copy.update(scorer_config)
                    config['scorers'][scorer_name] = default_copy
        
        return config
    
    def _validate_config(self, config: Dict[str, Any], config_name: str, 
                        raise_on_error: bool = True) -> List[str]:
        """
        Valide une configuration.
        
        Args:
            config: Configuration à valider
            config_name: Nom de la configuration
            raise_on_error: Lever exception sur erreur
            
        Returns:
            Liste des erreurs trouvées
        """
        errors = []
        
        try:
            if config_name == 'scoring_config':
                errors.extend(self._validate_scoring_config(config))
            elif config_name == 'weights_config':
                errors.extend(self._validate_weights_config(config))
            elif config_name == 'thresholds_config':
                errors.extend(self._validate_thresholds_config(config))
            
        except Exception as e:
            errors.append(f"Erreur validation {config_name}: {str(e)}")
        
        if errors and raise_on_error:
            raise ValueError(f"Configuration invalide {config_name}: {'; '.join(errors)}")
        
        return errors
    
    def _validate_scoring_config(self, config: Dict[str, Any]) -> List[str]:
        """Valide spécifiquement la configuration de scoring."""
        errors = []
        
        if 'scorers' not in config:
            errors.append("Section 'scorers' manquante")
            return errors
        
        for scorer_name, scorer_config in config['scorers'].items():
            if not isinstance(scorer_config, dict):
                errors.append(f"Configuration de {scorer_name} doit être un dict")
                continue
            
            # Validation des champs requis
            required_fields = ['enabled', 'version']
            for field in required_fields:
                if field not in scorer_config:
                    errors.append(f"{scorer_name}: champ '{field}' manquant")
            
            # Validation des valeurs
            if 'enabled' in scorer_config and not isinstance(scorer_config['enabled'], bool):
                errors.append(f"{scorer_name}: 'enabled' doit être boolean")
            
            if 'weights' in scorer_config and not isinstance(scorer_config['weights'], dict):
                errors.append(f"{scorer_name}: 'weights' doit être un dict")
        
        return errors
    
    def _validate_weights_config(self, config: Dict[str, Any]) -> List[str]:
        """Valide uniquement les sections de poids, ignore seuils et modificateurs."""
        import math
        errors = []

        # Mots-clés à ignorer (non pondérés)
        IGNORE_SECTIONS = {"thresholds", "modifier", "condition", "required", "optional", "calculation_method"}

        def validate_section(section_name: str, section_dict: Dict[str, Any]):
            if not isinstance(section_dict, dict):
                return

            # Ne pas valider les sections non pondérées
            if any(kw in section_name for kw in IGNORE_SECTIONS):
                return

            # Extraire uniquement les valeurs numériques
            numeric_weights = {k: v for k, v in section_dict.items() if isinstance(v, (int, float))}

            # Vérifier uniquement les sections clairement identifiées comme "weights"
            if "weights" in section_name:
                total = sum(numeric_weights.values())
                if not math.isclose(total, 1.0, rel_tol=1e-2):
                    errors.append(f"{section_name}: somme des poids ({total:.3f}) != 1.0")

            # Validation récursive
            for key, subval in section_dict.items():
                if isinstance(subval, dict):
                    validate_section(f"{section_name}.{key}", subval)

        # Lancer la validation depuis la racine
        for key, val in config.items():
            if isinstance(val, dict):
                validate_section(key, val)

        return errors



    
    def _validate_thresholds_config(self, config: Dict[str, Any]) -> List[str]:
        """Valide la configuration des seuils."""
        errors = []
        
        for classifier_name, thresholds in config.items():
            if not isinstance(thresholds, dict):
                errors.append(f"Seuils de {classifier_name} doivent être un dict")
                continue
            
            # Vérifier que les seuils sont dans [0, 1]
            for threshold_name, threshold_value in thresholds.items():
                if not isinstance(threshold_value, (int, float)):
                    errors.append(f"{classifier_name}.{threshold_name}: seuil doit être numérique")
                elif not (0.0 <= threshold_value <= 1.0):
                    errors.append(f"{classifier_name}.{threshold_name}: seuil doit être entre 0 et 1")
        
        return errors
    
    def _deep_update(self, base_dict: Dict[str, Any], update_dict: Dict[str, Any]):
        """Mise à jour récursive d'un dictionnaire."""
        for key, value in update_dict.items():
            if key in base_dict and isinstance(base_dict[key], dict) and isinstance(value, dict):
                self._deep_update(base_dict[key], value)
            else:
                base_dict[key] = value
    
    def _save_config(self, config_name: str):
        """Sauvegarde une configuration sur disque."""
        try:
            config_path = self._find_config_file(config_name)
            config = self._configs[config_name]
            
            with open(config_path, 'w', encoding='utf-8') as f:
                if config_path.suffix.lower() == '.json':
                    json.dump(config, f, indent=2, ensure_ascii=False)
                else:
                    yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
            
            self._file_timestamps[config_name] = os.path.getmtime(config_path)
            logger.info(f"Configuration sauvegardée: {config_name}")
            
        except Exception as e:
            logger.error(f"Erreur sauvegarde {config_name}: {str(e)}")
            raise
    
    def get_config_summary(self) -> Dict[str, Any]:
        """Récupère un résumé de l'état des configurations."""
        return {
            'environment': self._environment,
            'config_dir': str(self.config_dir),
            'loaded_configs': list(self._configs.keys()),
            'config_count': len(self._configs),
            'last_updates': {
                name: datetime.fromtimestamp(ts).isoformat()
                for name, ts in self._file_timestamps.items()
            },
            'validation_errors': self.validate_all_configs()
        }


# Instance globale du gestionnaire de configuration
config_manager = ConfigManager()