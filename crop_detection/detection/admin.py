from django.contrib import admin
from .models import DetectionRecord

@admin.register(DetectionRecord)
class DetectionRecordAdmin(admin.ModelAdmin):
    list_display = ['user', 'created_at', 'ai_model_used']