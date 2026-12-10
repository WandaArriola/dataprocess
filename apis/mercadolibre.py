"""Cliente de la API de Mercado Libre (no conectado al pipeline, ver apis/README.md).

OAuth2: el primer token se genera con ml_oauth_setup.py y se renueva con el refresh_token.
Variables de entorno: ML_APP_ID, ML_APP_SECRET.
"""
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import requests

ML_SITE = "MLA"
ML_API = "https://api.mercadolibre.com"
ML_OAUTH_URL = f"{ML_API}/oauth/token"
TOKEN_FILE = Path(__file__).resolve().parent / "ml_tokens.json"


def guardar_token(token: dict) -> None:
    token = dict(token)
    token["expires_at"] = (datetime.now() + timedelta(seconds=int(token.get("expires_in", 21600)))).isoformat()
    TOKEN_FILE.write_text(json.dumps(token, indent=1), encoding="utf-8")


def _leer_token() -> dict:
    if not TOKEN_FILE.exists():
        raise RuntimeError("No hay token de Mercado Libre. Corré apis/ml_oauth_setup.py para generar el primero.")
    return json.loads(TOKEN_FILE.read_text(encoding="utf-8"))


def _refrescar_token(refresh_token: str) -> str:
    resp = requests.post(ML_OAUTH_URL, data={
        "grant_type": "refresh_token",
        "client_id": os.environ["ML_APP_ID"],
        "client_secret": os.environ["ML_APP_SECRET"],
        "refresh_token": refresh_token,
    }, timeout=30)
    resp.raise_for_status()
    token = resp.json()
    guardar_token(token)  # Mercado Libre entrega un refresh_token nuevo en cada renovación
    return token["access_token"]


def _get_access_token() -> str:
    token = _leer_token()
    expira = token.get("expires_at")
    if expira and datetime.fromisoformat(expira) > datetime.now() + timedelta(minutes=5):
        return token["access_token"]
    if not token.get("refresh_token"):
        raise RuntimeError("El token venció y no tiene refresh_token. Corré apis/ml_oauth_setup.py de nuevo.")
    return _refrescar_token(token["refresh_token"])


def _headers() -> dict:
    return {"Authorization": f"Bearer {_get_access_token()}"}


def resolver_categoria(keyword: str) -> str:
    """Category ID más relevante para un keyword (no requiere token)."""
    resp = requests.get(
        f"{ML_API}/sites/{ML_SITE}/domain_discovery/search",
        params={"q": keyword, "limit": 1},
        timeout=30,
    )
    resp.raise_for_status()
    resultados = resp.json()
    if not resultados:
        raise RuntimeError(f"Mercado Libre no pudo resolver una categoría para '{keyword}'")
    return resultados[0]["category_id"]


def productos_catalogo(keyword: str, n: int = 20) -> list[dict]:
    """Productos de catálogo para un keyword. posicion_ranking es orden de relevancia, no de ventas."""
    resp = requests.get(
        f"{ML_API}/products/search",
        params={"site_id": ML_SITE, "q": keyword, "category": resolver_categoria(keyword),
                "status": "active", "limit": n},
        headers=_headers(),
        timeout=30,
    )
    resp.raise_for_status()
    return [
        {"product_id": item.get("id"), "titulo": item.get("name"), "posicion_ranking": i}
        for i, item in enumerate(resp.json().get("results", []), start=1)
    ]


def detalle_publicacion(item_id: str) -> dict:
    """Precio y link de una publicación puntual (item_id tipo MLA123...)."""
    resp = requests.get(f"{ML_API}/items/{item_id}", headers=_headers(), timeout=30)
    resp.raise_for_status()
    item = resp.json()
    return {"item_id": item_id, "titulo": item.get("title"), "precio": item.get("price"),
            "moneda": item.get("currency_id"), "permalink": item.get("permalink")}
