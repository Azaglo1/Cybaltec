from django import forms
from .models import Inquiry, Testimonial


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


class TestimonialForm(forms.ModelForm):
    class Meta:
        model = Testimonial
        fields = ["name", "role", "company", "quote"]
        widgets = {
            "name": forms.TextInput(
                attrs={"placeholder": "Your name", "class": "form-input"}
            ),
            "role": forms.TextInput(
                attrs={"placeholder": "Your role/title", "class": "form-input"}
            ),
            "company": forms.TextInput(
                attrs={"placeholder": "Company (optional)", "class": "form-input"}
            ),
            "quote": forms.Textarea(
                attrs={
                    "placeholder": "Share your experience with Cybaltec...",
                    "rows": 5,
                    "class": "form-input",
                }
            ),
        }

from .models import CareerApplication

class CareerApplicationForm(forms.ModelForm):
    class Meta:
        model = CareerApplication
        fields = ['name','previous_occupation','about','why_applying','cv','id_document']
        widgets = {'about': forms.Textarea(attrs={'rows':4}), 'why_applying': forms.Textarea(attrs={'rows':4})}
