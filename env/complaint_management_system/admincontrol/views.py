from functools import wraps
from datetime import date, datetime, time

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.db.models.functions import TruncMonth
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.timesince import timesince
from django.views.decorators.http import require_http_methods, require_POST

from core.models import (
    Complaint,
    ComplaintResponse,
    ComplaintStatusHistory,
    Complaint_category,
    Department,
    Notification,
    User,
)
from .forms import (
    ComplaintCategoryForm,
    ComplaintForm,
    ComplaintResponseForm,
    ComplaintStatusHistoryForm,
    DepartmentForm,
    UserCreateForm,
    UserUpdateForm,
)


def admin_required(view_func):
    @login_required(login_url='/admin/login/')
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        user = request.user
        if not (user.is_superuser or user.is_staff or getattr(user, 'role', None) == 'admin'):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapped


def _render(request, template, context=None, active_nav=None, active_subnav=None):
    page_context = {
        'active_nav': active_nav,
        'active_subnav': active_subnav,
    }
    if context:
        page_context.update(context)
    return render(request, template, page_context)


def _add_form_errors(request, form):
    for field, errors in form.errors.items():
        label = form.fields[field].label if field != '__all__' else 'Form'
        for error in errors:
            messages.error(request, f'{label}: {error}')


def _filtered_text_search(queryset, query, *fields):
    if query:
        condition = Q()
        for field in fields:
            condition |= Q(**{f'{field}__icontains': query})
        queryset = queryset.filter(condition)
    return queryset


def _related_form_data():
    return {
        'users': User.objects.order_by('username'),
        'staff_users': User.objects.filter(Q(is_staff=True) | Q(role='admin')).distinct().order_by('username'),
        'departments': Department.objects.order_by('name'),
        'categories': Complaint_category.objects.order_by('name'),
        'complaints': Complaint.objects.select_related('user', 'category').order_by('-created_at'),
        'responders': User.objects.filter(Q(is_staff=True) | Q(role='admin')).distinct().order_by('username'),
    }


