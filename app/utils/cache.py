"""Tiện ích cache JSON dùng Redis cho dữ liệu đọc nhiều, ghi ít."""

from __future__ import annotations

import json
import logging
from typing import Any

import redis

import app.extensions as extensions

logger = logging.getLogger(__name__)

CACHE_PREFIX = 'gym:cache:v1:'
CACHE_TTL_SECONDS = 300

SETTING_MAX_WORKOUT_DAYS_CACHE_KEY = 'settings:max_workout_days'
ACTIVE_PACKAGES_CACHE_KEY = 'packages:active'
ACTIVE_EXERCISES_CACHE_KEY = 'exercises:active'


def _full_key(key: str) -> str:
    return f'{CACHE_PREFIX}{key}'


def get_cached_json(key: str) -> Any | None:
    client = extensions.redis_client
    if client is None:
        return None
    try:
        raw = client.get(_full_key(key))
    except redis.RedisError as exc:
        logger.warning('Không đọc được cache Redis cho khóa %s: %s', key, exc)
        return None
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        logger.warning('Dữ liệu cache Redis không hợp lệ cho khóa %s', key)
        delete_cached_key(key)
        return None


def set_cached_json(
    key: str, value: Any, ttl: int = CACHE_TTL_SECONDS
) -> None:
    client = extensions.redis_client
    if client is None:
        return
    try:
        payload = json.dumps(value, ensure_ascii=False)
        client.setex(_full_key(key), ttl, payload)
    except (redis.RedisError, TypeError, ValueError) as exc:
        logger.warning('Không ghi được cache Redis cho khóa %s: %s', key, exc)


def delete_cached_key(key: str) -> None:
    client = extensions.redis_client
    if client is None:
        return
    try:
        client.delete(_full_key(key))
    except redis.RedisError as exc:
        logger.warning('Không xóa được cache Redis cho khóa %s: %s', key, exc)
