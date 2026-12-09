from datetime import date, timedelta
from functools import wraps

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.models import (
    Complaint,
    Complaint_category,
    ComplaintResponse,
    ComplaintStatusHistory,
    Department,
    User,
)
from .forms import (
    CategoryForm,
    ComplaintForm,
    DepartmentForm,
    ResponseForm,
    StatusHistoryForm,
    UserCreateForm,
    UserUpdateForm,
)


def admin_required(view_func):
    @wraps(view_func)
    @login_required
    def wrapped(request, *args, **kwargs):
        if not (request.user.is_superuser or request.user.is_staff or request.user.role == "admin"):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapped


def _page(request, queryset, context_name, template, context=None):
    page_obj = Paginator(queryset, 15).get_page(request.GET.get("page"))
    page_context = context or {}
    page_context.update({
        context_name: page_obj.object_list,
        "page_obj": page_obj,
        "paginator": page_obj.paginator,
        "query_params": _query_params(request),
    })
    return render(request, template, page_context)


def _query_params(request):
    params = request.GET.copy()
    params.pop("page", None)
    return params.urlencode()


def _search(queryset, query, *fields):
    if query:
        condition = Q()
        for field in fields:
            condition |= Q(**{"{}__icontains".format(field): query})
        return queryset.filter(condition)
    return queryset


def _save_form(request, form, template, success_message, redirect_name, context=None):
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, success_message)
        return redirect(redirect_name)
    page_context = context or {}
    page_context["form"] = form
    return render(request, template, page_context)


def _delete_record(request, obj, redirect_name, label):
    try:
        obj.delete()
    except IntegrityError:
        messages.error(request, "{} cannot be deleted while it is in use.".format(label))
    else:
        messages.success(request, "{} deleted successfully.".format(label))
    return redirect(redirect_name)


