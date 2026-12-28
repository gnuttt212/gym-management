from __future__ import annotations

import os

from celery import Celery, Task
from dotenv import load_dotenv

from app.utils.redis_url import resolve_celery_broker_url

load_dotenv()

TASK_RETRY_OPTIONS = {
    'bind': True,
    'autoretry_for': (Exception,),
    'max_retries': 2,
    'retry_backoff': 30,
    'retry_jitter': False,
}

_flask_app = None


def _sync_broker_env(url: str) -> None:
    # Celery 5.5.3 ưu tiên giá trị thô của env CELERY_BROKER_URL hơn conf,
    # nên env phải luôn khớp URL hiệu lực thì conf.broker_url mới cập nhật đúng.
    if os.environ.get('CELERY_BROKER_URL') != url:
        os.environ['CELERY_BROKER_URL'] = url


def _broker_url_from_env() -> str:
    url = resolve_celery_broker_url(
        os.environ.get('CELERY_BROKER_URL', ''),
        os.environ.get('REDIS_URL', ''),
        os.environ.get('REDIS_HOST', 'localhost'),
        os.environ.get('REDIS_PORT', '6379'),
    )
    _sync_broker_env(url)
    return url


def get_flask_app():
    global _flask_app
    if _flask_app is None:
        from app import create_app

        _flask_app = create_app()
    return _flask_app


class FlaskTask(Task):
    def __call__(self, *args, **kwargs):
        with get_flask_app().app_context():
            return self.run(*args, **kwargs)


celery_app = Celery(
    'gym_management',
    include=['app.workers.tasks'],
    task_cls=FlaskTask,
)
celery_app.conf.update(
    broker_url=_broker_url_from_env(),
    task_always_eager=False,
    task_eager_propagates=False,
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],
    timezone='UTC',
    enable_utc=True,
)


def init_celery(app):
    global _flask_app
    _flask_app = app
    broker_url = app.config['CELERY_BROKER_URL']
    _sync_broker_env(broker_url)
    celery_app.conf.update(
        broker_url=broker_url,
        task_always_eager=app.config['CELERY_TASK_ALWAYS_EAGER'],
        task_eager_propagates=app.config['CELERY_TASK_EAGER_PROPAGATES'],
    )
    return celery_app
