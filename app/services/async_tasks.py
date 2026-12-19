from __future__ import annotations

from flask import current_app

from app.extensions import db
from app.models.job_queue import JobQueue
from app.services.email_service import send_notification_email
from app.services.trainer_service import auto_assign_trainer

JOB_TRAINER_ASSIGN = 'trainer.assign'
JOB_EMAIL_CONFIRMATION = 'email.send_confirmation'


def process_single_job(job: JobQueue) -> tuple[bool, str | None]:
    """Xử lý 1 job đã được claim."""
    payload = job.payload or {}
    try:
        if job.job_type == JOB_TRAINER_ASSIGN:
            subscription_id = payload.get('subscription_id')
            if not subscription_id:
                raise ValueError('Thiếu subscription_id trong job payload.')
            # Theo UC-08: nếu hết HLV khả dụng vẫn đóng job DONE và giữ PENDING_ASSIGNMENT
            auto_assign_trainer(int(subscription_id))
            JobQueue.mark_done(job.id)
            db.session.commit()
            return True, None

        if job.job_type == JOB_EMAIL_CONFIRMATION:
            notification_id = payload.get('notification_id')
            if not notification_id:
                raise ValueError('Thiếu notification_id trong job payload.')
            ok, err = send_notification_email(int(notification_id))
            if ok:
                JobQueue.mark_done(job.id)
                db.session.commit()
                return True, None
            JobQueue.mark_failed(job.id, err or 'Lỗi gửi email không xác định.')
            db.session.commit()
            return False, err

        JobQueue.mark_failed(job.id, f'Loại job không hỗ trợ: {job.job_type}')
        db.session.commit()
        return False, f'Unsupported job_type: {job.job_type}'
    except Exception as exc:
        db.session.rollback()
        err = str(exc)
        current_app.logger.exception('Lỗi xử lý job #%s (%s)', job.id, job.job_type)
        try:
            JobQueue.mark_failed(job.id, err)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return False, err


def process_pending_jobs(
    limit: int = 20, job_type: str | None = None
) -> dict[str, int]:
    """Tiêu thụ tối đa `limit` job PENDING trong bảng job_queue."""
    stats = {'processed': 0, 'succeeded': 0, 'failed': 0}
    for _ in range(limit):
        job = JobQueue.claim_next(job_type=job_type)
        if job is None:
            db.session.rollback()
            break
        db.session.commit()
        stats['processed'] += 1
        ok, _ = process_single_job(job)
        if ok:
            stats['succeeded'] += 1
        else:
            stats['failed'] += 1
    return stats


def dispatch_pending_jobs_safe(limit: int = 10) -> None:
    """Best-effort dispatch sau khi thanh toán commit.

    Lỗi khi chạy nền không bao giờ làm hỏng phản hồi HTTP hay hủy gói tập/hóa đơn.
    Trong production có thể tắt AUTO_PROCESS_JOBS để chạy worker CLI riêng.
    """
    if not current_app.config.get('AUTO_PROCESS_JOBS', True):
        return
    try:
        process_pending_jobs(limit=limit)
    except Exception:
        db.session.rollback()
        current_app.logger.exception('Không thể tự động chạy hàng đợi job.')


def retry_failed_email_notification(notification_id: int) -> tuple[bool, str]:
    """Đưa email FAILED vào hàng đợi để gửi lại ngay."""
    from app.models.notification import Notification

    notif = db.session.get(Notification, notification_id)
    if notif is None or notif.channel != 'EMAIL':
        return False, 'Không tìm thấy email cần gửi lại.'
    if notif.status == 'SENT':
        return True, 'Email đã được gửi thành công trước đó.'

    notif.status = 'PENDING'
    notif.error_message = None
    db.session.flush()
    ok, err = send_notification_email(notif.id)
    db.session.commit()
    if ok:
        return True, 'Đã gửi lại email thành công.'
    return False, f'Gửi lại email thất bại: {err}'
