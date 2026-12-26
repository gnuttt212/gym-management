"""Task nền Celery cho phân công HLV và gửi email xác nhận."""

from app.services import email_service, trainer_service
from app.workers.celery_app import TASK_RETRY_OPTIONS, celery_app

TRAINER_ASSIGN_TASK = 'trainer.assign'
EMAIL_SEND_TASK = 'email.send'


@celery_app.task(name=TRAINER_ASSIGN_TASK, **TASK_RETRY_OPTIONS)
def assign_trainer_task(self, subscription_id: int):
    return trainer_service.assign_trainer(subscription_id)


@celery_app.task(name=EMAIL_SEND_TASK, **TASK_RETRY_OPTIONS)
def send_email_task(
    self,
    notification_id: int,
    user_id: int,
    subscription_id: int,
    invoice_id: int,
):
    is_final_attempt = self.request.retries >= self.max_retries
    return email_service.send_notification_email(
        notification_id,
        user_id,
        subscription_id,
        invoice_id,
        is_final_attempt=is_final_attempt,
    )
