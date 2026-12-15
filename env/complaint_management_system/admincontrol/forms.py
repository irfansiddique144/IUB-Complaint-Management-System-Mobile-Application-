from django import forms
from django.contrib.auth.password_validation import validate_password
from django.db.models import Q
from django.utils import timezone

from core.models import (
    Complaint,
    ComplaintResponse,
    ComplaintStatusHistory,
    Complaint_category,
    Department,
    User,
)


class ComplaintForm(forms.ModelForm):
    class Meta:
        model = Complaint
        fields = (
            'title',
            'description',
            'user',
            'category',
            'department',
            'assigned_to',
            'priority',
            'status',
            'attachment',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_to'].queryset = User.objects.filter(
            Q(is_staff=True) | Q(role='admin')
        ).distinct()


class ComplaintCategoryForm(forms.ModelForm):
    class Meta:
        model = Complaint_category
        fields = ('name', 'description', 'status')


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ('name', 'description', 'is_active')


class ComplaintResponseForm(forms.ModelForm):
    class Meta:
        model = ComplaintResponse
        fields = ('complaint', 'responder', 'remarks', 'is_internal')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['responder'].queryset = User.objects.filter(
            Q(is_staff=True) | Q(role='admin')
        ).distinct()


class ComplaintStatusHistoryForm(forms.ModelForm):
    class Meta:
        model = ComplaintStatusHistory
        fields = ('complaint', 'changed_by', 'old_status', 'new_status', 'note')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['changed_by'].queryset = User.objects.filter(
            Q(is_staff=True) | Q(role='admin')
        ).distinct()


class UserCreateForm(forms.ModelForm):
    password = forms.CharField(
        min_length=8,
        widget=forms.PasswordInput,
        strip=False,
    )

    class Meta:
        model = User
        fields = (
            'username',
            'email',
            'role',
            'department',
            'campus',
            'phone_number',
            'email_verified',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].required = True

    def clean_password(self):
        password = self.cleaned_data['password']
        validate_password(password, self.instance)
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        user.is_staff = user.role == 'admin'
        if user.email_verified:
            user.email_verified_at = timezone.now()
        if commit:
            user.save()
            self.save_m2m()
        return user


class UserUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = (
            'username',
            'email',
            'role',
            'department',
            'campus',
            'phone_number',
            'email_verified',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].required = True

    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_staff = user.role == 'admin'
        if user.email_verified and user.email_verified_at is None:
            user.email_verified_at = timezone.now()
        elif not user.email_verified:
            user.email_verified_at = None
        if commit:
            user.save()
            self.save_m2m()
        return user
