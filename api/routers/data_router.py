from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from api.data.data_loader import InstagramDataLoader, LoaderConfig, DatabaseConfig

router = APIRouter(
    prefix="/data",
    tags=["Data Loader"],
    responses={404: {"description": "Not found"}},
)

# ✅ Initialisation du loader
db_config = DatabaseConfig(
    type="postgresql",
    host="localhost",
    port=5432,
    database="instagram_analyzer",
    username="postgres",
    password="Sam7Zou2"
)
loader = InstagramDataLoader(LoaderConfig(database=db_config))

# ===============================
# 🧩 ROUTES DISPONIBLES
# ===============================

@router.get("/users", summary="Récupérer la liste des utilisateurs")
def get_all_users(limit: int = Query(10, description="Nombre maximum d'utilisateurs à retourner")):
    """Retourne une liste d'utilisateurs"""
    try:
        users = loader.load_all_users(limit=limit)
        return {"count": len(users), "data": users}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/users/{user_id}", summary="Récupérer un utilisateur par ID")
def get_user_by_id(user_id: str):
    """Retourne un utilisateur spécifique"""
    try:
        user = loader.load_user_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="Utilisateur non trouvé")
        return user
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/users/{user_id}/followers", summary="Récupérer les followers d'un utilisateur")
def get_user_followers(user_id: str):
    """Retourne la liste des followers d'un utilisateur"""
    try:
        followers = loader.get_followers(user_id)
        return {"count": len(followers), "data": followers}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/users/{user_id}/followings", summary="Récupérer les followings d'un utilisateur")
def get_user_followings(user_id: str):
    """Retourne la liste des followings d'un utilisateur"""
    try:
        followings = loader.get_followings(user_id)
        return {"count": len(followings), "data": followings}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/users/{user_id}/posts", summary="Récupérer les posts d'un utilisateur")
def get_user_posts(user_id: str):
    """Retourne les posts d’un utilisateur"""
    try:
        posts = loader.get_posts(user_id)
        return {"count": len(posts), "data": posts}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/hobbies/{hobby_id}/keywords", summary="Récupérer les mots-clés associés à un hobby")
def get_hobby_keywords(hobby_id: int):
    """Retourne les mots-clés liés à un hobby (chrétien, université, etc.)"""
    try:
        keywords = loader.load_hobby_keywords_by_hobby_id(hobby_id)
        return {"count": len(keywords), "keywords": keywords}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/hobbies/{hobby_id}/users", summary="Récupérer les utilisateurs liés à un hobby")
def get_hobby_users(hobby_id: int):
    """Retourne les utilisateurs associés à un hobby"""
    try:
        users = loader.load_user_ids_by_hobby(hobby_id)
        return {"count": len(users), "data": users}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
