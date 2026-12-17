from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from core.models import (
    Complaint,
    ComplaintResponse,
    ComplaintStatusHistory,
    Complaint_category,
    Department,
    Notification,
    User,
)


class AdminControlViewsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin_user = User.objects.create_user(
            username='panel-admin',
            email='admin@example.test',
            password='test-password-123',
            role='admin',
            is_staff=True,
        )
        cls.student = User.objects.create_user(
            username='panel-student',
            email='student@example.test',
            password='test-password-123',
        )
        cls.department = Department.objects.create(name='Facilities')
        cls.category = Complaint_category.objects.create(name='Utilities')
        cls.complaint = Complaint.objects.create(
            user=cls.student,
            category=cls.category,
            department=cls.department,
            title='Broken lights',
            description='The lights are out.',
        )
        cls.response = ComplaintResponse.objects.create(
            complaint=cls.complaint,
            responder=cls.admin_user,
            remarks='We are investigating.',
        )
        cls.history = ComplaintStatusHistory.objects.create(
            complaint=cls.complaint,
            changed_by=cls.admin_user,
            old_status='pending',
            new_status='in_progress',
            note='Assigned for investigation.',
        )

    def setUp(self):
        self.client.force_login(self.admin_user)

    def test_admin_pages_render_their_templates(self):
        routes = (
            ('dashboard', ()),
            ('complaint_list', ()),
            ('complaint_detail', (self.complaint.pk,)),
            ('complaint_edit', (self.complaint.pk,)),
            ('category_list', ()),
            ('category_create', ()),
            ('category_detail', (self.category.pk,)),
            ('category_edit', (self.category.pk,)),
            ('department_list', ()),
            ('department_create', ()),
            ('department_detail', (self.department.pk,)),
            ('department_edit', (self.department.pk,)),
            ('user_list', ()),
            ('user_create', ()),
            ('user_detail', (self.student.pk,)),
            ('user_edit', (self.student.pk,)),
            ('response_list', ()),
            ('response_create', ()),
            ('response_detail', (self.response.pk,)),
            ('response_edit', (self.response.pk,)),
            ('status_history_list', ()),
            ('status_history_create', ()),
            ('status_history_detail', (self.history.pk,)),
        )
        for route_name, args in routes:
            with self.subTest(route=route_name):
                response = self.client.get(reverse(f'admin_panel:{route_name}', args=args))
                self.assertEqual(response.status_code, 200)
                if route_name == 'dashboard':
                    self.assertContains(response, self.complaint.complaint_no)
                    self.assertContains(response, 'IUB CMS')
                    self.assertContains(response, 'src="/static/js/admin.js"')
                    self.assertContains(response, 'chart.umd.min.js')
                    self.assertContains(response, 'complaintsOverviewChart')
                    self.assertContains(response, 'complaintsStatusChart')
                    self.assertNotContains(response, 'Log Complaint')
                if route_name == 'complaint_list':
                    self.assertNotContains(response, 'Create Complaint')

    def test_admin_cannot_open_admin_complaint_creation_page(self):
        admin_panel_response = self.client.get('/admin-panel/complaints/create/')
        self.assertEqual(admin_panel_response.status_code, 404)

        django_admin_response = self.client.get('/admin/core/complaint/add/')
        self.assertEqual(django_admin_response.status_code, 403)

    def test_only_non_admin_users_can_create_complaints_via_api(self):
        api_client = APIClient()
        payload = {
            'title': 'New student complaint',
            'description': 'The classroom projector is not working.',
            'category_id': self.category.pk,
        }

        api_client.force_authenticate(user=self.admin_user)
        admin_response = api_client.post(
            reverse('complaint-list-create'), payload, format='json'
        )
        self.assertEqual(admin_response.status_code, 403)
        self.assertEqual(Complaint.objects.count(), 1)

        api_client.force_authenticate(user=self.student)
        student_response = api_client.post(
            reverse('complaint-list-create'), payload, format='json'
        )
        self.assertEqual(student_response.status_code, 201)
        self.assertEqual(Complaint.objects.count(), 2)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.admin_user,
                complaint_id=student_response.data['id'],
                is_read=False,
            ).exists()
        )

    def test_dashboard_charts_use_database_values_and_render_empty_data(self):
        Complaint.objects.create(
            user=self.student,
            category=self.category,
            title='Resolved classroom lights',
            description='The lights have been repaired.',
            status='resolved',
        )
        response = self.client.get(reverse('admin_panel:dashboard'))
        chart_data = response.context['chart_data']
        self.assertEqual(response.context['status_counts']['pending'], 1)
        self.assertEqual(response.context['status_counts']['resolved'], 1)
        self.assertEqual(chart_data['submitted_values'][-1], 2)
        self.assertEqual(chart_data['resolved_values'][-1], 1)
        self.assertEqual(chart_data['category_labels'], ['Utilities'])
        self.assertEqual(chart_data['category_values'], [2])

        Complaint.objects.all().delete()
        empty_response = self.client.get(reverse('admin_panel:dashboard'))
        empty_chart_data = empty_response.context['chart_data']
        self.assertEqual(len(empty_chart_data['monthly_labels']), 7)
        self.assertEqual(empty_chart_data['submitted_values'], [0] * 7)
        self.assertEqual(empty_chart_data['resolved_values'], [0] * 7)
        self.assertEqual(empty_chart_data['status_values'], [0] * 4)
        self.assertEqual(empty_chart_data['category_labels'], ['No complaints'])
        self.assertEqual(empty_chart_data['category_values'], [0])
        self.assertContains(empty_response, 'complaintsOverviewChart')
        self.assertContains(empty_response, 'complaintsStatusChart')

    def test_complaint_notifications_feed_and_read_actions(self):
        api_client = APIClient()
        api_client.force_authenticate(user=self.student)
        response = api_client.post(
            reverse('complaint-list-create'),
            {
                'title': 'Broken classroom projector',
                'description': 'The projector will not turn on.',
                'category_id': self.category.pk,
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        notification = Notification.objects.get(
            recipient=self.admin_user,
            complaint_id=response.data['id'],
        )

        dashboard_response = self.client.get(reverse('admin_panel:dashboard'))
        self.assertContains(dashboard_response, '1 unread notification')
        self.assertContains(dashboard_response, 'Broken classroom projector')

        feed_response = self.client.get(reverse('admin_panel:notifications_feed'))
        self.assertEqual(feed_response.status_code, 200)
        self.assertEqual(feed_response.json()['unread_count'], 1)
        self.assertIn(
            'Broken classroom projector',
            feed_response.json()['notifications'][0]['message'],
        )

        open_response = self.client.get(
            reverse('admin_panel:notification_open', args=(notification.pk,))
        )
        self.assertRedirects(
            open_response,
            reverse('admin_panel:complaint_detail', args=(response.data['id'],)),
        )
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)

        mark_all_response = self.client.post(
            reverse('admin_panel:notifications_mark_all_read')
        )
        self.assertRedirects(mark_all_response, reverse('admin_panel:dashboard'))
        self.assertEqual(
            Notification.objects.filter(recipient=self.admin_user, is_read=False).count(),
            0,
        )

    def test_admin_panel_requires_authentication_and_admin_access(self):
        self.client.logout()
        response = self.client.get(reverse('admin_panel:dashboard'))
        self.assertRedirects(
            response,
            f'/admin/login/?next={reverse("admin_panel:dashboard")}',
            fetch_redirect_response=False,
        )

        self.client.force_login(self.student)
        response = self.client.get(reverse('admin_panel:dashboard'))
        self.assertEqual(response.status_code, 403)

    def test_category_create_persists_valid_form_data(self):
        response = self.client.post(
            reverse('admin_panel:category_create'),
            {'name': 'Network', 'description': 'Connectivity issues', 'status': 'active'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Complaint_category.objects.filter(name='Network').exists())

    def test_user_create_hashes_password_and_sets_admin_access(self):
        response = self.client.post(
            reverse('admin_panel:user_create'),
            {
                'username': 'new-panel-admin',
                'email': 'new-admin@example.test',
                'password': 'T8!fQ9vLp3$secure',
                'role': 'admin',
                'email_verified': 'on',
            },
        )
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username='new-panel-admin')
        self.assertTrue(user.check_password('T8!fQ9vLp3$secure'))
        self.assertTrue(user.is_staff)
        self.assertIsNotNone(user.email_verified_at)

    def test_status_history_create_updates_complaint_and_logs_actor(self):
        response = self.client.post(
            reverse('admin_panel:status_history_create'),
            {
                'complaint': self.complaint.pk,
                'changed_by': self.admin_user.pk,
                'old_status': 'pending',
                'new_status': 'in_progress',
                'note': 'Assigned to support.',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.complaint.refresh_from_db()
        entry = ComplaintStatusHistory.objects.get(note='Assigned to support.')
        self.assertEqual(self.complaint.status, 'in_progress')
        self.assertEqual(entry.changed_by, self.admin_user)

    def test_complaint_edit_records_a_status_transition(self):
        response = self.client.post(
            reverse('admin_panel:complaint_edit', args=(self.complaint.pk,)),
            {
                'title': self.complaint.title,
                'description': self.complaint.description,
                'user': self.student.pk,
                'category': self.category.pk,
                'department': self.department.pk,
                'assigned_to': self.admin_user.pk,
                'priority': self.complaint.priority,
                'status': 'in_progress',
            },
        )
        self.assertEqual(response.status_code, 302)
        history = ComplaintStatusHistory.objects.get(
            complaint=self.complaint,
            new_status='in_progress',
            note='Status updated from the admin control panel.',
        )
        self.assertEqual(history.old_status, 'pending')
        self.assertEqual(history.changed_by, self.admin_user)

    def test_status_history_rejects_stale_old_status(self):
        self.complaint.status = 'in_progress'
        self.complaint.save()
        response = self.client.post(
            reverse('admin_panel:status_history_create'),
            {
                'complaint': self.complaint.pk,
                'changed_by': self.admin_user.pk,
                'old_status': 'pending',
                'new_status': 'resolved',
                'note': 'Stale transition.',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.complaint.refresh_from_db()
        self.assertEqual(self.complaint.status, 'in_progress')
        self.assertFalse(
            ComplaintStatusHistory.objects.filter(note='Stale transition.').exists()
        )
