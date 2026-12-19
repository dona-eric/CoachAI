"""Client de l'API publique Wger et normalisation des exercices (port de lib/wger.ts).

Les données Wger sont publiées principalement sous licence CC-BY-SA 4.0 : l'attribution doit
être conservée dans toute redistribution.
"""

import asyncio
import logging
import math
import re
import time
import unicodedata
from collections import defaultdict
from typing import Any

import httpx
from pymongo import ReplaceOne
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings
from app.utils.dates import utcnow
from app.utils.mongo import serialize

logger = logging.getLogger(__name__)

PAGE_SIZE = 100
LANG_FR, LANG_EN = 12, 2

# Champs bruts conservés en base pour la synchronisation, mais jamais renvoyés aux clients.
RAW_RECORD_FIELDS = ("translationRecords", "commentRecords", "imageRecords", "videoRecords", "wgerAliasRecords")
DETAIL_PROJECTION = {field: 0 for field in RAW_RECORD_FIELDS}
LIST_PROJECTION = {**DETAIL_PROJECTION, "translations": 0, "exerciseComments": 0, "aliasRecords": 0}


class WgerUnavailableError(Exception):
    pass


# ─── HTTP ────────────────────────────────────────────────────────────────────


def _client(timeout: float | None = None) -> httpx.AsyncClient:
    settings = get_settings()
    return httpx.AsyncClient(
        base_url=settings.WGER_API_URL.rstrip("/"),
        timeout=timeout or settings.WGER_TIMEOUT_SECONDS,
        headers={"Accept": "application/json"},
    )


async def _get(client: httpx.AsyncClient, path: str) -> Any:
    try:
        response = await client.get(path)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as exc:
        raise WgerUnavailableError(f"Wger {path} : {exc!r}") from exc


async def _get_all(client: httpx.AsyncClient, path: str, semaphore: asyncio.Semaphore) -> list[dict[str, Any]]:
    """Récupère toutes les pages d'une liste paginée Wger (`path` sans paramètres limit/offset)."""
    separator = "&" if "?" in path else "?"
    first = await _get(client, f"{path}{separator}limit={PAGE_SIZE}&offset=0")
    pages = math.ceil(first["count"] / PAGE_SIZE)

    async def page(index: int) -> list[dict[str, Any]]:
        async with semaphore:
            data = await _get(client, f"{path}{separator}limit={PAGE_SIZE}&offset={index * PAGE_SIZE}")
            return data["results"]

    rest = await asyncio.gather(*(page(index) for index in range(1, pages)))
    return [*first["results"], *(item for results in rest for item in results)]


# ─── Normalisation ───────────────────────────────────────────────────────────


