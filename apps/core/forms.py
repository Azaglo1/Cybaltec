from django import forms
from .models import Inquiry


class InquiryForm(forms.ModelForm):
    class Meta:
        model = Inquiry
        fields = ["product_slug", "name", "email", "company", "phone", "message"]
        widgets = {
            "product_slug": forms.HiddenInput(),
            "name": forms.TextInput(
                attrs={"placeholder": "Jane Doe", "class": "form-input"}
            ),
            "email": forms.EmailInput(
                attrs={"placeholder": "jane@company.com", "class": "form-input"}
            ),
            "company": forms.TextInput(
                attrs={"placeholder": "Company (optional)", "class": "form-input"}
            ),
            "phone": forms.TextInput(
                attrs={"placeholder": "+233 XX XXX XXXX", "class": "form-input"}
            ),
            "message": forms.Textarea(
                attrs={
                    "placeholder": "Briefly describe your project...",
                    "rows": 4,
                    "class": "form-input",
                }
            ),
        }
