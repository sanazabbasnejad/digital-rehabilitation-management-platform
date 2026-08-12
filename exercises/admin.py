from django.contrib import admin

from .models import BodyRegion, ConditionTag, Exercise, ExerciseCategory, ExerciseMedia




@admin.register(BodyRegion)
class BodyRegionAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "parent",
        "display_order",
        "is_active",
    )

    list_filter = (
        "is_active",
        "parent",
    )

    search_fields = (
        "name",
        "parent__name",
    )

    ordering = (
        "display_order",
        "name",
    )


@admin.register(ConditionTag)
class ConditionTagAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "display_order",
        "is_active",
    )

    list_filter = (
        "is_active",
    )

    search_fields = (
        "name",
    )

    ordering = (
        "display_order",
        "name",
    )

@admin.register(ExerciseCategory)
class ExerciseCategoryAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "display_order",
        "is_active",
    )

    list_filter = (
        "is_active",
    )

    search_fields = (
        "name",
    )

    ordering = (
        "display_order",
        "name",
    )


class ExerciseMediaInline(admin.StackedInline):
    model = ExerciseMedia
    extra = 0

    fields = (
        "media_type",
        "title",
        "caption",
        "uploaded_file",
        "external_url",
        "display_order",
        "is_active",
    )

    ordering = (
        "display_order",
        "id",
    )


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "category",
        "body_regions_display",
        "condition_tags_display",
        "is_active",
        "created_by",
        "updated_at",
    )

    list_filter = (
        "is_active",
        "category",
        "body_regions",
        "condition_tags",
    )

    search_fields = (
        "title",
        "short_description",
        "instructions",
        "safety_notes",
        "contraindications",
        "body_regions__name",
        "condition_tags__name",
    )

    autocomplete_fields = (
        "created_by",
    )

    list_select_related = (
        "category",
        "created_by",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    filter_horizontal = (
        "body_regions",
        "condition_tags",
    )

    list_per_page = 20

    inlines = (
        ExerciseMediaInline,
    )

    @admin.display(description="اندام‌ها")
    def body_regions_display(self, obj):
        return "، ".join(
            obj.body_regions.values_list("name", flat=True)
        ) or "-"

    @admin.display(description="بیماری‌ها")
    def condition_tags_display(self, obj):
        return "، ".join(
            obj.condition_tags.values_list("name", flat=True)
        ) or "-"

    fieldsets = (
        (
            "اطلاعات اصلی تمرین",
            {
                "fields": (
                    "title",
                    "category",
                    "body_regions",
                    "condition_tags",
                    "short_description",
                    "cover_image",
                    "is_active",
                )
            },
        ),
        (
            "آموزش تمرین",
            {
                "fields": (
                    "instructions",
                    "safety_notes",
                    "contraindications",
                )
            },
        ),
        (
            "اطلاعات ثبت",
            {
                "fields": (
                    "created_by",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )


@admin.register(ExerciseMedia)
class ExerciseMediaAdmin(admin.ModelAdmin):
    list_display = (
        "exercise",
        "media_type",
        "title",
        "display_order",
        "is_active",
    )

    list_filter = (
        "media_type",
        "is_active",
    )

    search_fields = (
        "exercise__title",
        "title",
        "caption",
        "external_url",
    )

    autocomplete_fields = (
        "exercise",
    )

    list_select_related = (
        "exercise",
    )

    ordering = (
        "exercise",
        "display_order",
    )

    readonly_fields = (
        "created_at",
    )

    list_per_page = 20