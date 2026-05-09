from django import forms
from django.contrib.auth.models import User

class CustomUserChangeForm(forms.ModelForm):
    is_staff = forms.BooleanField(label='设为管理员', required=False)
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'is_staff']
class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name']