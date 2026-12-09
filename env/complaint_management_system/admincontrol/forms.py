from django import forms
from django.contrib.auth.password_validation import validate_password

from core.models import (
    Complaint,
    Complaint_category,
    ComplaintResponse,
    ComplaintStatusHistory,
    Department,
    User,
)


class ComplaintForm(forms.ModelForm):
    class Meta:
        model = Complaint
        fields = (
            "title",
            "description",
            "user",
            "category",
            "department",
            "assigned_to",
            "priority",
            "status",
            "attachment",
        )


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Complaint_category
        fields = ("name", "description", "status")


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ("name", "description", "is_active")


class UserCreateForm(forms.ModelForm):
    email = forms.EmailField(required=True)
    password = forms.CharField(widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = (
            "username",
            "email",
            "role",
            "department",
            "campus",
            "phone_number",
            "email_verified",
        )

    def clean_password(self):
        password = self.cleaned_data["password"]
        candidate = User(
            username=self.data.get("username", ""),
            email=self.data.get("email", ""),
        )
        validate_password(password, candidate)
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
            self.save_m2m()
        return user


class UserUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = (
            "username",
            "email",
            "role",
            "department",
            "campus",
            "phone_number",
            "email_verified",
        )


class ResponseForm(forms.ModelForm):
    class Meta:
        model = ComplaintResponse
        fields = ("complaint", "responder", "remarks", "is_internal")


class StatusHistoryForm(forms.ModelForm):
    class Meta:
        model = ComplaintStatusHistory
        fields = ("complaint", "changed_by", "old_status", "new_status", "note")
