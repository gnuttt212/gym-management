from __future__ import annotations

import os
import sys
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

try:
    import gssapi  # noqa: F401
except OSError:
    sys.modules['gssapi'] = None  # type: ignore[assignment]

os.environ.setdefault('SECRET_KEY', 'test-secret-key')
os.environ.setdefault('DATABASE_URL', 'sqlite:///:memory:')
os.environ.setdefault('TEST_DATABASE_URL', 'sqlite:///:memory:')

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models.package import Invoice, Package, Subscription  # noqa: E402
from app.models.user import Trainer, User, UserRoleEnum  # noqa: E402
from app.models.workout import Exercise, WorkoutDetail, WorkoutPlan  # noqa: E402
from app.services.staff_service import toggle_staff_status  # noqa: E402


class AdminSpecsTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app('testing')
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.client = self.app.test_client()

        self.admin = User.create_staff(
            'Admin Chính',
            'admin@test.local',
            'Pass@123',
            '0900000001',
            'Nam',
            1990,
            UserRoleEnum.ADMIN,
        )
        self.cashier = User.create_staff(
            'Thu Ngân',
            'cashier@test.local',
            'Pass@123',
            '0900000002',
            'Nữ',
            1995,
            UserRoleEnum.CASHIER,
        )
        self.receptionist = User.create_staff(
            'Lễ Tân',
            'recep@test.local',
            'Pass@123',
            '0900000003',
            'Nữ',
            1997,
            UserRoleEnum.RECEPTIONIST,
        )
        self.trainer1 = User.create_staff(
            'HLV Một',
            'pt1@test.local',
            'Pass@123',
            '0900000004',
            'Nam',
            1992,
            UserRoleEnum.TRAINER,
        )
        self.trainer2 = User.create_staff(
            'HLV Hai',
            'pt2@test.local',
            'Pass@123',
            '0900000005',
            'Nữ',
            1993,
            UserRoleEnum.TRAINER,
        )
        Trainer.ensure_profile(
            self.trainer1.id, specialty='Tăng cơ', max_members=1
        )
        Trainer.ensure_profile(
            self.trainer2.id, specialty='Cardio', max_members=5
        )

        self.customer = User.register_customer(
            'Khách A',
            'cust@test.local',
            'Pass@123',
            '0900000010',
            'Nam',
            2000,
        )
        self.member1 = User.register_customer(
            'Hội Viên Một',
            'mem1@test.local',
            'Pass@123',
            '0900000011',
            'Nam',
            1998,
        )
        User.activate_member_role(self.member1.id)
        self.member2 = User.register_customer(
            'Hội Viên Hai',
            'mem2@test.local',
            'Pass@123',
            '0900000012',
            'Nữ',
            1999,
        )
        User.activate_member_role(self.member2.id)

        self.pkg_1m = Package.create_package(
            'Gói 1 tháng', 1, Decimal('500000'), 'Cơ bản'
        )
        self.pkg_3m = Package.create_package(
            'Gói 3 tháng', 3, Decimal('1350000'), 'Tiết kiệm'
        )
        self.exercise = Exercise.create('Squat', 'Legs', 'Gánh tạ')
        db.session.commit()

    def tearDown(self) -> None:
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    def login(self, email: str, password: str = 'Pass@123'):
        return self.client.post(
            '/auth/login',
            data={'email': email, 'password': password},
            follow_redirects=False,
        )

    def logout(self):
        return self.client.post('/auth/logout', follow_redirects=False)

    # ── Spec 6: UC-17 Quản lý tài khoản nhân viên ───────────────
    def test_spec6_staff_create_edit_lock_and_guards(self):
        self.login('admin@test.local')

        # 1. Admin xem trang quản lý nhân viên
        res = self.client.get('/admin/staff')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Admin Chính', res.get_data(as_text=True))
        self.assertNotIn('Khách A', res.get_data(as_text=True))

        # 2. Tạo nhân viên mới (TRAINER) + validation 422
        bad = self.client.post(
            '/admin/staff/create',
            data={
                'full_name': 'HLV Mới',
                'email': 'invalid-email',
                'phone': '0911111111',
                'gender': 'Nam',
                'birth_year': '1995',
                'role': 'TRAINER',
                'password': '123',
                'specialty': 'Yoga',
                'max_members': '10',
            },
            follow_redirects=False,
        )
        self.assertEqual(bad.status_code, 422)
        self.assertIn('HLV Mới', bad.get_data(as_text=True))

        ok = self.client.post(
            '/admin/staff/create',
            data={
                'full_name': 'HLV Ba',
                'email': 'pt3@test.local',
                'phone': '0911111111',
                'gender': 'Nữ',
                'birth_year': '1995',
                'role': 'TRAINER',
                'password': 'Password@1',
                'specialty': 'Yoga',
                'max_members': '8',
            },
            follow_redirects=False,
        )
        self.assertEqual(ok.status_code, 302)
        created = User.get_by_email('pt3@test.local')
        self.assertIsNotNone(created)
        self.assertEqual(created.role, UserRoleEnum.TRAINER)
        trainer_prof = Trainer.get_by_id(created.id)
        self.assertIsNotNone(trainer_prof)
        self.assertEqual(trainer_prof.specialty, 'Yoga')
        self.assertEqual(trainer_prof.max_members, 8)

        # 3. Sửa thông tin nhân viên
        upd = self.client.post(
            f'/admin/staff/{self.receptionist.id}/update',
            data={
                'full_name': 'Lễ Tân Cập Nhật',
                'email': 'recep@test.local',
                'phone': '0988888888',
                'gender': 'Nữ',
                'birth_year': '1997',
                'role': 'CASHIER',
                'status': 'ACTIVE',
            },
            follow_redirects=False,
        )
        self.assertEqual(upd.status_code, 302)
        reloaded = User.get_by_id(self.receptionist.id)
        self.assertEqual(reloaded.full_name, 'Lễ Tân Cập Nhật')
        self.assertEqual(reloaded.role, UserRoleEnum.CASHIER)

        # 4. Không tự khóa mình hoặc hạ quyền Admin cuối
        self_lock = self.client.post(
            f'/admin/staff/{self.admin.id}/toggle-status',
            follow_redirects=False,
        )
        self.assertEqual(self_lock.status_code, 422)
        self.assertEqual(User.get_by_id(self.admin.id).status, 'ACTIVE')

        last_admin_demote = self.client.post(
            f'/admin/staff/{self.admin.id}/update',
            data={
                'full_name': self.admin.full_name,
                'email': self.admin.email,
                'phone': self.admin.phone,
                'gender': self.admin.gender,
                'birth_year': str(self.admin.birth_year),
                'role': 'RECEPTIONIST',
                'status': 'ACTIVE',
            },
            follow_redirects=False,
        )
        self.assertEqual(last_admin_demote.status_code, 422)
        self.assertEqual(User.get_by_id(self.admin.id).role, UserRoleEnum.ADMIN)

        # Tạo Admin thứ 2 -> Admin 1 hạ quyền được Admin 2, nhưng Admin 1 vẫn không thể tự hạ quyền
        self.client.post(
            '/admin/staff/create',
            data={
                'full_name': 'Admin Hai',
                'email': 'admin2@test.local',
                'phone': '0922222222',
                'gender': 'Nam',
                'birth_year': '1991',
                'role': 'ADMIN',
                'password': 'Password@1',
            },
            follow_redirects=False,
        )
        admin2 = User.get_by_email('admin2@test.local')
        self.assertEqual(User.count_active_admins(), 2)
        demote_a2 = self.client.post(
            f'/admin/staff/{admin2.id}/update',
            data={
                'full_name': admin2.full_name,
                'email': admin2.email,
                'phone': admin2.phone,
                'gender': admin2.gender,
                'birth_year': str(admin2.birth_year),
                'role': 'CASHIER',
                'status': 'ACTIVE',
            },
            follow_redirects=False,
        )
        self.assertEqual(demote_a2.status_code, 302)
        self.assertEqual(User.count_active_admins(), 1)

        # 5. Khóa & mở khóa nhân viên khác + kiểm tra đăng nhập bị chặn khi khóa
        lock_res = self.client.post(
            f'/admin/staff/{self.cashier.id}/toggle-status',
            follow_redirects=False,
        )
        self.assertEqual(lock_res.status_code, 302)
        self.assertEqual(User.get_by_id(self.cashier.id).status, 'LOCKED')
        self.logout()

        locked_login = self.login('cashier@test.local')
        self.assertEqual(locked_login.status_code, 200)
        self.assertIn('bị khóa', locked_login.get_data(as_text=True))

        self.login('admin@test.local')
        unlock_res = self.client.post(
            f'/admin/staff/{self.cashier.id}/toggle-status',
            follow_redirects=False,
        )
        self.assertEqual(unlock_res.status_code, 302)
        self.assertEqual(User.get_by_id(self.cashier.id).status, 'ACTIVE')

        # 6. Không cho sửa CUSTOMER qua route staff
        cust_edit = self.client.get(f'/admin/staff?edit={self.customer.id}')
        self.assertEqual(cust_edit.status_code, 404)

        # 7. Khóa tài khoản đang có phiên đăng nhập làm mất hiệu lực phiên kế tiếp
        self.logout()
        self.login('cashier@test.local')
        # Thu ngân vào trang chủ OK trước khi bị khóa
        self.assertEqual(self.client.get('/').status_code, 200)
        # Admin khóa tài khoản Thu ngân
        lock_res = toggle_staff_status(
            actor_id=self.admin.id, target_user_id=self.cashier.id
        )
        self.assertTrue(lock_res.ok)
        # Phiên của Thu ngân bị vô hiệu hóa ở request kế tiếp (redirect login)
        next_req = self.client.get('/', follow_redirects=False)
        self.assertEqual(next_req.status_code, 302)
        self.assertIn('/auth/login', next_req.headers.get('Location', ''))

        # 8. Nhân viên không phải Admin bị 403 khi vào /admin/staff và /admin/assignments
        self.login('pt1@test.local')
        self.assertEqual(self.client.get('/admin/staff').status_code, 403)
        self.assertEqual(self.client.get('/admin/assignments').status_code, 403)

    def test_spec6_role_change_preserves_trainer_history(self):
        today = date.today()
        sub = Subscription.create_subscription(
            user_id=self.member1.id,
            package_id=self.pkg_1m.id,
            start_date=today,
            end_date=today + timedelta(days=30),
            status=Subscription.ACTIVE,
            trainer_id=self.trainer1.id,
        )
        plan = WorkoutPlan.create_plan(self.member1.id, self.trainer1.id)
        WorkoutDetail.bulk_create(
            plan.id,
            [
                {
                    'exercise_id': self.exercise.id,
                    'sets': 3,
                    'reps': 12,
                    'day_of_week': 'MON',
                }
            ],
        )
        db.session.commit()

        self.login('admin@test.local')
        # Chuyển HLV -> Lễ tân: giữ nguyên bảng trainers và FK lịch sử
        res = self.client.post(
            f'/admin/staff/{self.trainer1.id}/update',
            data={
                'full_name': self.trainer1.full_name,
                'email': self.trainer1.email,
                'phone': self.trainer1.phone,
                'gender': self.trainer1.gender,
                'birth_year': str(self.trainer1.birth_year),
                'role': 'RECEPTIONIST',
                'status': 'ACTIVE',
            },
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        self.assertEqual(
            User.get_by_id(self.trainer1.id).role, UserRoleEnum.RECEPTIONIST
        )
        self.assertIsNotNone(Trainer.get_by_id(self.trainer1.id))
        self.assertEqual(
            Subscription.get_by_id(sub.id).trainer_id, self.trainer1.id
        )
        self.assertEqual(
            WorkoutPlan.get_active_by_member(self.member1.id).trainer_id,
            self.trainer1.id,
        )
        active_trainer_ids = [
            t.user_id for t, _ in Trainer.get_all_with_active_counts()
        ]
        self.assertNotIn(self.trainer1.id, active_trainer_ids)

        # Đổi lại thành HLV -> tái sử dụng hồ sơ & xóa chuyên môn nếu để trống
        res_back = self.client.post(
            f'/admin/staff/{self.trainer1.id}/update',
            data={
                'full_name': self.trainer1.full_name,
                'email': self.trainer1.email,
                'phone': self.trainer1.phone,
                'gender': self.trainer1.gender,
                'birth_year': str(self.trainer1.birth_year),
                'role': 'TRAINER',
                'status': 'ACTIVE',
                'specialty': '',
                'max_members': '4',
            },
            follow_redirects=False,
        )
        self.assertEqual(res_back.status_code, 302)
        prof = Trainer.get_by_id(self.trainer1.id)
        self.assertIsNone(prof.specialty)
        self.assertEqual(prof.max_members, 4)

    # ── Spec 7: UC-09 Phân công HLV thủ công ────────────────────
    def test_spec7_manual_trainer_assignment_and_over_capacity_warning(self):
        today = date.today()
        sub_active = Subscription.create_subscription(
            user_id=self.member1.id,
            package_id=self.pkg_1m.id,
            start_date=today - timedelta(days=5),
            end_date=today + timedelta(days=25),
            status=Subscription.ACTIVE,
            trainer_id=self.trainer1.id,
        )
        sub_pending = Subscription.create_subscription(
            user_id=self.member2.id,
            package_id=self.pkg_3m.id,
            start_date=today,
            end_date=today + timedelta(days=90),
            status=Subscription.PENDING_ASSIGNMENT,
            trainer_id=None,
        )
        sub_expired = Subscription.create_subscription(
            user_id=self.customer.id,
            package_id=self.pkg_1m.id,
            start_date=today - timedelta(days=40),
            end_date=today - timedelta(days=10),
            status=Subscription.PENDING_ASSIGNMENT,
            trainer_id=None,
        )
        db.session.commit()

        self.login('admin@test.local')
        page = self.client.get('/admin/assignments')
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertIn('Hội Viên Hai', html)
        self.assertIn('Đầy sức chứa', html)

        # 1. Phân công gói PENDING_ASSIGNMENT cho trainer1 (đã 1/1) -> cho phép + cảnh báo vượt sức chứa
        with self.assertLogs('app.services.trainer_service', level='WARNING'):
            over_res = self.client.post(
                f'/admin/assignments/{sub_pending.id}',
                data={'trainer_id': str(self.trainer1.id)},
                follow_redirects=True,
            )
        self.assertEqual(over_res.status_code, 200)
        over_html = over_res.get_data(as_text=True)
        self.assertIn('vượt sức chứa (2/1 hội viên)', over_html)
        reloaded_pending = Subscription.get_by_id(sub_pending.id)
        self.assertEqual(reloaded_pending.status, Subscription.ACTIVE)
        self.assertEqual(reloaded_pending.trainer_id, self.trainer1.id)

        # 2. Điều chuyển gói ACTIVE sang trainer2
        transfer_res = self.client.post(
            f'/admin/assignments/{sub_active.id}',
            data={'trainer_id': str(self.trainer2.id)},
            follow_redirects=True,
        )
        self.assertEqual(transfer_res.status_code, 200)
        self.assertEqual(
            Subscription.get_by_id(sub_active.id).trainer_id, self.trainer2.id
        )
        self.assertTrue(
            Subscription.is_member_assigned_to_trainer(
                self.member1.id, self.trainer2.id
            )
        )
        self.assertFalse(
            Subscription.is_member_assigned_to_trainer(
                self.member1.id, self.trainer1.id
            )
        )

        # 3. Từ chối phân công cho gói đã hết hạn
        exp_res = self.client.post(
            f'/admin/assignments/{sub_expired.id}',
            data={'trainer_id': str(self.trainer2.id)},
            follow_redirects=False,
        )
        self.assertEqual(exp_res.status_code, 422)
        self.assertIsNone(Subscription.get_by_id(sub_expired.id).trainer_id)

        # 4. Từ chối ID không hợp lệ
        self.assertEqual(
            self.client.post(
                '/admin/assignments/not-an-id',
                data={'trainer_id': str(self.trainer2.id)},
            ).status_code,
            404,
        )

        # 5. Từ chối phân công vào nhân viên không phải HLV (ví dụ Thu ngân)
        bad_trainer = self.client.post(
            f'/admin/assignments/{sub_active.id}',
            data={'trainer_id': str(self.cashier.id)},
            follow_redirects=False,
        )
        self.assertEqual(bad_trainer.status_code, 422)
        self.assertEqual(
            Subscription.get_by_id(sub_active.id).trainer_id, self.trainer2.id
        )

        # 6. Từ chối phân công gói chưa thanh toán (PENDING_PAYMENT)
        sub_unpaid = Subscription.create_subscription(
            user_id=self.customer.id,
            package_id=self.pkg_1m.id,
            start_date=None,
            end_date=None,
            status=Subscription.PENDING_PAYMENT,
            trainer_id=None,
        )
        db.session.commit()
        unpaid_res = self.client.post(
            f'/admin/assignments/{sub_unpaid.id}',
            data={'trainer_id': str(self.trainer2.id)},
            follow_redirects=False,
        )
        self.assertEqual(unpaid_res.status_code, 422)

    # ── Spec 10: UC-15.1, 15.2, 15.3 Báo cáo thống kê ────────────
    def test_spec10_reports_data_empty_year_no_store_and_rbac(self):
        today = date.today()
        report_year = today.year

        # member1 mua tháng 2 và gia hạn tháng 5 (chỉ tính 1 hội viên mới ở tháng 2)
        sub1 = Subscription.create_subscription(
            user_id=self.member1.id,
            package_id=self.pkg_1m.id,
            start_date=today - timedelta(days=5),
            end_date=today + timedelta(days=25),
            status=Subscription.ACTIVE,
            trainer_id=self.trainer1.id,
        )
        inv1 = Invoice.create_invoice(
            user_id=self.member1.id,
            subscription_id=sub1.id,
            amount=Decimal('500000'),
            payment_method='CASH',
            payment_status='PAID',
            transaction_ref='REF-RPT-1',
            gateway_response=None,
        )
        inv1.created_at = datetime(report_year, 2, 10, 10, 0)

        sub1_renew = Subscription.create_subscription(
            user_id=self.member1.id,
            package_id=self.pkg_3m.id,
            start_date=today + timedelta(days=26),
            end_date=today + timedelta(days=116),
            status=Subscription.ACTIVE,
            trainer_id=self.trainer1.id,
        )
        inv1_renew = Invoice.create_invoice(
            user_id=self.member1.id,
            subscription_id=sub1_renew.id,
            amount=Decimal('1350000'),
            payment_method='ONLINE',
            payment_status='PAID',
            transaction_ref='REF-RPT-2',
            gateway_response=None,
        )
        inv1_renew.created_at = datetime(report_year, 5, 15, 14, 0)

        # member2 mua tháng 5 (PENDING_ASSIGNMENT, vẫn còn hạn)
        sub2 = Subscription.create_subscription(
            user_id=self.member2.id,
            package_id=self.pkg_1m.id,
            start_date=today,
            end_date=today + timedelta(days=30),
            status=Subscription.PENDING_ASSIGNMENT,
            trainer_id=None,
        )
        inv2 = Invoice.create_invoice(
            user_id=self.member2.id,
            subscription_id=sub2.id,
            amount=Decimal('500000'),
            payment_method='CASH',
            payment_status='PAID',
            transaction_ref='REF-RPT-3',
            gateway_response=None,
        )
        inv2.created_at = datetime(report_year, 5, 20, 9, 0)

        # Giao dịch chưa thanh toán không được tính vào doanh thu / hội viên mới
        sub_unpaid = Subscription.create_subscription(
            user_id=self.customer.id,
            package_id=self.pkg_3m.id,
            start_date=None,
            end_date=None,
            status=Subscription.PENDING_PAYMENT,
            trainer_id=None,
        )
        inv_unpaid = Invoice.create_invoice(
            user_id=self.customer.id,
            subscription_id=sub_unpaid.id,
            amount=Decimal('1350000'),
            payment_method='CASH',
            payment_status='PENDING',
            transaction_ref='REF-RPT-PENDING',
            gateway_response=None,
        )
        inv_unpaid.created_at = datetime(report_year, 5, 21, 9, 0)
        db.session.commit()

        # 1. Chưa đăng nhập gọi API -> 401 JSON + no-store
        unauth = self.client.get(f'/api/reports/revenue?year={report_year}')
        self.assertEqual(unauth.status_code, 401)
        self.assertIn('no-store', unauth.headers.get('Cache-Control', ''))
        self.assertIn('error', unauth.get_json())

        # 2. Thu ngân bị 403 trên cả HTML và API (BR-10) + API có no-store
        self.login('cashier@test.local')
        for url in ('/admin/reports', '/admin/reports/revenue'):
            res_html = self.client.get(url)
            self.assertEqual(res_html.status_code, 403)
        for api_url in (
            f'/api/reports/revenue?year={report_year}',
            f'/api/reports/overview?year={report_year}',
            f'/api/reports/new-members?year={report_year}',
            '/api/reports/active-members',
        ):
            res_api = self.client.get(api_url)
            self.assertEqual(res_api.status_code, 403)
            self.assertIn('no-store', res_api.headers.get('Cache-Control', ''))
            self.assertIn('error', res_api.get_json())
        self.logout()

        # 3. Admin xem trang HTML 3 báo cáo và trang doanh thu
        self.login('admin@test.local')
        rpt_page = self.client.get('/admin/reports')
        self.assertEqual(rpt_page.status_code, 200)
        rpt_html = rpt_page.get_data(as_text=True)
        self.assertIn('UC-15.1', rpt_html)
        self.assertIn('UC-15.2', rpt_html)
        self.assertIn('UC-15.3', rpt_html)
        self.assertIn('reports.js', rpt_html)

        rev_page = self.client.get('/admin/reports/revenue')
        self.assertEqual(rev_page.status_code, 200)
        self.assertIn('revenue_report.js', rev_page.get_data(as_text=True))

        # 4. Kiểm tra JSON API năm có dữ liệu + no-store
        ov_res = self.client.get(f'/api/reports/overview?year={report_year}')
        self.assertEqual(ov_res.status_code, 200)
        self.assertIn('no-store', ov_res.headers.get('Cache-Control', ''))
        ov = ov_res.get_json()
        self.assertEqual(ov['year'], report_year)
        self.assertEqual(len(ov['monthlyRevenue']), 12)
        self.assertEqual(ov['monthlyRevenue'][1], 500000)  # Tháng 2
        self.assertEqual(ov['monthlyRevenue'][4], 1850000)  # Tháng 5
        self.assertEqual(ov['totalRevenue'], 2350000)
        self.assertFalse(ov['isRevenueEmpty'])
        self.assertEqual(len(ov['newMembersByMonth']), 12)
        self.assertEqual(ov['newMembersByMonth'][1], 1)  # Tháng 2: member1
        self.assertEqual(ov['newMembersByMonth'][4], 1)  # Tháng 5: member2
        self.assertEqual(ov['totalNewMembers'], 2)
        self.assertEqual(ov['activeMembers'], 2)
        self.assertEqual(ov['activeByStatus']['active'], 1)
        self.assertEqual(ov['activeByStatus']['pendingAssignment'], 1)
        self.assertEqual(ov['pendingAssignments'], 1)

        rev_res = self.client.get(f'/api/reports/revenue?year={report_year}')
        self.assertEqual(rev_res.status_code, 200)
        self.assertIn('no-store', rev_res.headers.get('Cache-Control', ''))
        rev = rev_res.get_json()
        self.assertEqual(rev['monthlyData'], ov['monthlyRevenue'])
        self.assertEqual(rev['totalYear'], 2350000)
        self.assertFalse(rev['isEmpty'])

        new_mem_res = self.client.get(
            f'/api/reports/new-members?year={report_year}'
        )
        self.assertEqual(new_mem_res.status_code, 200)
        self.assertIn('no-store', new_mem_res.headers.get('Cache-Control', ''))
        self.assertEqual(
            new_mem_res.get_json()['monthlyData'], ov['newMembersByMonth']
        )

        act_mem_res = self.client.get('/api/reports/active-members')
        self.assertEqual(act_mem_res.status_code, 200)
        self.assertIn('no-store', act_mem_res.headers.get('Cache-Control', ''))
        self.assertEqual(act_mem_res.get_json()['activeMembers'], 2)

        # 5. Năm rỗng vẫn đủ 12 tháng giá trị 0
        empty_ov_res = self.client.get('/api/reports/overview?year=2020')
        self.assertEqual(empty_ov_res.status_code, 200)
        self.assertIn('no-store', empty_ov_res.headers.get('Cache-Control', ''))
        empty_ov = empty_ov_res.get_json()
        self.assertEqual(empty_ov['monthlyRevenue'], [0] * 12)
        self.assertEqual(empty_ov['newMembersByMonth'], [0] * 12)
        self.assertEqual(empty_ov['totalRevenue'], 0)
        self.assertEqual(empty_ov['totalNewMembers'], 0)
        self.assertTrue(empty_ov['isRevenueEmpty'])
        self.assertTrue(empty_ov['isNewMembersEmpty'])

        empty_rev_res = self.client.get('/api/reports/revenue?year=2020')
        self.assertEqual(empty_rev_res.status_code, 200)
        self.assertEqual(empty_rev_res.get_json()['monthlyData'], [0] * 12)
        self.assertTrue(empty_rev_res.get_json()['isEmpty'])

        # 6. Năm không hợp lệ -> 400 + no-store
        bad_year = self.client.get('/api/reports/revenue?year=invalid')
        self.assertEqual(bad_year.status_code, 400)
        self.assertIn('no-store', bad_year.headers.get('Cache-Control', ''))
        self.assertIn('error', bad_year.get_json())

    # ── Kiểm tra bất biến kiến trúc (ARCHITECTURE.md) ───────────
    def test_architecture_invariants_no_orm_in_controllers_or_services(self):
        root = Path(__file__).resolve().parent.parent
        checked_files = [
            root / 'app' / 'controllers' / 'admin_bp.py',
            root / 'app' / 'controllers' / 'report_bp.py',
            root / 'app' / 'services' / 'staff_service.py',
            root / 'app' / 'services' / 'trainer_service.py',
            root / 'app' / 'services' / 'report_service.py',
        ]
        for path in checked_files:
            content = path.read_text(encoding='utf-8')
            self.assertNotIn('db.session.', content, str(path))
            self.assertNotIn('from sqlalchemy import select', content, str(path))

        for js_name in ('reports.js', 'revenue_report.js', 'assignments.js'):
            js_text = (root / 'app' / 'static' / 'js' / js_name).read_text(
                encoding='utf-8'
            )
            self.assertNotIn('innerHTML', js_text, js_name)


if __name__ == '__main__':
    unittest.main()
