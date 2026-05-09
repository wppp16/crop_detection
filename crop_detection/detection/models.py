from django.db import models
from django.contrib.auth.models import User

class DetectionRecord(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='detections')
    original_image = models.ImageField(upload_to='uploads/%Y/%m/%d/')
    result_image = models.ImageField(upload_to='results/%Y/%m/%d/', blank=True, null=True)
    detection_data = models.JSONField(blank=True, null=True)
    ai_suggestion = models.TextField(blank=True, null=True)
    ai_model_used = models.CharField(max_length=50, blank=True, null=True)
    model_file = models.CharField(max_length=100, blank=True, null=True, verbose_name="模型文件")
    confidence_threshold = models.FloatField(default=0.65, verbose_name="置信度阈值")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"