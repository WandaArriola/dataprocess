import google_play_scraper as gps
from google_play_scraper import Sort

# Top por categoría: búsqueda por nombre de categoría, filtrada por genreId y ordenada por instalaciones.
CATEGORIAS = {
    "HEALTH_AND_FITNESS": "Salud y bienestar",
    "GAME": "Juegos",
    "SPORTS": "Deportes",
}


def _pertenece_a_categoria(genre_id, categoria_id):
    if not genre_id:
        return False
    if categoria_id == "GAME":
        # Los juegos usan subcategorías (GAME_ACTION, GAME_ARCADE, ...).
        return genre_id.startswith("GAME_")
    return genre_id == categoria_id


def top_apps_por_categoria(categoria_id, country="ar", lang="es", n_top=20, n_search=60):
    query = CATEGORIAS[categoria_id]
    candidatos = gps.search(query, n_hits=n_search, lang=lang, country=country)

    vistos = set()
    apps = []
    for candidato in candidatos:
        app_id = candidato["appId"]
        if app_id in vistos:
            continue
        vistos.add(app_id)

        detalle = gps.app(app_id, lang=lang, country=country)
        if not _pertenece_a_categoria(detalle.get("genreId"), categoria_id):
            continue

        apps.append({
            "min_installs": detalle.get("minInstalls") or 0,
            "app_id": app_id,
            "categoria": query,
            "nombre": detalle.get("title"),
            "rating": detalle.get("score"),
            "cantidad_resenas": detalle.get("ratings"),
            "instalaciones": detalle.get("installs"),
            "es_gratis": detalle.get("free"),
        })

    apps.sort(key=lambda a: a["min_installs"], reverse=True)
    for app in apps:
        del app["min_installs"]
    return apps[:n_top]


def resenas_app(app_id, country="ar", lang="es", n=40):
    resenas, _ = gps.reviews(app_id, lang=lang, country=country, sort=Sort.NEWEST, count=n)
    return resenas
