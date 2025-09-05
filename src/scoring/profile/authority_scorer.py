"""
Scorer d'autorité Instagram basé sur les indicateurs de crédibilité et professionnalisme.

Ce scorer évalue l'autorité d'un compte Instagram en analysant:
- Statut de vérification
- Type de compte (business/creator)
- Présence d'URL externe professionnelle
- Complétude et qualité du profil
"""

import re
from typing import Dict, Any, List
import logging
from urllib.parse import urlparse

from ..core.base_scorer import BaseScorer
from ..core.score_registry import register_scorer

logger = logging.getLogger(__name__)


@register_scorer(category='profile')
class AuthorityScorer(BaseScorer):
    """
    Scorer d'autorité basé sur les indicateurs de crédibilité Instagram.
    
    Évalue quatre dimensions principales:
    1. Vérification officielle (badge vérifié)
    2. Professionnalisme (compte business/creator)
    3. Présence web externe (site web, portfolio)
    4. Complétude du profil (bio, photo, informations)
    
    Score final: combinaison pondérée normalisée entre 0 et 1
    """
    
    REQUIRED_FIELDS = ['is_verified', 'is_business', 'external_url', 'bio']
    OUTPUT_RANGE = (0.0, 1.0)
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le scorer d'autorité.
        
        Args:
            config: Configuration contenant poids et paramètres
        """
        super().__init__(config)
        
        # Poids des composants
        self.weight_verified = self.weights.get('verified', 0.4)
        self.weight_business = self.weights.get('business', 0.3)
        self.weight_external_url = self.weights.get('external_url', 0.2)
        self.weight_completeness = self.weights.get('profile_completeness', 0.1)
        
        # Paramètres de bonus
        self.params = config.get('parameters', {})
        self.verified_bonus = self.params.get('verified_bonus', 0.8)
        self.business_bonus = self.params.get('business_bonus', 0.6)
        
        # Domaines considérés comme professionnels
        self.professional_domains = {
             # Domaines professionnels
            'linkedin.com', 'youtube.com', 'twitter.com', 'facebook.com',
            'tiktok.com', 'website.com', 'blog.com', 'portfolio.com',
            'company.com', 'organization.org', 'institution.edu',

            # Domaines religieux (français et anglais)
            'eglise.fr', 'eglise.com', 'paroisse.fr', 'temple.fr', 'ministère.fr',
            'church.org', 'church.com', 'parish.org', 'temple.org', 'ministry.org',
            'mosque.org', 'synagogue.org', 'cathedral.org', 'religion.org'
        }
        
        # Mots-clés professionnels dans la bio
        self.professional_keywords = {
            # Mots-clés professionnels classiques
            'ceo', 'founder', 'entrepreneur', 'business', 'company',
            'organization', 'official', 'verified', 'authentic',
            'professional', 'expert', 'specialist', 'consultant',
            'coach', 'trainer', 'speaker', 'author', 'writer',
            'artist', 'creator', 'influencer', 'brand', 'agency',
            'studio', 'photographer', 'designer', 'developer',
            'marketer', 'strategist', 'planner', 'manager',
            'director', 'producer', 'editor', 'journalist',
            'blogger', 'vlogger', 'podcaster', 'educator', 'teacher',
            
            # Mots-clés religieux / chrétiens
            'church', 'nonprofit', 'ngo', 'charity',
            'community', 'eglise', 'association', 'collectif',
            'pastor', 'priest', 'reverend', 'minister', 'bishop', 'vicar', 'pastoral'
        }

        
        logger.debug(f"AuthorityScorer initialisé avec poids: verified={self.weight_verified}, business={self.weight_business}")
    
    def calculate(self, user_data: Dict[str, Any]) -> float:
        """
        Calcule le score d'autorité pour un utilisateur.
        
        Args:
            user_data: Données utilisateur contenant indicateurs d'autorité
            
        Returns:
            Score d'autorité entre 0 et 1
        """
        # Extraction des données de base
        is_verified = self._safe_get(user_data, 'is_verified', False)
        is_business = self._safe_get(user_data, 'is_business', False)
        external_url = self._safe_get(user_data, 'external_url', '')
        
        # Calcul des scores composants
        verified_score = self._calculate_verification_score(is_verified)
        business_score = self._calculate_business_score(is_business, user_data)
        url_score = self._calculate_url_score(external_url)
        completeness_score = self._calculate_completeness_score(user_data)
        
        # Score composite pondéré
        authority_score = (
            self.weight_verified * verified_score +
            self.weight_business * business_score +
            self.weight_external_url * url_score +
            self.weight_completeness * completeness_score
        )
        
        logger.debug(
            f"Autorité calculée: verified={verified_score:.3f}, business={business_score:.3f}, "
            f"url={url_score:.3f}, completeness={completeness_score:.3f} -> {authority_score:.3f}"
        )
        
        return authority_score
    
    def _calculate_verification_score(self, is_verified: bool) -> float:
        """
        Calcule le score de vérification.
        
        Args:
            is_verified: Statut de vérification Instagram
            
        Returns:
            Score de vérification
        """
        return self.verified_bonus if is_verified else 0.0
    
    def _calculate_business_score(self, is_business: bool, user_data: Dict[str, Any]) -> float:
        """
        Calcule le score de professionnalisme business.
        
        Args:
            is_business: Statut de compte business
            user_data: Données utilisateur complètes
            
        Returns:
            Score de business
        """
        base_score = self.business_bonus if is_business else 0.0
        
        # Bonus additionnels pour comptes business
        if is_business:
            # Présence de catégorie business
            business_category = self._safe_get(user_data, 'business_category', '')
            if business_category:
                base_score += 0.1
            
            # Informations de contact business
            contact_info = self._safe_get(user_data, 'business_contact_method', '')
            if contact_info:
                base_score += 0.1
            
            # Adresse physique
            business_address = self._safe_get(user_data, 'business_address', '')
            if business_address:
                base_score += 0.1
        
        return min(base_score, 1.0)
    
    def _calculate_url_score(self, external_url: str) -> float:
        """
        Calcule le score basé sur l'URL externe.
        
        Args:
            external_url: URL externe du profil
            
        Returns:
            Score d'URL externe
        """
        if not external_url or not isinstance(external_url, str):
            return 0.0
        
        try:
            parsed_url = urlparse(external_url.lower())
            domain = parsed_url.netloc.replace('www.', '')
            
            # Score de base pour avoir une URL
            score = 0.3
            
            # Bonus pour domaines professionnels reconnus
            if any(prof_domain in domain for prof_domain in self.professional_domains):
                score += 0.4
            
            # Bonus pour domaines personnalisés (non générics)
            generic_domains = {'linktree.com', 'linktr.ee', 'bit.ly', 'tinyurl.com'}
            if not any(generic in domain for generic in generic_domains):
                score += 0.2
            
            # Bonus pour HTTPS
            if parsed_url.scheme == 'https':
                score += 0.1
            
            return min(score, 1.0)
            
        except Exception as e:
            logger.debug(f"Erreur parsing URL {external_url}: {str(e)}")
            return 0.1  # Score minimal pour URL présente mais invalide
    
    def _calculate_completeness_score(self, user_data: Dict[str, Any]) -> float:
        """
        Calcule le score de complétude du profil.
        
        Args:
            user_data: Données complètes du profil
            
        Returns:
            Score de complétude
        """
        completeness_factors = []
        
        # Bio présente et substantielle
        user_json = self._safe_get(user_data, 'json', {})
        
        if user_json and user_json.get('data', {}).get('user'):
            # Utilisation de la structure JSON complète
            user_info = user_json['data']['user']
            bio = self._safe_get(user_info, 'biography', '')
            profile_pic_url = self._safe_get(user_data, 'profile_pic_url', '')
            full_name = self._safe_get(user_data, 'full_name', '')
            email = self._safe_get(user_data, 'public_email', '')
            phone = self._safe_get(user_data, 'public_phone_number', '')
            category = self._safe_get(user_data, 'category_name', '')
            logger.debug("Utilisation des données JSON complètes")
        else:
            # Fallback sur les champs directs si JSON non disponible
            bio = self._safe_get(user_data, 'bio', '')
            profile_pic_url = self._safe_get(user_data, 'profile_pic_url', '')
            full_name = self._safe_get(user_data, 'username', '')
            email = self._safe_get(user_data, 'public_email', '')
            phone = self._safe_get(user_data, 'public_phone_number', '')
            category = self._safe_get(user_data, 'category', '')
            logger.debug("Utilisation des champs directs (JSON non disponible)")


        if bio and len(bio.strip()) > 10:
            completeness_factors.append(0.3)
            
            # Bonus pour bio professionnelle (mots-clés)
            bio_lower = bio.lower()
            if any(keyword in bio_lower for keyword in self.professional_keywords):
                completeness_factors.append(0.2)
        
        # Photo de profil présente
        if profile_pic_url and 'default' not in profile_pic_url.lower():
            completeness_factors.append(0.2)
        
        # Nom complet présent
        if full_name and len(full_name.strip()) > 2:
            completeness_factors.append(0.1)
        
        # Informations de contact
        if email or phone:
            completeness_factors.append(0.1)
        
        # Catégorie définie
        if category:
            completeness_factors.append(0.1)
        
        return min(sum(completeness_factors), 1.0)
    
    
    def get_authority_breakdown(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Fournit une décomposition détaillée du score d'autorité.
        
        Args:
            user_data: Données utilisateur
            
        Returns:
            Dictionnaire avec le détail de chaque composant
        """
        if not self._validate_input_data(user_data):
            return {}
        
        is_verified = self._safe_get(user_data, 'is_verified', False)
        is_business = self._safe_get(user_data, 'is_business', False)
        external_url = self._safe_get(user_data, 'external_url', '')
        
        verified_score = self._calculate_verification_score(is_verified)
        business_score = self._calculate_business_score(is_business, user_data)
        url_score = self._calculate_url_score(external_url)
        completeness_score = self._calculate_completeness_score(user_data)
        
        final_score = (
            self.weight_verified * verified_score +
            self.weight_business * business_score +
            self.weight_external_url * url_score +
            self.weight_completeness * completeness_score
        )
        
        return {
            'final_score': final_score,
            'components': {
                'verification': {
                    'is_verified': is_verified,
                    'score': verified_score,
                    'weight': self.weight_verified,
                    'contribution': self.weight_verified * verified_score
                },
                'business_status': {
                    'is_business': is_business,
                    'score': business_score,
                    'weight': self.weight_business,
                    'contribution': self.weight_business * business_score
                },
                'external_presence': {
                    'has_url': bool(external_url),
                    'url': external_url,
                    'score': url_score,
                    'weight': self.weight_external_url,
                    'contribution': self.weight_external_url * url_score
                },
                'profile_completeness': {
                    'score': completeness_score,
                    'weight': self.weight_completeness,
                    'contribution': self.weight_completeness * completeness_score
                }
            }
        }
    
    def analyze_authority_level(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyse le niveau d'autorité et fournit des insights détaillés.
        
        Args:
            user_data: Données utilisateur
            
        Returns:
            Analyse complète du niveau d'autorité
        """
        score = self.calculate_safe(user_data)
        if score is None:
            return {'error': 'Impossible de calculer le score d\'autorité'}
        
        breakdown = self.get_authority_breakdown(user_data)
        
        # Détermination du niveau d'autorité
        if score >= 0.8:
            level = 'high_authority'
            description = 'Haute autorité - Compte très crédible et professionnel'
        elif score >= 0.6:
            level = 'moderate_authority'
            description = 'Autorité modérée - Compte établi avec bonne crédibilité'
        elif score >= 0.4:
            level = 'emerging_authority'
            description = 'Autorité émergente - Compte en développement'
        elif score >= 0.2:
            level = 'low_authority'
            description = 'Faible autorité - Compte personnel standard'
        else:
            level = 'minimal_authority'
            description = 'Autorité minimale - Compte basique peu développé'
        
        # Analyse des forces et faiblesses
        components = breakdown.get('components', {})
        authority_strengths = []
        authority_gaps = []
        
        for component_name, component_data in components.items():
            score_component = component_data.get('score', 0)
            if score_component >= 0.7:
                authority_strengths.append(component_name)
            elif score_component <= 0.3:
                authority_gaps.append(component_name)
        
        # Recommandations spécifiques
        recommendations = self._generate_authority_recommendations(components, user_data)
        
        # Score de confiance (basé sur combinaison des indicateurs)
        trust_indicators = self._analyze_trust_indicators(user_data)
        
        return {
            'authority_score': score,
            'authority_level': level,
            'level_description': description,
            'score_breakdown': breakdown,
            'strengths': authority_strengths,
            'gaps': authority_gaps,
            'recommendations': recommendations,
            'trust_indicators': trust_indicators,
            'credibility_assessment': self._assess_credibility(score, components)
        }
    
    def _generate_authority_recommendations(self, components: Dict[str, Dict], 
                                          user_data: Dict[str, Any]) -> List[str]:
        """Génère des recommandations pour améliorer l'autorité."""
        recommendations = []
        
        verification_score = components.get('verification', {}).get('score', 0)
        business_score = components.get('business_status', {}).get('score', 0)
        url_score = components.get('external_presence', {}).get('score', 0)
        completeness_score = components.get('profile_completeness', {}).get('score', 0)
        
        if verification_score == 0:
            recommendations.append(
                "Demander la vérification Instagram si éligible (compte notable, authentique, unique)"
            )
        
        if business_score < 0.5:
            recommendations.append(
                "Passer en compte Business/Creator pour accès aux analytics et fonctionnalités pro"
            )
        
        if url_score < 0.5:
            recommendations.append(
                "Ajouter un site web professionnel ou portfolio pour établir une présence externe"
            )
        
        if completeness_score < 0.7:
            bio = self._safe_get(user_data, 'bio', '')
            if not bio or len(bio) < 50:
                recommendations.append(
                    "Développer une bio professionnelle détaillée avec mots-clés pertinents"
                )
            
            if not self._safe_get(user_data, 'public_email', ''):
                recommendations.append(
                    "Ajouter un email de contact professionnel visible"
                )
        
        return recommendations
    
    def _analyze_trust_indicators(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyse les indicateurs de confiance du compte."""
        indicators = {
            'verification_badge': self._safe_get(user_data, 'is_verified', False),
            'business_account': self._safe_get(user_data, 'is_business', False),
            'external_website': bool(self._safe_get(user_data, 'external_url', '')),
            'complete_profile': len(self._safe_get(user_data, 'bio', '')) > 50,
            'professional_bio': False,
            'contact_info_public': bool(
                self._safe_get(user_data, 'public_email', '') or 
                self._safe_get(user_data, 'public_phone_number', '')
            )
        }
        
        # Vérification bio professionnelle
        bio = self._safe_get(user_data, 'bio', '').lower()
        indicators['professional_bio'] = any(
            keyword in bio for keyword in self.professional_keywords
        )
        
        # Score de confiance global
        trust_score = sum(indicators.values()) / len(indicators)
        
        return {
            'individual_indicators': indicators,
            'trust_score': trust_score,
            'trust_level': self._categorize_trust_level(trust_score)
        }
    
    def _categorize_trust_level(self, trust_score: float) -> str:
        """Catégorise le niveau de confiance."""
        if trust_score >= 0.8:
            return 'very_high'
        elif trust_score >= 0.6:
            return 'high'
        elif trust_score >= 0.4:
            return 'moderate'
        elif trust_score >= 0.2:
            return 'low'
        else:
            return 'very_low'
    
    def _assess_credibility(self, authority_score: float, 
                          components: Dict[str, Dict]) -> Dict[str, Any]:
        """Évalue la crédibilité globale du compte."""
        # Facteurs de crédibilité pondérés
        verification_factor = components.get('verification', {}).get('score', 0) * 0.4
        business_factor = components.get('business_status', {}).get('score', 0) * 0.3
        completeness_factor = components.get('profile_completeness', {}).get('score', 0) * 0.3
        
        credibility_score = verification_factor + business_factor + completeness_factor
        
        # Classification de crédibilité
        if credibility_score >= 0.8:
            credibility_level = 'highly_credible'
            risk_assessment = 'very_low_risk'
        elif credibility_score >= 0.6:
            credibility_level = 'credible'
            risk_assessment = 'low_risk'
        elif credibility_score >= 0.4:
            credibility_level = 'moderately_credible'
            risk_assessment = 'moderate_risk'
        elif credibility_score >= 0.2:
            credibility_level = 'low_credibility'
            risk_assessment = 'high_risk'
        else:
            credibility_level = 'unverified'
            risk_assessment = 'very_high_risk'
        
        return {
            'credibility_score': credibility_score,
            'credibility_level': credibility_level,
            'risk_assessment': risk_assessment,
            'verification_status': components.get('verification', {}).get('is_verified', False),
            'professional_indicators': business_factor > 0.5
        }