import os
import re

from googleapiclient.discovery import build

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")

# Detecta canales oficiales de marca o distribuidor por nombre o descripción.
_PATRON_NOMBRE_MARCA = re.compile(
    r"(?i)(^\s*(tienda|store)\b|\b(argentina|oficial|official|store|tienda)\s*$)"
)
_PATRON_DESCRIPCION_MARCA = re.compile(
    r"(?i)(representante(s)?\s+(oficial(es)?\s+)?de|distribuidor(a)?\s+oficial|"
    r"patrocinador\s+oficial|canal\s+oficial\s+de|tienda\s+oficial|somos\s+la\s+marca)"
)


def _es_posible_canal_marca(snippet):
    nombre = snippet.get("title", "") or ""
    descripcion = snippet.get("description", "") or ""
    return bool(_PATRON_NOMBRE_MARCA.search(nombre) or _PATRON_DESCRIPCION_MARCA.search(descripcion))


def _to_int(value):
    return int(value) if value is not None else None


def obtener_cliente_youtube():
    return build("youtube", "v3", developerKey=YOUTUBE_API_KEY)


def _info_canales_argentina(youtube, channel_ids):
    """Estadísticas de los canales con país declarado AR."""
    info = {}
    channel_ids = list(set(channel_ids))
    for i in range(0, len(channel_ids), 50):  # channels().list acepta hasta 50 ids
        lote = channel_ids[i:i + 50]
        resp = youtube.channels().list(part="snippet,statistics", id=",".join(lote)).execute()
        for c in resp.get("items", []):
            snippet = c.get("snippet", {})
            if snippet.get("country") != "AR":
                continue
            stats = c.get("statistics", {})
            info[c["id"]] = {
                "subscriber_count": None if stats.get("hiddenSubscriberCount") else _to_int(stats.get("subscriberCount")),
                "view_count": _to_int(stats.get("viewCount")),
                "video_count": _to_int(stats.get("videoCount")),
                "posible_canal_marca": _es_posible_canal_marca(snippet),
            }
    return info


def estadisticas_videos(youtube, video_ids):
    """{video_id: {view_count, like_count, comment_count}} en batch."""
    stats_por_video = {}
    video_ids = list(set(video_ids))
    for i in range(0, len(video_ids), 50):  # videos().list acepta hasta 50 ids
        lote = video_ids[i:i + 50]
        resp = youtube.videos().list(part="statistics", id=",".join(lote)).execute()
        for v in resp.get("items", []):
            stats = v.get("statistics", {})
            stats_por_video[v["id"]] = {
                "view_count": _to_int(stats.get("viewCount")),
                "like_count": _to_int(stats.get("likeCount")),  # ausente si el canal oculta los likes
                "comment_count": _to_int(stats.get("commentCount")),
            }
    return stats_por_video


def buscar_videos_y_canales(query: str, n: int = 3, max_paginas: int = 10):
    """Hasta n canales únicos de Argentina (1 video c/u) para un query, paginando hasta max_paginas."""
    youtube = obtener_cliente_youtube()

    canales_ar = {}
    channel_ids_vistos = set()
    page_token = None

    for _ in range(max_paginas):
        response = youtube.search().list(
            q=query,
            part="snippet",
            type="video",
            maxResults=50,
            relevanceLanguage="es",
            regionCode="AR",  # prioriza resultados de AR, no filtra
            pageToken=page_token,
        ).execute()

        nuevos = []
        for item in response.get("items", []):
            snippet = item.get("snippet", {})
            video_id = item.get("id", {}).get("videoId")
            channel_id = snippet.get("channelId")
            if video_id and channel_id:
                nuevos.append({
                    "video_id": video_id,
                    "canal_id": channel_id,
                    "canal_nombre": snippet.get("channelTitle"),
                    "video_titulo": snippet.get("title"),
                })

        canales_nuevos = {c["canal_id"] for c in nuevos} - channel_ids_vistos
        if canales_nuevos:
            info_ar_nuevos = _info_canales_argentina(youtube, canales_nuevos)
            for c in nuevos:
                if c["canal_id"] in info_ar_nuevos and c["canal_id"] not in canales_ar:
                    c.update(info_ar_nuevos[c["canal_id"]])
                    canales_ar[c["canal_id"]] = c

        channel_ids_vistos.update(c["canal_id"] for c in nuevos)

        if len(canales_ar) >= n:
            break
        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return list(canales_ar.values())[:n]


def comentarios_video(video_id: str, n: int = 50):
    """Comentarios de primer nivel de un video, ordenados por relevancia."""
    youtube = obtener_cliente_youtube()
    comentarios = []
    try:
        response = youtube.commentThreads().list(
            videoId=video_id,
            part="snippet",
            maxResults=min(n, 100),
            textFormat="plainText",
            order="relevance",
        ).execute()
        for item in response.get("items", []):
            hilo = item["snippet"]
            comentario = hilo["topLevelComment"]["snippet"]
            comentarios.append({
                "comentario_id": item["id"],
                "texto": comentario.get("textDisplay", ""),
                "fecha_publicacion": comentario.get("publishedAt", ""),
                "likes": comentario.get("likeCount", 0),
                "respuestas": hilo.get("totalReplyCount", 0),
            })
    except Exception as e:
        print(f"[WARN] No se pudieron extraer comentarios para el video {video_id}: {e}")
    return comentarios
