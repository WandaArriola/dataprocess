# APIs no conectadas al pipeline

Integraciones que se probaron durante el proyecto y quedaron fuera del pipeline publicado.
Se guardan como referencia; ninguna se ejecuta en GitHub Actions.

| Archivo | API | Por qué no está en el pipeline |
|---|---|---|
| `mercadolibre.py` | Mercado Libre (OAuth2) | Para apps de terceros ya no da precios, ventas ni "más vendidos" (403); solo productos de catálogo por relevancia. El token se renueva solo, pero cada renovación entrega un refresh_token nuevo, difícil de persistir desde GitHub Actions. |
| `ml_oauth_setup.py` | Mercado Libre | Script manual para generar el primer token (`python apis/ml_oauth_setup.py`). |
| `youtube_original.py` | YouTube Data API v3 | Primera versión. Reemplazada por `pipeline/youtube.py` (alcance por vistas medianas y comentarios de varios videos). |
| `playstore_original.py` | Google Play (scraper) | Primera versión, con `top_apps_por_categoria()` (apps más instaladas de una categoría). Reemplazada por `pipeline/playstore.py`. |
| — | NewsAPI | Hay clave (`NEWSAPI_KEY`) pero no llegó a haber código. |

Credenciales: van en `.env` en la raíz del repo (ignorado por git):

```
YOUTUBE_API_KEY=...
NEWSAPI_KEY=...
ML_APP_ID=...
ML_APP_SECRET=...
ML_REDIRECT_URI=...
```

El token de Mercado Libre se guarda en `apis/ml_tokens.json`, también ignorado por git.
