#!/bin/bash

# Script de build et déploiement Docker pour Instagram Scoring

set -e  # Arrêter en cas d'erreur

# Couleurs pour les logs
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Variables
LOCAL_REGISTRY="localhost:5444"
PROD_SERVER="vmi2733911.contaboserver.net"
IMAGE_NAME="instagram-scraping-scoring"
SSH_KEY="~/.ssh/id_rsa_contabo"
SSH_USER="admin"

# Fonction pour afficher les logs
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Build local
docker_build_local() {
    log_info "Construction de l'image Docker locale..."
    docker build --network=host --squash -t ${LOCAL_REGISTRY}/${IMAGE_NAME}:latest .
    log_success "Image locale construite: ${LOCAL_REGISTRY}/${IMAGE_NAME}:latest"
}

# Push local
docker_push_local() {
    log_info "Push de l'image vers le registre local..."
    docker push ${LOCAL_REGISTRY}/${IMAGE_NAME}:latest
    log_success "Image poussée vers le registre local"
}

# Deploy local (build + push)
docker_deploy_local() {
    docker_build_local
    docker_push_local
    log_success "Déploiement local terminé"
}

# Build production
docker_build_prod() {
    log_info "Construction de l'image Docker pour la production..."
    docker build --network=host --squash -t ${PROD_SERVER}/${IMAGE_NAME}:latest .
    log_success "Image production construite: ${PROD_SERVER}/${IMAGE_NAME}:latest"
}

# Push production (via SSH)
docker_push_prod() {
    log_info "Transfert de l'image vers le serveur de production..."
    log_info "Serveur: ${SSH_USER}@${PROD_SERVER}"

    docker save ${PROD_SERVER}/${IMAGE_NAME}:latest | \
        ssh -i ${SSH_KEY} ${SSH_USER}@${PROD_SERVER} "docker load --quiet=false"

    log_success "Image transférée vers la production"
}

# Deploy production (build + push)
docker_deploy_prod() {
    docker_build_prod
    docker_push_prod
    log_success "Déploiement production terminé"
}

# Afficher l'aide
show_help() {
    echo "Usage: ./docker-build.sh [COMMAND]"
    echo ""
    echo "Commandes disponibles:"
    echo "  build-local       - Construire l'image pour le registre local"
    echo "  push-local        - Pousser l'image vers le registre local"
    echo "  deploy-local      - Build + Push local"
    echo "  build-prod        - Construire l'image pour la production"
    echo "  push-prod         - Transférer l'image vers le serveur de production"
    echo "  deploy-prod       - Build + Push production"
    echo "  help              - Afficher cette aide"
    echo ""
    echo "Exemples:"
    echo "  ./docker-build.sh build-local"
    echo "  ./docker-build.sh deploy-prod"
}

# Main
case "$1" in
    build-local)
        docker_build_local
        ;;
    push-local)
        docker_push_local
        ;;
    deploy-local)
        docker_deploy_local
        ;;
    build-prod)
        docker_build_prod
        ;;
    push-prod)
        docker_push_prod
        ;;
    deploy-prod)
        docker_deploy_prod
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        log_error "Commande invalide: $1"
        echo ""
        show_help
        exit 1
        ;;
esac