def _dashboard_chart_data():
    current_month = timezone.localdate().replace(day=1)
    current_month_index = current_month.year * 12 + current_month.month - 1
    month_starts = [
        date(month_index // 12, month_index % 12 + 1, 1)
        for month_index in range(current_month_index - 6, current_month_index + 1)
    ]
    next_month_index = current_month_index + 1
    month_after_current = date(next_month_index // 12, next_month_index % 12 + 1, 1)
    current_timezone = timezone.get_current_timezone()
    start_at = timezone.make_aware(datetime.combine(month_starts[0], time.min), current_timezone)
    end_at = timezone.make_aware(datetime.combine(month_after_current, time.min), current_timezone)

    def monthly_counts(field):
        rows = (
            Complaint.objects.filter(**{f'{field}__gte': start_at, f'{field}__lt': end_at})
            .annotate(month=TruncMonth(field, tzinfo=current_timezone))
            .values('month')
            .annotate(total=Count('pk'))
        )
        return {
            (row['month'].year, row['month'].month): row['total']
            for row in rows
        }

    submitted_by_month = monthly_counts('created_at')
    resolved_by_month = monthly_counts('resolved_at')
    status_totals = dict(
        Complaint.objects.values('status')
        .annotate(total=Count('pk'))
        .values_list('status', 'total')
    )
    status_counts = {
        status_value: status_totals.get(status_value, 0)
        for status_value, _ in Complaint.STATUS_CHOICES
    }

    category_totals = list(
        Complaint_category.objects.annotate(total=Count('complaints'))
        .filter(total__gt=0)
        .order_by('-total', 'name')[:6]
    )
    category_labels = [category.name for category in category_totals] or ['No complaints']
    category_values = [category.total for category in category_totals] or [0]
    if month_starts[0].year == month_starts[-1].year:
        chart_period = f'{month_starts[0]:%b} – {month_starts[-1]:%b %Y}'
    else:
        chart_period = f'{month_starts[0]:%b %Y} – {month_starts[-1]:%b %Y}'

    chart_data = {
        'monthly_labels': [month.strftime('%b') for month in month_starts],
        'submitted_values': [
            submitted_by_month.get((month.year, month.month), 0)
            for month in month_starts
        ],
        'resolved_values': [
            resolved_by_month.get((month.year, month.month), 0)
            for month in month_starts
        ],
        'status_labels': [label for _, label in Complaint.STATUS_CHOICES],
        'status_values': [
            status_counts[status_value]
            for status_value, _ in Complaint.STATUS_CHOICES
        ],
        'category_labels': category_labels,
        'category_values': category_values,
    }
    return status_counts, chart_data, chart_period


@admin_required
def dashboard(request):
    status_counts, chart_data, chart_period = _dashboard_chart_data()
    stats = {
        'total_users': User.objects.count(),
        'total_complaints': Complaint.objects.count(),
        'pending_complaints': status_counts['pending'],
        'in_progress_complaints': status_counts['in_progress'],
        'resolved_complaints': status_counts['resolved'],
        'total_departments': Department.objects.count(),
    }
    complaints = Complaint.objects.select_related(
        'user', 'category', 'department', 'assigned_to'
    ).order_by('-created_at')[:5]
    return _render(
        request,
        'admin_panel/dashboard/index.html',
        {
            'stats': stats,
            'recent_complaints': complaints,
            'status_counts': status_counts,
            'chart_data': chart_data,
            'chart_period': chart_period,
        },
        active_nav='dashboard',
    )


@admin_required
def notifications_feed(request):
    notifications = list(
        Notification.objects.filter(recipient=request.user)
        .select_related('complaint', 'complaint__user')
        .order_by('-created_at')[:5]
    )
    unread_count = Notification.objects.filter(
        recipient=request.user, is_read=False
    ).count()
    return JsonResponse({
        'unread_count': unread_count,
        'notifications': [
            {
                'url': reverse('admin_panel:notification_open', args=(notification.pk,)),
                'message': (
                    f'{notification.complaint.user.username} submitted '
                    f'{notification.complaint.complaint_no}: '
                    f'{notification.complaint.title}'
                ),
                'time_ago': f'{timesince(notification.created_at)} ago',
                'is_read': notification.is_read,
            }
            for notification in notifications
        ],
    })


@admin_required
def notification_open(request, pk):
    notification = get_object_or_404(
        Notification, pk=pk, recipient=request.user
    )
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=['is_read'])
    return redirect('admin_panel:complaint_detail', pk=notification.complaint_id)


@admin_required
@require_POST
def notifications_mark_all_read(request):
    Notification.objects.filter(
        recipient=request.user, is_read=False
    ).update(is_read=True)
    return redirect('admin_panel:dashboard')


@admin_required
def complaint_list(request):
    complaints = Complaint.objects.select_related(
        'user', 'category', 'department', 'assigned_to'
    ).order_by('-created_at')
    complaints = _filtered_text_search(
        complaints,
        request.GET.get('q', '').strip(),
        'complaint_no',
        'title',
        'user__username',
    )
    for field in ('status', 'priority'):
        value = request.GET.get(field)
        if value:
            complaints = complaints.filter(**{field: value})
    for field in ('category', 'department'):
        value = request.GET.get(field, '')
        if value.isdigit():
            complaints = complaints.filter(**{f'{field}_id': int(value)})

    return _render(
        request,
        'admin_panel/complaints/list.html',
        {
            'complaints': complaints,
            'categories': Complaint_category.objects.order_by('name'),
            'departments': Department.objects.order_by('name'),
        },
        active_nav='complaints',
        active_subnav='complaint_list',
    )


@admin_required
def complaint_detail(request, pk):
    complaint = get_object_or_404(
        Complaint.objects.select_related('user', 'category', 'department', 'assigned_to'),
        pk=pk,
    )
    return _render(
        request,
        'admin_panel/complaints/detail.html',
        {
            'complaint': complaint,
            'responses': complaint.responses.select_related('responder').all(),
            'status_history': complaint.status_history.select_related('changed_by').all(),
        },
        active_nav='complaints',
        active_subnav='complaint_list',
    )


@admin_required
@require_http_methods(['GET', 'POST'])
def complaint_edit(request, pk):
    complaint = get_object_or_404(Complaint, pk=pk)
    original_status = complaint.status
    form = ComplaintForm(request.POST or None, request.FILES or None, instance=complaint)
    if request.method == 'POST':
        if form.is_valid():
            with transaction.atomic():
                complaint = form.save()
                if complaint.status != original_status:
                    ComplaintStatusHistory.objects.create(
                        complaint=complaint,
                        changed_by=request.user,
                        old_status=original_status,
                        new_status=complaint.status,
                        note='Status updated from the admin control panel.',
                    )
            messages.success(request, 'Complaint updated successfully.')
            return redirect('admin_panel:complaint_detail', pk=complaint.pk)
        _add_form_errors(request, form)

    return _render(
        request,
        'admin_panel/complaints/edit.html',
        {'complaint': complaint, 'form': form, **_related_form_data()},
        active_nav='complaints',
        active_subnav='complaint_list',
    )


@admin_required
@require_POST
def complaint_delete(request, pk):
    complaint = get_object_or_404(Complaint, pk=pk)
    try:
        complaint.delete()
    except ProtectedError:
        messages.error(request, 'This complaint cannot be deleted because it is referenced by other records.')
    else:
        messages.success(request, 'Complaint deleted successfully.')
    return redirect('admin_panel:complaint_list')


@admin_required
def category_list(request):
    categories = Complaint_category.objects.order_by('name')
    categories = _filtered_text_search(
        categories, request.GET.get('q', '').strip(), 'name', 'description'
    )
    status = request.GET.get('status')
    if status in {'active', 'inactive'}:
        categories = categories.filter(status=status)
    return _render(
        request,
        'admin_panel/categories/list.html',
        {'categories': categories},
        active_nav='categories',
    )


@admin_required
@require_http_methods(['GET', 'POST'])
def category_create(request):
    form = ComplaintCategoryForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            category = form.save()
            messages.success(request, 'Category created successfully.')
            return redirect('admin_panel:category_detail', pk=category.pk)
        _add_form_errors(request, form)
    return _render(
        request, 'admin_panel/categories/create.html', {'form': form}, active_nav='categories'
    )


@admin_required
def category_detail(request, pk):
    category = get_object_or_404(Complaint_category, pk=pk)
    return _render(
        request, 'admin_panel/categories/detail.html', {'category': category}, active_nav='categories'
    )


@admin_required
@require_http_methods(['GET', 'POST'])
def category_edit(request, pk):
    category = get_object_or_404(Complaint_category, pk=pk)
    form = ComplaintCategoryForm(request.POST or None, instance=category)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'Category updated successfully.')
            return redirect('admin_panel:category_detail', pk=category.pk)
        _add_form_errors(request, form)
    return _render(
        request,
        'admin_panel/categories/edit.html',
        {'category': category, 'form': form},
        active_nav='categories',
    )


