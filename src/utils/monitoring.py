import logging
import os
from datetime import datetime, timedelta

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"

def setup_logger(name="scoring"):
    logger = logging.getLogger(name)
    if not logger.hasHandlers():
        handler = logging.StreamHandler()
        formatter = logging.Formatter(LOG_FORMAT)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(LOG_LEVEL)
    return logger

# Exemple d'utilisation
logger = setup_logger()
logger.info("Monitoring system initialized.")

def format_execution_time(seconds: float) -> str:
    """
    Formate le temps d'exécution en format lisible.
    
    Args:
        seconds: Temps en secondes
        
    Returns:
        String formaté "Xh Ym Zs" ou "Ym Zs" ou "Zs"
    """
    td = timedelta(seconds=seconds)
    
    hours = int(td.total_seconds() // 3600)
    minutes = int((td.total_seconds() % 3600) // 60)
    secs = int(td.total_seconds() % 60)
    
    parts = []
    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0 or hours > 0:  # Afficher minutes si heures présentes
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    
    return " ".join(parts)

def estimate_remaining_time(
    current_batch: int,
    total_batches: int,
    elapsed_time: float
) -> str:
    """
    Estime le temps restant basé sur la progression.
    
    Returns:
        String formaté "~Xh Ym Zs restant"
    """
    if current_batch == 0:
        return "Calcul en cours..."
    
    avg_time_per_batch = elapsed_time / current_batch
    remaining_batches = total_batches - current_batch
    estimated_remaining = avg_time_per_batch * remaining_batches
    
    return f"~{format_execution_time(estimated_remaining)} restant"