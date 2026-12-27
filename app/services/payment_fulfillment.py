from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from app.models.package import ACTIVE, PENDING_ASSIGNMENT


def compute_renewal_window(existing_valid, package, today: date):
    """Tính khoảng ngày học và trạng thái cho giao dịch gia hạn/mua gói."""
    if existing_valid is not None:
        start_date = existing_valid.end_date + timedelta(days=1)
        end_date = existing_valid.end_date + relativedelta(
            months=package.duration_months
        )
        trainer_id = existing_valid.trainer_id
    else:
        start_date = today
        end_date = today + relativedelta(months=package.duration_months)
        trainer_id = None
    status = ACTIVE if trainer_id is not None else PENDING_ASSIGNMENT
    return start_date, end_date, trainer_id, status


def build_payment_message(
    is_renewal: bool,
    package,
    amount,
    end_date: date,
    transaction_ref: str,
) -> tuple[str, str]:
    """Tạo tiêu đề và nội dung thông báo thanh toán thành công."""
    if is_renewal:
        title = "Gia hạn gói tập thành công"
        content = (
            f"Bạn đã gia hạn thành công gói {package.name} "
            f"với số tiền {amount} VND. "
            f"Thời hạn mới đến {end_date:%d/%m/%Y}. "
            f"Mã giao dịch: {transaction_ref}."
        )
        return title, content
    title = "Thanh toán gói tập thành công"
    content = (
        f"Bạn đã thanh toán thành công gói {package.name} "
        f"với số tiền {amount} VND. "
        f"Mã giao dịch: {transaction_ref}."
    )
    return title, content