@admin_required
@require_POST
def category_delete(request, pk):
    category = get_object_or_404(Complaint_category, pk=pk)
    try:
        category.delete()
    except ProtectedError:
        messages.error(request, 'This category cannot be deleted while complaints use it.')
    else:
        messages.success(request, 'Category deleted successfully.')
    return redirect('admin_panel:category_list')


@admin_required
def department_list(request):
    departments = Department.objects.order_by('name')
    departments = _filtered_text_search(
        departments, request.GET.get('q', '').strip(), 'name', 'description'
    )
    active_filter = request.GET.get('is_active')
    if active_filter in {'true', 'false'}:
        departments = departments.filter(is_active=(active_filter == 'true'))
    return _render(
        request,
        'admin_panel/departments/list.html',
        {'departments': departments},
        active_nav='departments',
    )


@admin_required
@require_http_methods(['GET', 'POST'])
def department_create(request):
    form = DepartmentForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            department = form.save()
            messages.success(request, 'Department created successfully.')
            return redirect('admin_panel:department_detail', pk=department.pk)
        _add_form_errors(request, form)
    return _render(
        request, 'admin_panel/departments/create.html', {'form': form}, active_nav='departments'
    )


@admin_required
def department_detail(request, pk):
    department = get_object_or_404(Department, pk=pk)
    return _render(
        request,
        'admin_panel/departments/detail.html',
        {'department': department},
        active_nav='departments',
    )


