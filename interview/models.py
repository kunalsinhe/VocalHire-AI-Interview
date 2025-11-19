
from django.db import models
from django.contrib.auth.models import User


class InterviewSession(models.Model):
    INTERVIEW_TYPES = (
        ('technical', 'Technical'),
        ('behavioural', 'Behavioural'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    job_role = models.CharField(max_length=100)
    interview_duration = models.IntegerField(help_text="Duration in minutes")
    resume_text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    interview_type = models.CharField(max_length=20, choices=INTERVIEW_TYPES, default='technical')
    interviewer_avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)

    score = models.IntegerField(null=True, blank=True)
    strengths = models.TextField(null=True, blank=True)
    weaknesses = models.TextField(null=True, blank=True)
    topic_knowledge = models.TextField(null=True, blank=True)
    confidence = models.TextField(null=True, blank=True)
    grammar_communication = models.TextField(null=True, blank=True)
    suggestions = models.TextField(null=True, blank=True)
    final_verdict = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"{self.get_interview_type_display()} interview for {self.job_role} by {self.user.username}"


class ConversationTurn(models.Model):
    session = models.ForeignKey(InterviewSession, related_name='turns', on_delete=models.CASCADE)
    speaker = models.CharField(max_length=10) 
    text = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.speaker.capitalize()} in Session {self.session.id}"