from __future__ import annotations

import unittest
from datetime import date, timedelta
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

from app import create_app
from app.extensions import db
from app.models.job_queue import JobQueue
from app.models.notification import Notification
from app.models.package import Invoice, Package, Subscription
from app.models.setting import MAX_WORKOUT_DAYS_KEY, Setting
from app.models.user import Trainer, User, UserRoleEnum
from app.models.workout import Exercise, WorkoutDetail, WorkoutPlan
from app.services.async_tasks import process_pending_jobs
from app.services.payment_service import sign_payment_payload
from seeds.seed import seed_all


class GymUseCasesTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app('testing')
        self.app.config['AUTO_PROCESS_JOBS'] = True
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.client = self.app.test_client()

        # Seed base fixtures
        self.admin = User.create_staff(
            'Admin', 'admin@test.local', 'Pass@123', '0900000001', 'Nam', 1990, UserRoleEnum.ADMIN
        )
        self.receptionist = User.create_staff(
            'Lễ tân', 'recep@test.local', 'Pass@123', '0900000002', 'Nữ', 1997, UserRoleEnum.RECEPTIONIST
        )
        self.cashier = User.create_staff(
            'Thu ngân', 'cash@test.local', 'Pass@123', '0900000003', 'Nữ', 1996, UserRoleEnum.CASHIER
        )
        self.trainer1 = User.create_staff(
            'HLV Một', 'pt1@test.local', 'Pass@123', '0900000004', 'Nam', 1993, UserRoleEnum.TRAINER
        )
        self.trainer2 = User.create_staff(
            'HLV Hai', 'pt2@test.local', 'Pass@123', '0900000005', 'Nam', 1994, UserRoleEnum.TRAINER
        )
        Trainer.ensure_profile(self.trainer1.id, specialty='Tăng cơ', max_members=2)
        Trainer.ensure_profile(self.trainer2.id, specialty='Giảm mỡ', max_members=2)

        self.customer = User.register_customer(
            'Khách A', 'cust@test.local', 'Pass@123', '0900000010', 'Nam', 2000
        )
        self.pkg_1m = Package.create_package('Gói 1 tháng', 1, Decimal('500000.00'), 'Cơ bản')
        self.pkg_3m = Package.create_package('Gói 3 tháng', 3, Decimal('1350000.00'), 'Tiết kiệm')
        self.ex_squat = Exercise.create('Squat', 'Chân', 'Gánh tạ')
        self.ex_bench = Exercise.create('Bench Press', 'Ngực', 'Đẩy ngực')
        Setting.set_value(MAX_WORKOUT_DAYS_KEY, 2, 'Test max 2 days')
        db.session.commit()

    def tearDown(self) -> None:
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def login(self, email: str, password: str = 'Pass@123'):
        return self.client.post(
            '/auth/login',
            data={'email': email, 'password': password},
            follow_redirects=False,
        )

    def logout(self):
        return self.client.post('/auth/logout', follow_redirects=False)

    def test_uc01_uc02_register_login_and_locked_account(self):
        # UC-01 self registration
        res = self.client.post(
            '/auth/register',
            data={
                'full_name': 'Nguyễn Mới',
                'email': 'new@test.local',
                'phone': '0912345678',
                'gender': 'Nam',
                'birth_year': '1999',
                'password': 'Password@1',
                'confirm_password': 'Password@1',
            },
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        new_user = User.get_by_email('new@test.local')
        self.assertIsNotNone(new_user)
        self.assertEqual(new_user.role, UserRoleEnum.CUSTOMER)

        # UC-02 login success
        res = self.login('new@test.local', 'Password@1')
        self.assertEqual(res.status_code, 302)
        home = self.client.get('/')
        self.assertEqual(home.status_code, 200)
        self.logout()

        # BR-11 locked account cannot login
        new_user.status = 'LOCKED'
        db.session.commit()
        res = self.login('new@test.local', 'Password@1')
        self.assertEqual(res.status_code, 200)
        self.assertIn('không chính xác'.encode('utf-8'), res.data)

    def test_uc03_uc04_uc08_uc16_online_checkout_renewal_and_failed_payment(self):
        self.login('cust@test.local')

        # Step 1: Checkout -> redirect to mock payment gateway
        res = self.client.post(
            '/packages/checkout',
            data={'package_id': str(self.pkg_1m.id)},
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        parsed = urlparse(res.headers['Location'])
        qs = parse_qs(parsed.query)
        ref = qs['ref'][0]
        amount_str = str(Decimal(str(self.pkg_1m.price)).quantize(Decimal('0.01')))

        # Failed payment must not create subscription or invoice (BR-03)
        fail_sig = sign_payment_payload(
            self.customer.id, self.pkg_1m.id, amount_str, ref, 'FAILED'
        )
        fail_res = self.client.post(
            '/packages/payment/callback',
            data={
                'package_id': str(self.pkg_1m.id),
                'amount': amount_str,
                'transaction_ref': ref,
                'status': 'FAILED',
                'signature': fail_sig,
            },
        )
        self.assertEqual(fail_res.status_code, 200)
        self.assertEqual(len(Invoice.get_by_member(self.customer.id)), 0)

        # Success payment -> activates MEMBER, creates Subscription + Invoice + auto-assigns trainer (UC-08) + sends email (UC-16)
        ok_sig = sign_payment_payload(
            self.customer.id, self.pkg_1m.id, amount_str, ref, 'SUCCESS'
        )
        ok_res = self.client.post(
            '/packages/payment/callback',
            data={
                'package_id': str(self.pkg_1m.id),
                'amount': amount_str,
                'transaction_ref': ref,
                'status': 'SUCCESS',
                'signature': ok_sig,
            },
        )
        self.assertEqual(ok_res.status_code, 200)
        db.session.expire_all()
        cust = User.get_by_id(self.customer.id)
        self.assertEqual(cust.role, UserRoleEnum.MEMBER)

        sub1 = Subscription.get_latest_valid_by_member(cust.id)
        self.assertIsNotNone(sub1)
        self.assertEqual(sub1.status, 'ACTIVE')
        self.assertIsNotNone(sub1.trainer_id)
        first_trainer_id = sub1.trainer_id
        first_end_date = sub1.end_date

        # Idempotency: replaying same transaction_ref must not create a second invoice
        replay = self.client.post(
            '/packages/payment/callback',
            data={
                'package_id': str(self.pkg_1m.id),
                'amount': amount_str,
                'transaction_ref': ref,
                'status': 'SUCCESS',
                'signature': ok_sig,
            },
            follow_redirects=False,
        )
        self.assertEqual(replay.status_code, 302)
        self.assertEqual(len(Invoice.get_by_member(cust.id)), 1)

        # Notification sent (simulated in TestingConfig)
        notifs = Notification.get_by_user(cust.id, channel='EMAIL')
        self.assertEqual(len(notifs), 1)
        self.assertEqual(notifs[0].status, 'SENT')

        # UC-04 renewal while active -> stacks duration (BR-04) & preserves trainer
        ref2 = 'ONL-RENEW-001'
        amount2 = str(Decimal(str(self.pkg_3m.price)).quantize(Decimal('0.01')))
        sig2 = sign_payment_payload(
            cust.id, self.pkg_3m.id, amount2, ref2, 'SUCCESS'
        )
        renew_res = self.client.post(
            '/packages/payment/callback',
            data={
                'package_id': str(self.pkg_3m.id),
                'amount': amount2,
                'transaction_ref': ref2,
                'status': 'SUCCESS',
                'signature': sig2,
            },
        )
        self.assertEqual(renew_res.status_code, 200)
        sub2 = Subscription.get_latest_valid_by_member(cust.id)
        self.assertEqual(sub2.trainer_id, first_trainer_id)
        self.assertEqual(sub2.start_date, first_end_date + timedelta(days=1))
        self.assertEqual(len(Invoice.get_by_member(cust.id)), 2)

    def test_uc08_no_available_trainer_keeps_pending_assignment_for_uc09(self):
        # Fill both trainers to max_members=2
        for i in range(4):
            u = User.register_customer(
                f'HV {i}', f'hv{i}@test.local', 'Pass@123', '0901111111', 'Nam', 2000
            )
            t_id = self.trainer1.id if i < 2 else self.trainer2.id
            Subscription.create_subscription(
                u.id, self.pkg_1m.id, date.today(), date.today() + timedelta(days=30), 'ACTIVE', t_id
            )
        db.session.commit()

        self.app.config['AUTO_PROCESS_JOBS'] = False
        sub = Subscription.create_subscription(
            self.customer.id,
            self.pkg_1m.id,
            date.today(),
            date.today() + timedelta(days=30),
            'PENDING_ASSIGNMENT',
            None,
        )
        job = JobQueue.enqueue('trainer.assign', {'subscription_id': sub.id})
        db.session.commit()

        stats = process_pending_jobs(limit=10)
        self.assertEqual(stats['processed'], 1)
        db.session.expire_all()
        sub_after = Subscription.get_by_id(sub.id)
        job_after = db.session.get(JobQueue, job.id)
        self.assertEqual(sub_after.status, 'PENDING_ASSIGNMENT')
        self.assertIsNone(sub_after.trainer_id)
        self.assertEqual(job_after.status, 'DONE')

        # Admin manually assigns trainer via UC-09
        self.login('admin@test.local')
        res = self.client.post(
            f'/admin/assignments/{sub.id}',
            data={'trainer_id': str(self.trainer2.id)},
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        db.session.expire_all()
        sub_manual = Subscription.get_by_id(sub.id)
        self.assertEqual(sub_manual.status, 'ACTIVE')
        self.assertEqual(sub_manual.trainer_id, self.trainer2.id)

    def test_uc01_counter_uc05_uc06_uc07_counter_workflow(self):
        # Receptionist creates customer (UC-01 counter)
        self.login('recep@test.local')
        res = self.client.post(
            '/counter/customers/register',
            data={
                'full_name': 'Khách Tại Quầy',
                'email': 'walkin@test.local',
                'phone': '0988777666',
                'gender': 'Nữ',
                'birth_year': '1998',
            },
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        walkin = User.get_by_email('walkin@test.local')
        self.assertIsNotNone(walkin)

        # Receptionist creates PENDING_PAYMENT request (UC-05)
        res = self.client.post(
            '/counter/subscriptions/create',
            data={'user_id': str(walkin.id), 'package_id': str(self.pkg_1m.id)},
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        pending = Subscription.query.filter_by(user_id=walkin.id).first()
        self.assertEqual(pending.status, 'PENDING_PAYMENT')

        # Receptionist forbidden from cashier confirm payment & admin reports
        self.assertEqual(self.client.get('/counter/payments').status_code, 403)
        self.assertEqual(self.client.get('/admin/reports').status_code, 403)
        self.logout()

        # Cashier confirms CASH payment (UC-06)
        self.login('cash@test.local')
        res = self.client.post(
            f'/counter/payments/{pending.id}/confirm',
            data={'payment_method': 'CASH'},
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        db.session.expire_all()
        walkin_after = User.get_by_id(walkin.id)
        self.assertEqual(walkin_after.role, UserRoleEnum.MEMBER)

        # Cashier searches invoice (UC-07)
        inv_res = self.client.get('/counter/invoices?q=walkin@test.local')
        self.assertEqual(inv_res.status_code, 200)
        self.assertIn('Khách Tại Quầy'.encode('utf-8'), inv_res.data)

        # BR-10: Cashier CANNOT access admin statistical reports
        self.assertEqual(self.client.get('/api/reports/revenue').status_code, 403)
        self.assertEqual(self.client.get('/admin/reports/revenue').status_code, 403)

    def test_uc10_uc11_workout_plan_and_br06_br07_br08(self):
        Subscription.create_subscription(
            self.customer.id,
            self.pkg_1m.id,
            date.today(),
            date.today() + timedelta(days=30),
            'ACTIVE',
            self.trainer1.id,
        )
        self.customer.role = UserRoleEnum.MEMBER
        db.session.commit()

        # Trainer2 cannot create plan for Trainer1's member (BR-06)
        self.login('pt2@test.local')
        res = self.client.get(f'/workout-plans/create?member_id={self.customer.id}')
        self.assertEqual(res.status_code, 403)
        self.logout()

        # Trainer1 exceeds MAX_WORKOUT_DAYS=2 (BR-07) -> 400
        self.login('pt1@test.local')
        res = self.client.post(
            '/workout-plans/save',
            data={
                'member_id': str(self.customer.id),
                'day_of_week[]': ['MON', 'WED', 'FRI'],
                'exercise_id[]': [str(self.ex_squat.id), str(self.ex_bench.id), str(self.ex_squat.id)],
                'sets[]': ['3', '3', '3'],
                'reps[]': ['10', '10', '10'],
            },
        )
        self.assertEqual(res.status_code, 400)

        # Duplicate exercise on same day (BR-08) -> 400
        res = self.client.post(
            '/workout-plans/save',
            data={
                'member_id': str(self.customer.id),
                'day_of_week[]': ['MON', 'MON'],
                'exercise_id[]': [str(self.ex_squat.id), str(self.ex_squat.id)],
                'sets[]': ['3', '4'],
                'reps[]': ['10', '8'],
            },
        )
        self.assertEqual(res.status_code, 400)

        # Valid save (first plan)
        res = self.client.post(
            '/workout-plans/save',
            data={
                'member_id': str(self.customer.id),
                'day_of_week[]': ['MON', 'WED'],
                'exercise_id[]': [str(self.ex_squat.id), str(self.ex_bench.id)],
                'sets[]': ['4', '3'],
                'reps[]': ['10', '12'],
            },
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        plan1 = WorkoutPlan.get_active_by_member(self.customer.id)
        self.assertIsNotNone(plan1)

        # Second save archives first plan (BR-06)
        res = self.client.post(
            '/workout-plans/save',
            data={
                'member_id': str(self.customer.id),
                'day_of_week[]': ['MON'],
                'exercise_id[]': [str(self.ex_bench.id)],
                'sets[]': ['5'],
                'reps[]': ['5'],
            },
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        self.assertEqual(len(WorkoutPlan.get_history_by_member(self.customer.id)), 1)
        self.logout()

        # UC-11 Member views own workout plan
        self.login('cust@test.local')
        res = self.client.get('/member/workout-plan')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Bench Press'.encode('utf-8'), res.data)

    def test_uc12_uc13_uc14_uc15_uc17_admin_management_and_reports(self):
        self.login('admin@test.local')

        # UC-12 update package price does not change existing paid invoice (BR-09)
        sub = Subscription.create_subscription(
            self.customer.id,
            self.pkg_1m.id,
            date.today(),
            date.today() + timedelta(days=30),
            'ACTIVE',
            self.trainer1.id,
        )
        inv = Invoice.create_invoice(
            self.customer.id, sub.id, self.pkg_1m.price, 'CASH', 'PAID', 'ADM-TEST-1', None
        )
        db.session.commit()

        res = self.client.post(
            '/admin/packages/save',
            data={
                'id': str(self.pkg_1m.id),
                'name': 'Gói 1 tháng VIP',
                'duration_months': '1',
                'price': '700000',
                'description': 'Giá mới',
                'is_active': 'on',
            },
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        db.session.expire_all()
        self.assertEqual(Decimal(str(Invoice.get_by_member(self.customer.id)[0].amount)), Decimal('500000.00'))

        # UC-13 exercises API, hard delete unused, soft deactivate used (BR-09)
        res = self.client.post(
            '/admin/exercises/save',
            data={'name': 'Burpee', 'muscle_group': 'Cardio', 'description': 'Toàn thân'},
            follow_redirects=False,
        )
        self.assertEqual(res.status_code, 302)
        api_res = self.client.get('/api/admin/exercises')
        self.assertEqual(api_res.status_code, 200)
        ex_list = api_res.get_json()['exercises']
        burpee = next(e for e in ex_list if e['name'] == 'Burpee')

        # Duplicate name returns 400
        dup = self.client.post(
            '/admin/exercises/save',
            data={'name': 'burpee', 'muscle_group': 'Cardio'},
        )
        self.assertEqual(dup.status_code, 400)

        # Delete unused Burpee -> hard delete
        self.client.post(f"/admin/exercises/{burpee['id']}/delete", follow_redirects=False)
        self.assertFalse(Exercise.exists_by_name('Burpee'))

        # Use Squat in a workout plan -> delete becomes soft deactivate
        plan = WorkoutPlan.create_plan(self.customer.id, self.trainer1.id)
        WorkoutDetail.bulk_create(
            plan.id, [{'day_of_week': 'MON', 'exercise_id': self.ex_squat.id, 'sets': 3, 'reps': 10}]
        )
        db.session.commit()
        self.client.post(f'/admin/exercises/{self.ex_squat.id}/delete', follow_redirects=False)
        db.session.expire_all()
        squat = Exercise.get_by_id(self.ex_squat.id)
        self.assertIsNotNone(squat)
        self.assertFalse(squat.is_active)

        # UC-14 update max workout days
        self.client.post('/admin/settings/save', data={'max_workout_days': '6'}, follow_redirects=False)
        self.assertEqual(Setting.get_max_workout_days(), 6)

        # UC-15 / 15.1 / 15.2 / 15.3 APIs
        year = date.today().year
        rev_json = self.client.get(f'/api/reports/revenue?year={year}').get_json()
        self.assertEqual(rev_json['totalYear'], 500000.0)
        self.assertEqual(len(rev_json['monthlyData']), 12)
        self.assertFalse(rev_json['isEmpty'])

        ov_json = self.client.get(f'/api/reports/overview?year={year}').get_json()
        self.assertEqual(ov_json['activeMembers'], 1)
        self.assertEqual(ov_json['totalNewMembers'], 1)
        self.assertEqual(ov_json['totalRevenue'], 500000.0)

        # UC-17 create & update staff
        self.client.post(
            '/admin/staff/create',
            data={
                'full_name': 'HLV Ba',
                'email': 'pt3@test.local',
                'password': 'Password@1',
                'phone': '0911222333',
                'gender': 'Nam',
                'birth_year': '1995',
                'role': 'TRAINER',
                'specialty': 'Yoga',
                'max_members': '10',
            },
            follow_redirects=False,
        )
        pt3 = User.get_by_email('pt3@test.local')
        self.assertIsNotNone(pt3)
        self.assertIsNotNone(Trainer.get_by_id(pt3.id))

        self.client.post(
            f'/admin/staff/{pt3.id}/update',
            data={'role': 'CASHIER', 'status': 'LOCKED'},
            follow_redirects=False,
        )
        db.session.expire_all()
        pt3_after = User.get_by_id(pt3.id)
        self.assertEqual(pt3_after.role, UserRoleEnum.CASHIER)
        self.assertEqual(pt3_after.status, 'LOCKED')

    def test_seed_is_idempotent(self):
        seed_all()
        user_count_1 = User.query.count()
        pkg_count_1 = Package.query.count()
        ex_count_1 = Exercise.query.count()

        seed_all()
        self.assertEqual(User.query.count(), user_count_1)
        self.assertEqual(Package.query.count(), pkg_count_1)
        self.assertEqual(Exercise.query.count(), ex_count_1)


if __name__ == '__main__':
    unittest.main()