@admin_required
@require_http_methods(['GET', 'POST'])
def department_edit(request, pk):
    department = get_object_or_404(Department, pk=pk)
    form = DepartmentForm(request.POST or None, instance=department)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'Department updated successfully.')
            return redirect('admin_panel:department_detail', pk=department.pk)
        _add_form_errors(request, form)
    return _render(
        request,
        'admin_panel/departments/edit.html',
        {'department': department, 'form': form},
        active_nav='departments',
    )


@admin_required
@require_POST
def department_delete(request, pk):
    department = get_object_or_404(Department, pk=pk)
    try:
        department.delete()
    except ProtectedError:
        messages.error(request, 'This department cannot be deleted while complaints use it.')
    else:
        messages.success(request, 'Department deleted successfully.')
    return redirect('admin_panel:department_list')


@admin_required
def user_list(request):
    users = User.objects.select_related('department').order_by('username')
    users = _filtered_text_search(
        users, request.GET.get('q', '').strip(), 'username', 'email', 'campus'
    )
    role = request.GET.get('role')
    if role in {'admin', 'user'}:
        users = users.filter(role=role)
    department = request.GET.get('department', '')
    if department.isdigit():
        users = users.filter(department_id=int(department))
    return _render(
        request,
        'admin_panel/users/list.html',
        {'users': users, 'departments': Department.objects.order_by('name')},
        active_nav='users',
        active_subnav='user_list',
    )


@admin_required
@require_http_methods(['GET', 'POST'])
def user_create(request):
    form = UserCreateForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            user = form.save()
            messages.success(request, 'User created successfully.')
            return redirect('admin_panel:user_detail', pk=user.pk)
        _add_form_errors(request, form)
    return _render(
        request,
        'admin_panel/users/create.html',
        {'form': form, 'departments': Department.objects.order_by('name')},
        active_nav='users',
        active_subnav='user_create',
    )


@admin_required
def user_detail(request, pk):
    user_obj = get_object_or_404(User.objects.select_related('department'), pk=pk)
    return _render(
        request,
        'admin_panel/users/detail.html',
        {'user_obj': user_obj},
        active_nav='users',
        active_subnav='user_list',
    )


@admin_required
@require_http_methods(['GET', 'POST'])
def user_edit(request, pk):
    user_obj = get_object_or_404(User, pk=pk)
    form = UserUpdateForm(request.POST or None, instance=user_obj)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'User updated successfully.')
            return redirect('admin_panel:user_detail', pk=user_obj.pk)
        _add_form_errors(request, form)
    return _render(
        request,
        'admin_panel/users/edit.html',
        {
            'user_obj': user_obj,
            'form': form,
            'departments': Department.objects.order_by('name'),
        },
        active_nav='users',
        active_subnav='user_list',
    )


@admin_required
@require_POST
def user_delete(request, pk):
    user_obj = get_object_or_404(User, pk=pk)
    if user_obj.pk == request.user.pk:
        messages.error(request, 'You cannot delete the account you are currently using.')
        return redirect('admin_panel:user_detail', pk=user_obj.pk)
    try:
        user_obj.delete()
    except ProtectedError:
        messages.error(request, 'This user cannot be deleted because they are referenced by complaint records.')
    else:
        messages.success(request, 'User deleted successfully.')
    return redirect('admin_panel:user_list')


@admin_required
def response_list(request):
    responses = ComplaintResponse.objects.select_related(
        'complaint', 'responder'
    ).order_by('-created_at')
    responses = _filtered_text_search(
        responses,
        request.GET.get('q', '').strip(),
        'complaint__complaint_no',
        'responder__username',
        'remarks',
    )
    is_internal = request.GET.get('is_internal')
    if is_internal in {'true', 'false'}:
        responses = responses.filter(is_internal=(is_internal == 'true'))
    return _render(
        request,
        'admin_panel/responses/list.html',
        {'responses': responses},
        active_nav='responses',
    )


