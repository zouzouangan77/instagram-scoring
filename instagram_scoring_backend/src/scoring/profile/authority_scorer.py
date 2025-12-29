"""
Scorer d'autorité Instagram basé sur les indicateurs de crédibilité et professionnalisme.
Version refactorisée utilisant les DTOs UserEntityDTO et PostEntityDTO.

Ce scorer évalue l'autorité d'un compte Instagram en analysant:
- Statut de vérification
- Type de compte (business/creator)
- Présence d'URL externe professionnelle
- Complétude et qualité du profil
"""

import re
from typing import Dict, Any, List, Optional
import logging
from urllib.parse import urlparse

from ..core.base_scorer import BaseScorer, ScoreCalculationError
from ..core.score_registry import register_scorer
from db_data.models.user.user_entity_dto import UserEntityDTO
from db_data.models.post.post_entity_dto import PostEntityDTO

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
    
    # Champs requis du DTO
    REQUIRED_USER_FIELDS = ['name', 'biography']
    REQUIRES_POSTS = False  # N'a pas besoin des posts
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
        
        logger.info(
            f"✓ AuthorityScorer initialisé: verified={self.weight_verified}, "
            f"business={self.weight_business}"
        )
    
    def calculate(self, 
                  user: UserEntityDTO, 
                  posts: Optional[List[PostEntityDTO]] = None) -> float:
        """
        Calcule le score d'autorité pour un utilisateur.
        
        Args:
            user: DTO de l'utilisateur avec informations de profil
            posts: Liste des posts (non utilisée pour ce scorer)
            
        Returns:
            Score d'autorité brut (sera normalisé par BaseScorer)
            
        Raises:
            ScoreCalculationError: Si erreur durant le calcul
        """
        try:
            # Extraction des données de base depuis le DTO
            is_verified = self._extract_verification_status(user)
            is_business = self._extract_business_status(user)
            external_url = self._extract_external_url(user)
            
            # Calcul des scores composants
            verified_score = self._calculate_verification_score(is_verified)
            business_score = self._calculate_business_score(is_business, user)
            url_score = self._calculate_url_score(external_url)
            completeness_score = self._calculate_completeness_score(user)
            
            # Score composite pondéré
            authority_score = (
                self.weight_verified * verified_score +
                self.weight_business * business_score +
                self.weight_external_url * url_score +
                self.weight_completeness * completeness_score
            )
            
            logger.debug(
                f"Autorité calculée pour {user.name}: verified={verified_score:.3f}, "
                f"business={business_score:.3f}, url={url_score:.3f}, "
                f"completeness={completeness_score:.3f} -> {authority_score:.3f}"
            )
            
            return authority_score
            
        except Exception as e:
            raise ScoreCalculationError(
                self.name,
                f"Erreur calcul autorité: {str(e)}",
                e
            )
    
    # ==================== Méthodes d'extraction depuis DTO ====================
    
    def _extract_verification_status(self, user: UserEntityDTO) -> bool:
        """
        Extrait le statut de vérification depuis le DTO.
        
        Args:
            user: DTO de l'utilisateur
            
        Returns:
            True si le compte est vérifié
        """
        # Vérification dans json_data
        if user.json_data:
            try:
                user_info = user.json_data.get('data', {}).get('user', {})
                is_verified = user_info.get('is_verified', False)
                if is_verified:
                    return True
            except (AttributeError, TypeError):
                pass
        
        return False
    
    def _extract_business_status(self, user: UserEntityDTO) -> bool:
        """
        Extrait le statut business/creator depuis le DTO.
        
        Args:
            user: DTO de l'utilisateur
            
        Returns:
            True si le compte est business ou creator
        """
        # Vérification dans json_data
        if user.json_data:
            try:
                user_info = user.json_data.get('data', {}).get('user', {})
                is_business = user_info.get('is_business_account', False)
                is_professional = user_info.get('is_professional_account', False)
                
                if is_business or is_professional:
                    return True
            except (AttributeError, TypeError):
                pass
        
        # Vérification via la présence de catégorie
        if user.category:
            return True
        
        return False
    
    def _extract_external_url(self, user: UserEntityDTO) -> str:
        """
        Extrait l'URL externe depuis le DTO.
        
        Args:
            user: DTO de l'utilisateur
            
        Returns:
            URL externe ou chaîne vide
        """
        # Priorité au champ direct
        if user.externalUrl:
            return user.externalUrl
        
        # Fallback sur json_data
        if user.json_data:
            try:
                user_info = user.json_data.get('data', {}).get('user', {})
                external_url = user_info.get('external_url', '')
                if external_url:
                    return external_url
            except (AttributeError, TypeError):
                pass
        
        return ''
    
    # ==================== Méthodes de calcul des scores ====================
    
    def _calculate_verification_score(self, is_verified: bool) -> float:
        """
        Calcule le score de vérification.
        
        Args:
            is_verified: Statut de vérification Instagram
            
        Returns:
            Score de vérification
        """
        return self.verified_bonus if is_verified else 0.0
    
    def _calculate_business_score(self, is_business: bool, user: UserEntityDTO) -> float:
        """
        Calcule le score de professionnalisme business.
        
        Args:
            is_business: Statut de compte business
            user: DTO de l'utilisateur
            
        Returns:
            Score de business
        """
        base_score = self.business_bonus if is_business else 0.0
        
        # Bonus additionnels pour comptes business
        if is_business:
            # Présence de catégorie business
            if user.category:
                base_score += 0.1
            
            # Informations de contact business depuis json_data
            if user.json_data:
                try:
                    user_info = user.json_data.get('data', {}).get('user', {})
                    
                    # Email public
                    if user_info.get('public_email'):
                        base_score += 0.05
                    
                    # Téléphone public
                    if user_info.get('public_phone_number'):
                        base_score += 0.05
                    
                    # Adresse business
                    if user_info.get('business_address_json'):
                        base_score += 0.1
                    
                    # Catégorie business
                    if user_info.get('business_category_name'):
                        base_score += 0.05
                        
                except (AttributeError, TypeError):
                    pass
        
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
            
            # Bonus pour domaines personnalisés (non génériques)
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
    
    def _calculate_completeness_score(self, user: UserEntityDTO) -> float:
        """
        Calcule le score de complétude du profil.
        
        Args:
            user: DTO de l'utilisateur
            
        Returns:
            Score de complétude
        """
        completeness_factors = []
        
        # Extraction des données depuis json_data ou champs directs
        bio = user.biography or ''
        full_name = user.name or ''
        profile_pic_url = ''
        email = ''
        phone = ''
        category = user.category or ''
        
        # Extraction depuis json_data si disponible
        if user.json_data:
            try:
                user_info = user.json_data.get('data', {}).get('user', {})
                
                # Bio enrichie
                bio = user_info.get('biography', bio)
                
                # Photo de profil
                profile_pic_url = user_info.get('profile_pic_url_hd') or user_info.get('profile_pic_url', '')
                
                # Nom complet
                full_name = user_info.get('full_name', full_name)
                
                # Email et téléphone
                email = user_info.get('public_email', '')
                phone = user_info.get('public_phone_number', '')
                
                # Catégorie
                category = user_info.get('category_name', category)
                
            except (AttributeError, TypeError):
                logger.debug("Erreur extraction json_data pour completeness")
        
        # Bio présente et substantielle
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
    
    # ==================== Méthodes d'analyse détaillée ====================
    
    def get_authority_breakdown(self, 
                               user: UserEntityDTO, 
                               posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Fournit une décomposition détaillée du score d'autorité.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts (non utilisée)
            
        Returns:
            Dictionnaire avec le détail de chaque composant
        """
        is_verified = self._extract_verification_status(user)
        is_business = self._extract_business_status(user)
        external_url = self._extract_external_url(user)
        
        verified_score = self._calculate_verification_score(is_verified)
        business_score = self._calculate_business_score(is_business, user)
        url_score = self._calculate_url_score(external_url)
        completeness_score = self._calculate_completeness_score(user)
        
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
            },
            'user_info': {
                'username': user.name,
                'user_id': user.id,
                'followers': user.nbFollowers,
                'category': user.category
            }
        }
    
    def analyze_authority_level(self, 
                               user: UserEntityDTO, 
                               posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Analyse le niveau d'autorité et fournit des insights détaillés.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts (non utilisée)
            
        Returns:
            Analyse complète du niveau d'autorité
        """
        try:
            score = self.calculate(user, posts)
        except ScoreCalculationError:
            return {'error': 'Impossible de calculer le score d\'autorité'}
        
        breakdown = self.get_authority_breakdown(user, posts)
        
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
        recommendations = self._generate_authority_recommendations(components, user)
        
        # Score de confiance (basé sur combinaison des indicateurs)
        trust_indicators = self._analyze_trust_indicators(user)
        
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
    
    def _generate_authority_recommendations(self, 
                                          components: Dict[str, Dict], 
                                          user: UserEntityDTO) -> List[str]:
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
            bio = user.biography or ''
            if not bio or len(bio) < 50:
                recommendations.append(
                    "Développer une bio professionnelle détaillée avec mots-clés pertinents"
                )
            
            # Vérification email depuis json_data
            has_email = False
            if user.json_data:
                try:
                    user_info = user.json_data.get('data', {}).get('user', {})
                    has_email = bool(user_info.get('public_email'))
                except (AttributeError, TypeError):
                    pass
            
            if not has_email:
                recommendations.append(
                    "Ajouter un email de contact professionnel visible"
                )
        
        return recommendations
    
    def _analyze_trust_indicators(self, user: UserEntityDTO) -> Dict[str, Any]:
        """Analyse les indicateurs de confiance du compte."""
        is_verified = self._extract_verification_status(user)
        is_business = self._extract_business_status(user)
        external_url = self._extract_external_url(user)
        bio = user.biography or ''
        
        # Extraction des infos de contact depuis json_data
        has_contact_info = False
        if user.json_data:
            try:
                user_info = user.json_data.get('data', {}).get('user', {})
                has_email = bool(user_info.get('public_email'))
                has_phone = bool(user_info.get('public_phone_number'))
                has_contact_info = has_email or has_phone
            except (AttributeError, TypeError):
                pass
        
        indicators = {
            'verification_badge': is_verified,
            'business_account': is_business,
            'external_website': bool(external_url),
            'complete_profile': len(bio) > 50,
            'professional_bio': any(keyword in bio.lower() for keyword in self.professional_keywords),
            'contact_info_public': has_contact_info
        }
        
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
    
    def _assess_credibility(self, 
                          authority_score: float, 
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
    
    def get_comprehensive_authority_analysis(self, 
                                            user: UserEntityDTO, 
                                            posts: Optional[List[PostEntityDTO]] = None) -> Dict[str, Any]:
        """
        Analyse complète et exhaustive de l'autorité avec tous les insights disponibles.
        
        Args:
            user: DTO de l'utilisateur
            posts: Liste des posts (non utilisée)
            
        Returns:
            Analyse complète de l'autorité avec recommandations
        """
        analysis = self.analyze_authority_level(user, posts)
        
        if 'error' in analysis:
            return analysis
        
        return {
            'summary': {
                'authority_score': analysis['authority_score'],
                'authority_level': analysis['authority_level'],
                'level_description': analysis['level_description'],
                'trust_level': analysis['trust_indicators']['trust_level']
            },
            'detailed_breakdown': analysis['score_breakdown'],
            'strengths': analysis['strengths'],
            'gaps': analysis['gaps'],
            'trust_indicators': analysis['trust_indicators'],
            'credibility_assessment': analysis['credibility_assessment'],
            'recommendations': analysis['recommendations'],
            'user_info': analysis['score_breakdown']['user_info']
        }