def slugify(value: str) -> str:
    ascii_value = "".join(char for char in unicodedata.normalize("NFD", value) if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", "-", ascii_value.lower()).strip("-")


def _strip_html(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", value)).strip()


def _pick_translation(translations: list[dict[str, Any]]) -> dict[str, Any] | None:
    for language in (LANG_FR, LANG_EN):
        found = next((t for t in translations if t.get("language") == language), None)
        if found:
            return found
    return next((t for t in translations if t.get("name")), None)


def _map_category(name: str) -> str:
    name = name.lower()
    if "cardio" in name:
        return "cardio"
    if "stretch" in name or "mobility" in name:
        return "mobilite"
    if "abs" in name or "core" in name:
        return "core"
    return "force"


def _map_equipment(equipment: list[dict[str, Any]]) -> str:
    names = [(item.get("name") or "").lower() for item in equipment]
    if any("bodyweight" in name for name in names) or not equipment:
        return "bodyweight"
    if any(keyword in name for name in names for keyword in ("dumbbell", "barbell", "cable", "machine", "kettlebell")):
        return "salle"
    return "maison"


def _first_defined(*values: Any) -> Any:
    """Équivalent de l'opérateur `??` de JavaScript."""
    return next((value for value in values if value is not None), None)


def _parse_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def normalize_exercise(
    exercise: dict[str, Any],
    summary: dict[str, Any] | None = None,
    comments: list[dict[str, Any]] | None = None,
    translations: list[dict[str, Any]] | None = None,
    images: list[dict[str, Any]] | None = None,
    aliases: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    translations = translations if translations is not None else exercise.get("translations", [])
    translation = _pick_translation(translations)
    if not translation or not translation.get("name"):
        return None

    summary = summary or {}
    ex_id, ex_uuid = exercise["id"], exercise["uuid"]
    muscles = exercise.get("muscles", [])
    muscles_secondary = exercise.get("muscles_secondary", [])
    equipment = exercise.get("equipment", [])
    primary = [_first_defined(m.get("name_en"), m.get("name")) for m in muscles]
    secondary = [_first_defined(m.get("name_en"), m.get("name")) for m in muscles_secondary]
    name = translation["name"].strip()

    translation_ids = {t["id"] for t in translations}
    related_comments = [c for c in comments or [] if c.get("translation") in translation_ids]
    related_aliases = [a for a in aliases or [] if a.get("translation") in translation_ids]

    unique_videos: dict[str, dict[str, Any]] = {}
    for video in exercise.get("videos") or []:
        url = _first_defined(video.get("video"), video.get("url"))
        if url:
            key = video.get("uuid") or f"{_first_defined(video.get('exercise'), ex_id)}:{url}"
            unique_videos[key] = video
    videos = list(unique_videos.values())

    source_images = images or [
        {
            "id": index,
            "uuid": f"{ex_uuid}-image-{index}",
            "exercise": ex_id,
            "exercise_uuid": ex_uuid,
            "image": image.get("image"),
            "thumbnails": {},
            "is_main": image.get("is_main", False),
            "style": "",
            "license": 0,
            "license_title": "",
            "license_object_url": "",
            "license_author": "",
            "license_author_url": "",
            "license_derivative_source_url": "",
            "author_history": [],
            "is_ai_generated": False,
        }
        for index, image in enumerate(exercise.get("images") or [])
    ]
    main_image = next((i for i in source_images if i.get("is_main")), source_images[0] if source_images else None)
    description = translation.get("description")

    return {
        "id": f"wger-{ex_id}",
        "slug": f"{slugify(name)}-{ex_id}",
        "name": name,
        "emoji": "🏋️",
        "category": _map_category(exercise.get("category", {}).get("name", "")),
        "categoryName": exercise.get("category", {}).get("name", ""),
        "equipment": _map_equipment(equipment),
        "level": "intermediaire",
        "muscles": [*primary, *secondary],
        "primaryMuscles": primary,
        "secondaryMuscles": secondary,
        "equipmentNames": [item.get("name") for item in equipment],
        "duration": "3 séries",
        "description": _strip_html(
            description if description is not None else "Exercice issu de la bibliothèque Wger."
        ),
        "steps": [],
        "errors": [],
        "variants": [],
        "kcalPerMin": 6,
        "source": "wger",
        "sourceId": ex_id,
        "uuid": ex_uuid,
        "created": summary.get("created"),
        "lastUpdate": summary.get("last_update"),
        "categoryId": _first_defined(summary.get("category"), exercise.get("category", {}).get("id")),
        "muscleIds": _first_defined(summary.get("muscles"), [m["id"] for m in muscles]),
        "secondaryMuscleIds": _first_defined(summary.get("muscles_secondary"), [m["id"] for m in muscles_secondary]),
        "equipmentIds": _first_defined(summary.get("equipment"), [item["id"] for item in equipment]),
        "wgerEquipment": [{"id": item["id"], "name": item.get("name")} for item in equipment],
        "variationGroup": summary.get("variation_group"),
        "imageUrl": main_image.get("image") if main_image else None,
        "images": [
            {
                "id": i.get("id"),
                "uuid": i.get("uuid"),
                "exerciseId": i.get("exercise"),
                "exerciseUuid": i.get("exercise_uuid"),
                "image": i.get("image"),
                "thumbnails": i.get("thumbnails", {}),
                "isMain": i.get("is_main"),
                "style": i.get("style"),
                "license": i.get("license"),
                "licenseTitle": i.get("license_title"),
                "licenseObjectUrl": i.get("license_object_url"),
                "licenseAuthor": i.get("license_author"),
                "licenseAuthorUrl": i.get("license_author_url"),
                "licenseDerivativeSourceUrl": i.get("license_derivative_source_url"),
                "authorHistory": i.get("author_history", []),
                "isAiGenerated": i.get("is_ai_generated"),
            }
            for i in source_images
        ],
        "imageRecords": source_images,
        "videos": [
            {
                "id": v.get("id"),
                "uuid": v.get("uuid"),
                "exerciseId": _first_defined(v.get("exercise"), ex_id),
                "exerciseUuid": _first_defined(v.get("exercise_uuid"), ex_uuid),
                "url": _first_defined(v.get("video"), v.get("url")),
                "isMain": v.get("is_main"),
                "durationSeconds": _parse_float(v.get("duration")) if v.get("duration") else None,
                "width": v.get("width"),
                "height": v.get("height"),
            }
            for v in videos
        ],
        "videoRecords": [
            {
                "id": v.get("id") or 0,
                "uuid": v["uuid"],
                "exercise": v["exercise"],
                "exercise_uuid": _first_defined(v.get("exercise_uuid"), ex_uuid),
                "video": v["video"],
                "is_main": v.get("is_main") or False,
                "size": v.get("size") or 0,
                "duration": v.get("duration") or "",
                "width": v.get("width") or 0,
                "height": v.get("height") or 0,
                "codec": v.get("codec") or "",
                "codec_long": v.get("codec_long") or "",
                "license": v.get("license") or 0,
                "license_title": v.get("license_title") or "",
                "license_object_url": v.get("license_object_url") or "",
                "license_author": v.get("license_author") or "",
                "license_author_url": v.get("license_author_url") or "",
                "license_derivative_source_url": v.get("license_derivative_source_url") or "",
                "author_history": v.get("author_history") or [],
            }
            for v in videos
            if v.get("video") and v.get("exercise") is not None and v.get("uuid")
        ],
        "videoUrls": [url for v in videos if (url := _first_defined(v.get("video"), v.get("url")))],
        "aliases": list(
            dict.fromkeys(
                [a.get("alias") for a in exercise.get("aliases") or []] + [a.get("alias") for a in related_aliases]
            )
        ),
        "aliasRecords": [
            {"id": a.get("id"), "uuid": a.get("uuid"), "translationId": a.get("translation"), "alias": a.get("alias")}
            for a in related_aliases
        ],
        "wgerAliasRecords": related_aliases,
        "comments": [c.get("comment") for c in exercise.get("comments") or []],
        "exerciseComments": [
            {
                "id": c.get("id"),
                "uuid": c.get("uuid"),
                "translationId": c.get("translation"),
                "comment": c.get("comment"),
            }
            for c in related_comments
        ],
        "commentRecords": related_comments,
        "translationRecords": translations,
        "translations": [
            {
                "id": t.get("id"),
                "uuid": t.get("uuid"),
                "exerciseId": t.get("exercise"),
                "name": t.get("name"),
                "description": t.get("description"),
                "descriptionSource": t.get("description_source"),
                "created": t.get("created"),
                "language": t.get("language"),
                "licenseAuthor": t.get("license_author"),
            }
            for t in translations
        ],
    }


# ─── Lecture de l'API Wger ───────────────────────────────────────────────────


async def fetch_catalog_metadata() -> dict[str, list[dict[str, Any]]]:
    async with _client() as client:
        muscles, equipment, categories = await asyncio.gather(
            _get(client, "/muscle/?limit=100"),
            _get(client, "/equipment/?limit=100"),
            _get(client, "/exercisecategory/?limit=100"),
        )
    return {"muscles": muscles["results"], "equipment": equipment["results"], "categories": categories["results"]}


async def fetch_trophies() -> list[dict[str, Any]]:
    async with _client() as client:
        return await _get_all(client, "/trophy/", asyncio.Semaphore(get_settings().WGER_CONCURRENCY))


async def fetch_exercises() -> list[dict[str, Any]]:
    """Catalogue complet : ~1 requête par exercice, à réserver à la synchronisation."""
    semaphore = asyncio.Semaphore(get_settings().WGER_CONCURRENCY)
    async with _client() as client:
        (
            summaries,
            video_records,
            image_records,
            alias_records,
            comment_records,
            translation_records,
        ) = await asyncio.gather(
            _get_all(client, "/exercise/", semaphore),
            _get_all(client, "/video/", semaphore),
            _get_all(client, "/exerciseimage/", semaphore),
            _get_all(client, "/exercisealias/", semaphore),
            _get_all(client, "/exercisecomment/", semaphore),
            _get_all(client, "/exercise-translation/", semaphore),
        )

        translations_by_exercise: dict[int, list[dict[str, Any]]] = defaultdict(list)
        translation_to_exercise: dict[int, int] = {}
        for translation in translation_records:
            translations_by_exercise[translation["exercise"]].append(translation)
            translation_to_exercise[translation["id"]] = translation["exercise"]
        videos_by_exercise: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for video in video_records:
            videos_by_exercise[video["exercise"]].append(video)
        images_by_exercise: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for image in image_records:
            images_by_exercise[image["exercise"]].append(image)
        aliases_by_exercise: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for alias in alias_records:
            exercise_id = translation_to_exercise.get(alias["translation"])
            if exercise_id is not None:
                aliases_by_exercise[exercise_id].append(alias)

        async def detail(summary: dict[str, Any]) -> dict[str, Any]:
            async with semaphore:
                info = await _get(client, f"/exerciseinfo/{summary['id']}/")
            info["videos"] = [*videos_by_exercise.get(summary["id"], []), *(info.get("videos") or [])]
            return info

        details = await asyncio.gather(*(detail(summary) for summary in summaries))

    exercises = []
    for summary, info in zip(summaries, details, strict=True):
        normalized = normalize_exercise(
            info,
            summary,
            comment_records,
            translations_by_exercise.get(summary["id"]) or info.get("translations", []),
            images_by_exercise.get(summary["id"], []),
            aliases_by_exercise.get(summary["id"], []),
        )
        if normalized:
            exercises.append(normalized)
    return exercises


_featured_cache: tuple[float, dict[str, Any] | None] | None = None
FEATURED_TTL_SECONDS = 3600


async def fetch_featured_exercise() -> dict[str, Any] | None:
    """Exercice de démonstration de la page d'accueil (mis en cache une heure)."""
    global _featured_cache
    if _featured_cache and time.monotonic() - _featured_cache[0] < FEATURED_TTL_SECONDS:
        return _featured_cache[1]

    async with _client() as client:
        page = await _get(client, "/exerciseinfo/?limit=20&offset=0")

        async def with_videos(info: dict[str, Any]) -> dict[str, Any] | None:
            videos = await _get(client, f"/video/?exercise={info['id']}&limit=100")
            return normalize_exercise({**info, "videos": [*videos["results"], *(info.get("videos") or [])]})

        candidates = [e for e in await asyncio.gather(*(with_videos(i) for i in page["results"])) if e]

    def has_media(exercise: dict[str, Any]) -> bool:
        return bool(exercise["videoUrls"] or exercise["imageUrl"])

    arm = next(
        (
            e
            for e in candidates
            if re.search(r"biceps|triceps|brachial", f"{e['name']} {' '.join(e['muscles'])}".lower()) and has_media(e)
        ),
        None,
    )
    featured = arm or next((e for e in candidates if has_media(e)), None)
    if featured:
        featured = {key: value for key, value in featured.items() if key not in RAW_RECORD_FIELDS}
    _featured_cache = (time.monotonic(), featured)
    return featured


async def fetch_exercise_by_source_id(source_id: int) -> dict[str, Any] | None:
    async with _client() as client:
        try:
            info = await _get(client, f"/exerciseinfo/{source_id}/")
        except WgerUnavailableError as exc:
            if isinstance(exc.__cause__, httpx.HTTPStatusError) and exc.__cause__.response.status_code == 404:
                return None
            raise
        videos, translations, comments = await asyncio.gather(
            _get(client, f"/video/?exercise={source_id}&limit=100"),
            _get(client, f"/exercise-translation/?exercise={source_id}&limit=100"),
            _get_all(client, "/exercisecomment/", asyncio.Semaphore(get_settings().WGER_CONCURRENCY)),
        )
    return normalize_exercise(
        {**info, "videos": [*(info.get("videos") or []), *videos["results"]]},
        None,
        comments,
        translations["results"],
    )


async def search_foods(search: str, page: int = 1) -> list[dict[str, Any]]:
    # /ingredientinfo/ répond souvent en 7-8 s : délai dédié, plus long que celui du reste de l'API.
    async with _client(get_settings().WGER_FOOD_TIMEOUT_SECONDS) as client:
        data = await client_get_foods(client, search, page)

    def number(value: Any) -> float:
        return _parse_float(value) or 0

    return [
        {
            "id": f"wger-food-{food['id']}",
            "uuid": food.get("uuid"),
            "name": food.get("name"),
            "commonName": food.get("common_name"),
            "brand": food.get("brand"),
            "sourceName": food.get("source_name"),
            "sourceUrl": food.get("source_url"),
            "code": food.get("code"),
            "emoji": "🍽️",
            "calories": round(food.get("energy") or 0),
            "protein": number(food.get("protein")),
            "carbs": number(food.get("carbohydrates")),
            "fat": number(food.get("fat")),
            "sugar": number(food.get("carbohydrates_sugar")),
            "saturatedFat": number(food.get("fat_saturated")),
            "fiber": number(food.get("fiber")),
            "sodium": number(food.get("sodium")),
            "isVegan": food.get("is_vegan"),
            "isVegetarian": food.get("is_vegetarian"),
            "nutriscore": food.get("nutriscore"),
            "weightUnits": food.get("weight_units") or [],
            "source": "wger",
        }
        for food in data["results"]
    ]


async def client_get_foods(client: httpx.AsyncClient, search: str, page: int) -> dict[str, Any]:
    params = {"limit": 20, "offset": (page - 1) * 20, "name__search": search.strip()}
    try:
        response = await client.get("/ingredientinfo/", params=params)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as exc:
        raise WgerUnavailableError(f"Wger /ingredientinfo/ : {exc!r}") from exc


# ─── Cache MongoDB ───────────────────────────────────────────────────────────


async def load_exercise_catalog(db: AsyncDatabase, projection: dict[str, int] | None = None) -> list[dict[str, Any]]:
    """Catalogue en cache ; s'il est vide, il est récupéré depuis Wger puis enregistré."""
    cached = await db.wgerExercises.find({}, projection or LIST_PROJECTION).to_list()
    if cached:
        return serialize(cached)

    exercises = await fetch_exercises()
    if exercises:
        await db.wgerExercises.bulk_write(
            [ReplaceOne({"sourceId": e["sourceId"]}, e, upsert=True) for e in exercises], ordered=False
        )
    hidden = set((projection or LIST_PROJECTION).keys())
    return [{key: value for key, value in e.items() if key not in hidden and key != "_id"} for e in exercises]


async def get_catalog_metadata(db: AsyncDatabase) -> dict[str, Any]:
    cached = await db.wgerCatalogMetadata.find_one({"key": "catalog"}, {"_id": 0})
    if cached:
        return {"source": "wger-cache", **cached}
    metadata = await fetch_catalog_metadata()
    await db.wgerCatalogMetadata.replace_one(
        {"key": "catalog"}, {"key": "catalog", **metadata, "updatedAt": utcnow()}, upsert=True
    )
    return {"source": "wger", **metadata}