@admin_required
def dashboard(request):
    now = timezone.localdate()
    months = []
    for offset in range(6, -1, -1):
        index = now.year * 12 + now.month - 1 - offset
        months.append(date(index // 12, index % 12 + 1, 1))

    submitted_by_month = Complaint.objects.filter(
        created_at__date__gte=months[0],
    ).annotate(month=TruncMonth("created_at")).values("month").annotate(total=Count("id"))
    resolved_by_month = Complaint.objects.filter(
        resolved_at__date__gte=months[0],
    ).annotate(month=TruncMonth("resolved_at")).values("month").annotate(total=Count("id"))
    monthly_submitted = {
        item["month"].date().replace(day=1): item["total"] for item in submitted_by_month
    }
    monthly_resolved = {
        item["month"].date().replace(day=1): item["total"] for item in resolved_by_month
    }
    status_counts = {
        status: Complaint.objects.filter(status=status).count()
        for status, _ in Complaint.STATUS_CHOICES
    }
    total_complaints = Complaint.objects.count()
    categories = Complaint_category.objects.annotate(
        complaint_count=Count("complaints")
    ).order_by("-complaint_count", "name")
    category_data = list(categories.values("name", "complaint_count"))

    context = {
        "stats": {
            "total_users": User.objects.count(),
            "total_complaints": total_complaints,
            "pending_complaints": status_counts["pending"],
            "in_progress_complaints": status_counts["in_progress"],
            "resolved_complaints": status_counts["resolved"],
            "rejected_complaints": status_counts["rejected"],
            "total_departments": Department.objects.count(),
            "active_departments": Department.objects.filter(is_active=True).count(),
            "active_categories": Complaint_category.objects.filter(status="active").count(),
            "resolution_rate": (
                status_counts["resolved"] * 100 / total_complaints if total_complaints else 0
            ),
            "resolved_this_week": Complaint.objects.filter(
                status="resolved", resolved_at__gte=timezone.now() - timedelta(days=7)
            ).count(),
            "urgent_unassigned": Complaint.objects.filter(
                priority="urgent", assigned_to__isnull=True
            ).exclude(status__in=("resolved", "rejected")).count(),
        },
        "recent_complaints": Complaint.objects.select_related(
            "user", "category", "department", "assigned_to"
        )[:8],
        "status_counts": status_counts,
        "monthly_labels": [item.strftime("%b %Y") for item in months],
        "monthly_submitted": [monthly_submitted.get(item, 0) for item in months],
        "monthly_resolved": [monthly_resolved.get(item, 0) for item in months],
        "category_chart": category_data,
        "active_nav": "dashboard",
    }
    return render(request, "admin_panel/dashboard/index.html", context)


@admin_required
def complaint_list(request):
    complaints = Complaint.objects.select_related(
        "user", "category", "department", "assigned_to"
    )
    complaints = _search(
        complaints,
        request.GET.get("q", "").strip(),
        "complaint_no", "title", "user__username", "user__email",
    )
    for key in ("status", "priority", "category", "department"):
        if request.GET.get(key):
            value = request.GET[key]
            if key not in ("category", "department") or value.isdecimal():
                complaints = complaints.filter(**{
                    key + "_id" if key in ("category", "department") else key: value
                })
    return _page(request, complaints, "complaints", "admin_panel/complaints/list.html", {
        "categories": Complaint_category.objects.order_by("name"),
        "departments": Department.objects.order_by("name"),
        "active_nav": "complaints",
        "active_subnav": "complaint_list",
    })


@admin_required
def complaint_detail(request, pk):
    complaint = get_object_or_404(
        Complaint.objects.select_related("user", "category", "department", "assigned_to"),
        pk=pk,
    )
    return render(request, "admin_panel/complaints/detail.html", {
        "complaint": complaint,
        "responses": complaint.responses.select_related("responder"),
        "status_history": complaint.status_history.select_related("changed_by"),
        "active_nav": "complaints",
    })


@admin_required
def complaint_edit(request, pk):
    complaint = get_object_or_404(Complaint, pk=pk)
    old_status = complaint.status
    form = ComplaintForm(request.POST or None, request.FILES or None, instance=complaint)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            updated_complaint = form.save()
            if old_status != updated_complaint.status:
                ComplaintStatusHistory.objects.create(
                    complaint=updated_complaint,
                    changed_by=request.user,
                    old_status=old_status,
                    new_status=updated_complaint.status,
                    note="Status updated from the complaint management page.",
                )
        messages.success(request, "Complaint updated successfully.")
        return redirect("admin_panel:complaint_list")
    return render(request, "admin_panel/complaints/edit.html", {
        "form": form,
        "complaint": complaint,
        "users": User.objects.order_by("username"),
        "categories": Complaint_category.objects.order_by("name"),
        "departments": Department.objects.order_by("name"),
        "staff_users": User.objects.filter(role="admin").order_by("username"),
        "active_nav": "complaints",
    })


@admin_required
@require_POST
def complaint_delete(request, pk):
    return _delete_record(request, get_object_or_404(Complaint, pk=pk),
                          "admin_panel:complaint_list", "Complaint")


@admin_required
def category_list(request):
    categories = _search(Complaint_category.objects.all(), request.GET.get("q", "").strip(), "name", "description")
    if request.GET.get("status"):
        categories = categories.filter(status=request.GET["status"])
    return _page(request, categories, "categories", "admin_panel/categories/list.html", {
        "active_nav": "categories",
    })


@admin_required
def category_create(request):
    return _save_form(request, CategoryForm(request.POST or None),
                      "admin_panel/categories/create.html", "Category created successfully.",
                      "admin_panel:category_list", {"active_nav": "categories"})


@admin_required
def category_detail(request, pk):
    return render(request, "admin_panel/categories/detail.html", {
        "category": get_object_or_404(Complaint_category, pk=pk),
        "active_nav": "categories",
    })


@admin_required
def category_edit(request, pk):
    category = get_object_or_404(Complaint_category, pk=pk)
    return _save_form(request, CategoryForm(request.POST or None, instance=category),
                      "admin_panel/categories/edit.html", "Category updated successfully.",
                      "admin_panel:category_list", {"category": category, "active_nav": "categories"})


@admin_required
@require_POST
def category_delete(request, pk):
    return _delete_record(request, get_object_or_404(Complaint_category, pk=pk),
                          "admin_panel:category_list", "Category")


@admin_required
def department_list(request):
    departments = _search(Department.objects.all(), request.GET.get("q", "").strip(), "name", "description")
    if request.GET.get("is_active") == "true":
        departments = departments.filter(is_active=True)
    elif request.GET.get("is_active") == "false":
        departments = departments.filter(is_active=False)
    return _page(request, departments, "departments", "admin_panel/departments/list.html", {
        "active_nav": "departments",
    })


@admin_required
def department_create(request):
    return _save_form(request, DepartmentForm(request.POST or None),
                      "admin_panel/departments/create.html", "Department created successfully.",
                      "admin_panel:department_list", {"active_nav": "departments"})


@admin_required
def department_detail(request, pk):
    return render(request, "admin_panel/departments/detail.html", {
        "department": get_object_or_404(Department, pk=pk),
        "active_nav": "departments",
    })


@admin_required
def department_edit(request, pk):
    department = get_object_or_404(Department, pk=pk)
    return _save_form(request, DepartmentForm(request.POST or None, instance=department),
                      "admin_panel/departments/edit.html", "Department updated successfully.",
                      "admin_panel:department_list", {"department": department, "active_nav": "departments"})


@admin_required
@require_POST
def department_delete(request, pk):
    return _delete_record(request, get_object_or_404(Department, pk=pk),
                          "admin_panel:department_list", "Department")


@admin_required
def user_list(request):
    users = User.objects.select_related("department").order_by("-date_joined", "-pk")
    users = _search(users, request.GET.get("q", "").strip(), "username", "email", "campus")
    if request.GET.get("department", "").isdecimal():
        users = users.filter(department_id=request.GET["department"])
    if request.GET.get("role"):
        users = users.filter(role=request.GET["role"])
    return _page(request, users, "users", "admin_panel/users/list.html", {
        "departments": Department.objects.order_by("name"),
        "active_nav": "users",
        "active_subnav": "user_list",
    })


@admin_required
def user_create(request):
    form = UserCreateForm(request.POST or None)
    return _save_form(request, form, "admin_panel/users/create.html", "User created successfully.",
                      "admin_panel:user_list", {
        "departments": Department.objects.filter(is_active=True),
        "active_nav": "users",
        "active_subnav": "user_create",
    })


@admin_required
def user_detail(request, pk):
    user_obj = get_object_or_404(User.objects.select_related("department"), pk=pk)
    return render(request, "admin_panel/users/detail.html", {
        "user_obj": user_obj,
        "user_complaints": user_obj.complaints.select_related("category", "department")[:10],
        "active_nav": "users",
    })


@admin_required
def user_edit(request, pk):
    user_obj = get_object_or_404(User, pk=pk)
    return _save_form(request, UserUpdateForm(request.POST or None, instance=user_obj),
                      "admin_panel/users/edit.html", "User updated successfully.",
                      "admin_panel:user_list", {
        "user_obj": user_obj,
        "departments": Department.objects.filter(is_active=True),
        "active_nav": "users",
    })


@admin_required
@require_POST
def user_delete(request, pk):
    if request.user.pk == pk:
        messages.error(request, "You cannot delete your own account.")
        return redirect("admin_panel:user_list")
    return _delete_record(request, get_object_or_404(User, pk=pk),
                          "admin_panel:user_list", "User")


@admin_required
def response_list(request):
    responses = ComplaintResponse.objects.select_related("complaint", "responder")
    responses = _search(responses, request.GET.get("q", "").strip(),
                        "complaint__complaint_no", "complaint__title", "responder__username", "remarks")
    if request.GET.get("is_internal") in ("true", "false"):
        responses = responses.filter(is_internal=request.GET["is_internal"] == "true")
    return _page(request, responses, "responses", "admin_panel/responses/list.html", {
        "active_nav": "responses",
    })


@admin_required
def response_create(request):
    form = ResponseForm(request.POST or None, initial={
        "complaint": request.GET.get("complaint"),
        "responder": request.user.pk,
    })
    return _save_form(request, form, "admin_panel/responses/create.html",
                      "Response created successfully.", "admin_panel:response_list", {
        "complaints": Complaint.objects.order_by("-created_at"),
        "responders": User.objects.filter(role="admin").order_by("username"),
        "active_nav": "responses",
    })


@admin_required
def response_detail(request, pk):
    return render(request, "admin_panel/responses/detail.html", {
        "response": get_object_or_404(
            ComplaintResponse.objects.select_related("complaint", "responder"), pk=pk
        ),
        "active_nav": "responses",
    })


@admin_required
def response_edit(request, pk):
    response = get_object_or_404(ComplaintResponse, pk=pk)
    return _save_form(request, ResponseForm(request.POST or None, instance=response),
                      "admin_panel/responses/edit.html", "Response updated successfully.",
                      "admin_panel:response_list", {
        "response": response,
        "complaints": Complaint.objects.order_by("-created_at"),
        "responders": User.objects.filter(role="admin").order_by("username"),
        "active_nav": "responses",
    })


@admin_required
@require_POST
def response_delete(request, pk):
    return _delete_record(request, get_object_or_404(ComplaintResponse, pk=pk),
                          "admin_panel:response_list", "Response")


@admin_required
def status_history_list(request):
    history = ComplaintStatusHistory.objects.select_related("complaint", "changed_by")
    history = _search(history, request.GET.get("q", "").strip(),
                      "complaint__complaint_no", "complaint__title", "changed_by__username", "note")
    if request.GET.get("new_status"):
        history = history.filter(new_status=request.GET["new_status"])
    return _page(request, history, "history_entries", "admin_panel/status_history/list.html", {
        "active_nav": "status_history",
    })


@admin_required
def status_history_create(request):
    initial = {
        "complaint": request.GET.get("complaint"),
        "changed_by": request.user.pk,
    }
    complaint_id = request.GET.get("complaint", "")
    if complaint_id.isdecimal():
        initial_status = Complaint.objects.filter(pk=complaint_id).values_list("status", flat=True).first()
        if initial_status:
            initial["old_status"] = initial_status
    form = StatusHistoryForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            history = form.save(commit=False)
            history.old_status = history.complaint.status
            history.save()
            history.complaint.status = history.new_status
            history.complaint.save(update_fields=("status", "resolved_at", "updated_at"))
        messages.success(request, "Complaint status updated and history recorded.")
        return redirect("admin_panel:status_history_list")
    return render(request, "admin_panel/status_history/create.html", {
        "form": form,
        "complaints": Complaint.objects.order_by("-created_at"),
        "users": User.objects.filter(role="admin").order_by("username"),
        "active_nav": "status_history",
    })


@admin_required
def status_history_detail(request, pk):
    return render(request, "admin_panel/status_history/detail.html", {
        "history": get_object_or_404(
            ComplaintStatusHistory.objects.select_related("complaint", "changed_by"), pk=pk
        ),
        "active_nav": "status_history",
    })


@login_required
def logout_view(request):
    if request.method != "POST":
        return redirect("admin_panel:dashboard")
    logout(request)
    messages.success(request, "You have been signed out.")
    return redirect("admin_panel:login")
