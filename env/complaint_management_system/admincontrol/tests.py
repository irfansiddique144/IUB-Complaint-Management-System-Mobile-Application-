from django.test import TestCase
from django.urls import reverse

from core.models import (
    Complaint,
    Complaint_category,
    ComplaintResponse,
    ComplaintStatusHistory,
    Department,
    User,
)


class AdminControlTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="cms-admin",
            password="A-strong-test-password-2026",
            role="admin",
        )
        self.client.force_login(self.admin)

    def test_dashboard_uses_live_counts_and_renders(self):
        response = self.client.get(reverse("admin_panel:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["stats"]["total_complaints"], 0)
        self.assertContains(response, '"monthly-submitted"')

    def test_category_create_and_search_use_database_records(self):
        response = self.client.post(reverse("admin_panel:category_create"), {
            "name": "Library Services",
            "description": "Library facilities and access",
            "status": "active",
        })

        self.assertRedirects(response, reverse("admin_panel:category_list"))
        self.assertTrue(Complaint_category.objects.filter(name="Library Services").exists())
        response = self.client.get(reverse("admin_panel:category_list"), {"q": "Library"})
        self.assertContains(response, "Library Services")
        self.assertNotContains(response, "IT &amp; Network Infrastructure")

    def test_all_model_pages_render_with_real_records(self):
        department = Department.objects.create(name="Facilities")
        category = Complaint_category.objects.create(name="Campus Services")
        complaint = Complaint.objects.create(
            user=self.admin,
            category=category,
            department=department,
            title="Broken light",
            description="A light is out.",
        )
        response_obj = ComplaintResponse.objects.create(
            complaint=complaint,
            responder=self.admin,
            remarks="Maintenance has been notified.",
        )
        history = ComplaintStatusHistory.objects.create(
            complaint=complaint,
            changed_by=self.admin,
            old_status="pending",
            new_status="in_progress",
            note="Assigned for repair.",
        )

        urls = [
            "admin_panel:complaint_list",
            ("admin_panel:complaint_detail", complaint.pk),
            ("admin_panel:complaint_edit", complaint.pk),
            "admin_panel:category_list",
            "admin_panel:category_create",
            ("admin_panel:category_detail", category.pk),
            ("admin_panel:category_edit", category.pk),
            "admin_panel:department_list",
            "admin_panel:department_create",
            ("admin_panel:department_detail", department.pk),
            ("admin_panel:department_edit", department.pk),
            "admin_panel:user_list",
            "admin_panel:user_create",
            ("admin_panel:user_detail", self.admin.pk),
            ("admin_panel:user_edit", self.admin.pk),
            "admin_panel:response_list",
            "admin_panel:response_create",
            ("admin_panel:response_detail", response_obj.pk),
            ("admin_panel:response_edit", response_obj.pk),
            "admin_panel:status_history_list",
            "admin_panel:status_history_create",
            ("admin_panel:status_history_detail", history.pk),
        ]
        for route in urls:
            with self.subTest(route=route):
                name, *args = route if isinstance(route, tuple) else (route,)
                response = self.client.get(reverse(name, args=args))
                self.assertEqual(response.status_code, 200)

    def test_admin_cannot_create_complaints(self):
        response = self.client.get("/admin-panel/complaints/create/")

        self.assertEqual(response.status_code, 404)
        self.assertNotContains(
            self.client.get(reverse("admin_panel:complaint_list")),
            "Create Complaint",
        )

    def test_status_history_form_updates_complaint_and_records_prior_status(self):
        department = Department.objects.create(name="Housing")
        category = Complaint_category.objects.create(name="Residence")
        complaint = Complaint.objects.create(
            user=self.admin,
            category=category,
            department=department,
            title="Water leak",
            description="Leak in room 12.",
        )

        response = self.client.post(reverse("admin_panel:status_history_create"), {
            "complaint": complaint.pk,
            "changed_by": self.admin.pk,
            "old_status": "pending",
            "new_status": "in_progress",
            "note": "Assigned to maintenance.",
        })

        self.assertRedirects(response, reverse("admin_panel:status_history_list"))
        complaint.refresh_from_db()
        history = ComplaintStatusHistory.objects.get(complaint=complaint)
        self.assertEqual(complaint.status, "in_progress")
        self.assertEqual(history.old_status, "pending")
        self.assertEqual(history.new_status, "in_progress")

    def test_editing_complaint_status_adds_audit_history(self):
        department = Department.objects.create(name="Security")
        category = Complaint_category.objects.create(name="Campus Safety")
        complaint = Complaint.objects.create(
            user=self.admin,
            category=category,
            department=department,
            title="Door access issue",
            description="The door reader is offline.",
        )

        response = self.client.post(
            reverse("admin_panel:complaint_edit", args=[complaint.pk]),
            {
                "user": self.admin.pk,
                "category": category.pk,
                "department": department.pk,
                "title": complaint.title,
                "description": complaint.description,
                "priority": complaint.priority,
                "status": "in_progress",
                "assigned_to": self.admin.pk,
            },
        )

        self.assertRedirects(response, reverse("admin_panel:complaint_list"))
        history = ComplaintStatusHistory.objects.get(complaint=complaint)
        self.assertEqual(history.old_status, "pending")
        self.assertEqual(history.new_status, "in_progress")

    def test_admin_pages_require_authentication_and_admin_role(self):
        self.client.logout()
        response = self.client.get(reverse("admin_panel:dashboard"))
        self.assertRedirects(
            response,
            "{}?next={}".format(reverse("admin_panel:login"), reverse("admin_panel:dashboard")),
        )

        ordinary_user = User.objects.create_user(
            username="regular-user",
            password="A-strong-test-password-2026",
        )
        self.client.force_login(ordinary_user)
        self.assertEqual(self.client.get(reverse("admin_panel:dashboard")).status_code, 403)
