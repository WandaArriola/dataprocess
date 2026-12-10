"""Autoriza la app de Mercado Libre (OAuth authorization_code) y guarda el primer token.

Requiere ML_APP_ID, ML_APP_SECRET y ML_REDIRECT_URI (igual al configurado en el devcenter).

    python apis/ml_oauth_setup.py
"""
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mercadolibre import ML_OAUTH_URL, TOKEN_FILE, guardar_token  # noqa: E402


def main():
    app_id = os.environ["ML_APP_ID"]
    app_secret = os.environ["ML_APP_SECRET"]
    redirect_uri = os.environ["ML_REDIRECT_URI"]

    auth_url = (
        "https://auth.mercadolibre.com.ar/authorization"
        f"?response_type=code&client_id={app_id}&redirect_uri={redirect_uri}"
    )
    print("1. Abrí esta URL, iniciá sesión con tu cuenta de Mercado Libre y autorizá la app:\n")
    print(f"   {auth_url}\n")
    print("2. Te va a redirigir a algo como "
          f"{redirect_uri}?code=TG-xxxxxxxx... aunque la página de destino no cargue.")
    codigo = input("3. Pegá acá el valor de 'code' de esa URL: ").strip()

    resp = requests.post(ML_OAUTH_URL, data={
        "grant_type": "authorization_code",
        "client_id": app_id,
        "client_secret": app_secret,
        "code": codigo,
        "redirect_uri": redirect_uri,
    }, timeout=30)
    resp.raise_for_status()
    token = resp.json()
    guardar_token(token)

    if not token.get("refresh_token"):
        print("\nAviso: no vino refresh_token. Tildá el flujo 'Refresh Token' en el devcenter y repetí.")
    print(f"\nToken guardado en {TOKEN_FILE}.")


if __name__ == "__main__":
    main()