@admin_required
@require_http_methods(['GET', 'POST'])
def response_create(request):
    form = ComplaintResponseForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            response = form.save()
            messages.success(request, 'Response added successfully.')
            return redirect('admin_panel:response_detail', pk=response.pk)
        _add_form_errors(request, form)
    return _render(
        request,
        'admin_panel/responses/create.html',
        {'form': form, **_related_form_data()},
        active_nav='responses',
    )


@admin_required
def response_detail(request, pk):
    response = get_object_or_404(
        ComplaintResponse.objects.select_related('complaint', 'responder'), pk=pk
    )
    return _render(
        request, 'admin_panel/responses/detail.html', {'response': response}, active_nav='responses'
    )


@admin_required
@require_http_methods(['GET', 'POST'])
def response_edit(request, pk):
    response = get_object_or_404(ComplaintResponse, pk=pk)
    form = ComplaintResponseForm(request.POST or None, instance=response)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'Response updated successfully.')
            return redirect('admin_panel:response_detail', pk=response.pk)
        _add_form_errors(request, form)
    return _render(
        request,
        'admin_panel/responses/edit.html',
        {'response': response, **_related_form_data()},
        active_nav='responses',
    )


@admin_required
@require_POST
def response_delete(request, pk):
    response = get_object_or_404(ComplaintResponse, pk=pk)
    response.delete()
    messages.success(request, 'Response deleted successfully.')
    return redirect('admin_panel:response_list')


@admin_required
def status_history_list(request):
    history_entries = ComplaintStatusHistory.objects.select_related(
        'complaint', 'changed_by'
    ).order_by('-created_at')
    history_entries = _filtered_text_search(
        history_entries,
        request.GET.get('q', '').strip(),
        'complaint__complaint_no',
        'changed_by__username',
        'note',
    )
    new_status = request.GET.get('new_status')
    if new_status in dict(Complaint.STATUS_CHOICES):
        history_entries = history_entries.filter(new_status=new_status)
    return _render(
        request,
        'admin_panel/status_history/list.html',
        {'history_entries': history_entries},
        active_nav='status_history',
    )


@admin_required
@require_http_methods(['GET', 'POST'])
def status_history_create(request):
    initial = {'changed_by': request.user.pk}
    form = ComplaintStatusHistoryForm(request.POST or None, initial=initial)
    if request.method == 'POST':
        if form.is_valid():
            complaint = form.cleaned_data['complaint']
            old_status = form.cleaned_data['old_status']
            new_status = form.cleaned_data['new_status']
            if old_status == new_status:
                form.add_error('new_status', 'Choose a different status for the transition.')
            else:
                with transaction.atomic():
                    complaint = Complaint.objects.select_for_update().get(pk=complaint.pk)
                    if complaint.status != old_status:
                        form.add_error(
                            'old_status',
                            "The old status must match the complaint's current status.",
                        )
                    else:
                        complaint.status = new_status
                        complaint.save(update_fields=['status', 'resolved_at', 'updated_at'])
                        history = form.save(commit=False)
                        history.complaint = complaint
                        history.changed_by = request.user
                        history.save()
                if not form.errors:
                    messages.success(request, 'Status change recorded successfully.')
                    return redirect('admin_panel:status_history_detail', pk=history.pk)
        _add_form_errors(request, form)

    related_data = _related_form_data()
    related_data['users'] = related_data['responders']
    return _render(
        request,
        'admin_panel/status_history/create.html',
        {'form': form, **related_data},
        active_nav='status_history',
    )


@admin_required
def status_history_detail(request, pk):
    history = get_object_or_404(
        ComplaintStatusHistory.objects.select_related('complaint', 'changed_by'), pk=pk
    )
    return _render(
        request,
        'admin_panel/status_history/detail.html',
        {'history': history},
        active_nav='status_history',
    )
