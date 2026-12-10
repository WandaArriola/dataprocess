"""EXTRACT YouTube: canales argentinos de cada categoría, sus videos recientes y comentarios.

Costo en cuota: search.list 100 unidades por página; el resto de las llamadas, 1.
"""
import html
import os
import re
from datetime import datetime, timedelta, timezone

from googleapiclient.discovery import build

from pipeline.config import (
    CANALES_EXCLUIDOS, CANALES_POR_CATEGORIA, CATEGORIAS, COMENTARIOS_POR_CANAL,
    IDIOMA, MAX_PAGINAS_BUSQUEDA, PAIS, VIDEOS_RECIENTES,
)

# Canales de marcas, tiendas o medios, detectados por nombre o descripción.
_NOMBRE_MARCA = re.compile(
    r"(?i)(^\s*(tienda|store)\b|\b(argentina|oficial|official|store|tienda|tv)\s*$|\sAR\s*$|noticias|computaci[oó]n|inform[aá]tica|insumos)"
)
_DESCRIPCION_MARCA = re.compile(
    r"(?i)(representante(s)?\s+(oficial(es)?\s+)?de|distribuidor(a)?\s+oficial|"
    r"canal\s+oficial\s+de|tienda\s+oficial|somos\s+la\s+marca)"
)


def _es_canal_de_marca(snippet: dict) -> bool:
    if snippet.get("title") in CANALES_EXCLUIDOS:
        return True
    return bool(
        _NOMBRE_MARCA.search(snippet.get("title", ""))
        or _DESCRIPCION_MARCA.search(snippet.get("description", ""))
    )


def _int(valor):
    return int(valor) if valor is not None else None


def _lotes(ids, n=50):
    ids = list(ids)
    for i in range(0, len(ids), n):
        yield ids[i:i + n]


def _canales_argentinos(yt, channel_ids) -> dict:
    """Canales con país declarado AR, excluyendo marcas, tiendas y medios."""
    canales = {}
    for lote in _lotes(channel_ids):
        resp = yt.channels().list(part="snippet,statistics,contentDetails", id=",".join(lote)).execute()
        for c in resp.get("items", []):
            snippet, stats = c["snippet"], c.get("statistics", {})
            if snippet.get("country") != PAIS.upper() or _es_canal_de_marca(snippet):
                continue
            canales[c["id"]] = {
                "canal_id": c["id"],
                "canal": snippet.get("title"),
                "suscriptores": None if stats.get("hiddenSubscriberCount") else _int(stats.get("subscriberCount")),
                "vistas_totales": _int(stats.get("viewCount")),
                "videos_total": _int(stats.get("videoCount")),
                "_uploads": c["contentDetails"]["relatedPlaylists"]["uploads"],
            }
    return canales


def _buscar_canales(yt, busqueda: str) -> list[dict]:
    """Pagina la búsqueda hasta juntar CANALES_POR_CATEGORIA canales AR (1 video representativo c/u)."""
    desde = (datetime.now(timezone.utc) - timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%SZ")
    encontrados, vistos, page_token = {}, set(), None
    for _ in range(MAX_PAGINAS_BUSQUEDA):
        resp = yt.search().list(
            q=busqueda, part="snippet", type="video", maxResults=50,
            relevanceLanguage=IDIOMA, regionCode=PAIS.upper(),
            publishedAfter=desde, pageToken=page_token,
        ).execute()
        videos = [
            (i["id"]["videoId"], i["snippet"]["channelId"], html.unescape(i["snippet"]["title"]))
            for i in resp.get("items", [])
        ]
        nuevos = {canal_id for _, canal_id, _ in videos} - vistos
        vistos |= nuevos
        argentinos = _canales_argentinos(yt, nuevos) if nuevos else {}
        for video_id, canal_id, titulo in videos:
            if canal_id in argentinos and canal_id not in encontrados:
                encontrados[canal_id] = {**argentinos[canal_id], "video_id": video_id, "video_titulo": titulo}
        page_token = resp.get("nextPageToken")
        if len(encontrados) >= CANALES_POR_CATEGORIA or not page_token:
            break
    return list(encontrados.values())[:CANALES_POR_CATEGORIA]


def _videos_recientes(yt, canal: dict) -> list[dict]:
    """Estadísticas de los últimos VIDEOS_RECIENTES videos del canal."""
    items = yt.playlistItems().list(
        part="contentDetails", playlistId=canal["_uploads"], maxResults=VIDEOS_RECIENTES
    ).execute().get("items", [])
    ids = [i["contentDetails"]["videoId"] for i in items]
    if not ids:
        return []
    resp = yt.videos().list(part="statistics", id=",".join(ids)).execute()
    return [
        {
            "video_id": v["id"],
            "vistas": _int(v["statistics"].get("viewCount")),
            "likes": _int(v["statistics"].get("likeCount")),  # ausente si el canal oculta los likes
            "comentarios": _int(v["statistics"].get("commentCount")),
        }
        for v in resp.get("items", [])
    ]


def _comentarios(yt, video_id: str, n: int) -> list[dict]:
    """Comentarios de primer nivel, ordenados por relevancia."""
    try:
        resp = yt.commentThreads().list(
            videoId=video_id, part="snippet", maxResults=n,
            textFormat="plainText", order="relevance",
        ).execute()
    except Exception as e:  # comentarios desactivados en el video
        print(f"  [aviso] sin comentarios para {video_id}: {e.__class__.__name__}")
        return []
    return [
        {
            "video_id": video_id,
            "comentario_id": item["id"],
            "texto": item["snippet"]["topLevelComment"]["snippet"].get("textDisplay", ""),
            "likes": item["snippet"]["topLevelComment"]["snippet"].get("likeCount", 0),
            "fecha_comentario": item["snippet"]["topLevelComment"]["snippet"].get("publishedAt"),
        }
        for item in resp.get("items", [])
    ]


def _comentarios_del_canal(yt, canal: dict) -> list[dict]:
    """Primero el video encontrado; si no alcanza, los videos recientes más vistos del canal."""
    recientes = sorted(canal["videos_recientes"], key=lambda v: v["vistas"] or 0, reverse=True)
    videos = [canal["video_id"]] + [v["video_id"] for v in recientes if v["video_id"] != canal["video_id"]]
    comentarios = []
    for video_id in videos[:4]:
        comentarios += _comentarios(yt, video_id, COMENTARIOS_POR_CANAL - len(comentarios))
        if len(comentarios) >= COMENTARIOS_POR_CANAL:
            break
    return comentarios


def extraer_youtube() -> dict:
    yt = build("youtube", "v3", developerKey=os.environ["YOUTUBE_API_KEY"], cache_discovery=False)
    canales, comentarios = [], []
    for categoria, meta in CATEGORIAS.items():
        encontrados = _buscar_canales(yt, meta["busqueda"])
        for canal in encontrados:
            canal["videos_recientes"] = _videos_recientes(yt, canal)
            del canal["_uploads"]
            canales.append({"categoria": categoria, **canal})
            for c in _comentarios_del_canal(yt, canal):
                comentarios.append({"categoria": categoria, "canal_id": canal["canal_id"], **c})
        print(f"  {meta['producto']}: {len(encontrados)} canales")
    return {"canales": canales, "comentarios": comentarios}
