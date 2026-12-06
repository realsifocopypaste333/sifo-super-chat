"""URL patterns to mount under /api/next/ in the Django host."""
from django.urls import path

from . import django_views as views

urlpatterns = [
    path("providers/", views.providers, name="sifo_next_providers"),
    path("chat/", views.chat, name="sifo_next_chat"),
    path("conversations/", views.conversations, name="sifo_next_conversations"),
    path("collaborator/", views.collaborator_start, name="sifo_next_collaborator_start"),
    path("collaborator/<str:session_id>/", views.collaborator_status, name="sifo_next_collaborator_status"),
    path("collaborator/<str:session_id>/pause/", views.collaborator_pause, name="sifo_next_collaborator_pause"),
    path("collaborator/<str:session_id>/resume/", views.collaborator_resume, name="sifo_next_collaborator_resume"),
    path("collaborator/<str:session_id>/stop/", views.collaborator_stop, name="sifo_next_collaborator_stop"),
]
