from django.db import models


class AuthorizedUser(models.Model):
    name = models.CharField(max_length=100)
    label = models.IntegerField(unique=True)
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['label']
        verbose_name = "Authorized User"
        verbose_name_plural = "Authorized Users"

    def __str__(self):
        return f"{self.name} (Label: {self.label})"


class AccessLog(models.Model):
    STATUS_CHOICES = [
        ('GRANTED', 'Gate Open'),
        ('DENIED', 'Access Denied'),
        ('VERIFY', 'Verify Required'),
    ]
    user_name = models.CharField(max_length=100, default='Unknown')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    confidence = models.IntegerField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = "Access Log"
        verbose_name_plural = "Access Logs"

    def __str__(self):
        return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}] {self.status} | {self.user_name}"
