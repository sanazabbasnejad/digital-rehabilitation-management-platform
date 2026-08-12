from django import forms

from .models import BodyRegion, ConditionTag, Exercise


class ExerciseForm(forms.ModelForm):

    class Meta:
        model = Exercise

        fields = [
            "title",
            "short_description",
            "instructions",
            "safety_notes",
            "contraindications",
            "cover_image",
            "body_regions",
            "condition_tags",
            "is_active",
        ]

        widgets = {
            "title": forms.TextInput(
                attrs={
                    "placeholder": "مثلاً بالا آوردن بازو در حالت نشسته",
                }
            ),

            "short_description": forms.TextInput(
                attrs={
                    "placeholder": "توضیح کوتاه درباره تمرین",
                }
            ),

            "instructions": forms.Textarea(
                attrs={
                    "rows": 5,
                    "placeholder": "روش انجام تمرین را مرحله‌به‌مرحله بنویسید...",
                }
            ),

            "safety_notes": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "نکات ایمنی هنگام انجام تمرین...",
                }
            ),

            "contraindications": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "موارد منع یا احتیاط...",
                }
            ),

            "cover_image": forms.ClearableFileInput(),

            "body_regions": forms.CheckboxSelectMultiple(),

            "condition_tags": forms.CheckboxSelectMultiple(),
        }

        labels = {
            "title": "عنوان تمرین",
            "short_description": "توضیح کوتاه",
            "instructions": "روش انجام تمرین",
            "safety_notes": "نکات ایمنی",
            "contraindications": "موارد منع و احتیاط",
            "cover_image": "تصویر تمرین",
            "body_regions": "ناحیه‌های بدن",
            "condition_tags": "بیماری‌ها / شرایط بالینی",
            "is_active": "تمرین فعال باشد",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["body_regions"].queryset = (
            BodyRegion.objects
            .filter(is_active=True)
            .select_related("parent")
            .order_by(
                "parent_id",
                "display_order",
                "name",
            )
        )

        self.fields["condition_tags"].queryset = (
            ConditionTag.objects
            .filter(is_active=True)
            .order_by(
                "display_order",
                "name",
            )
        )
