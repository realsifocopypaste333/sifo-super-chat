"""URL patterns to mount under /api/next/ in the Django host."""
from django.urls import path

from . import django_views as views

urlpatterns = [
    path("providers/", views.providers, name="sifo_next_providers"),
    path("models/", views.model_matrix_summary, name="sifo_next_models"),
    path("models/pull/", views.model_matrix_pull, name="sifo_next_model_pull"),
    path("models/delete/", views.model_matrix_delete, name="sifo_next_model_delete"),
    path("models/show/", views.model_matrix_show, name="sifo_next_model_show"),
    path("knowledge/", views.knowledge_list, name="sifo_next_knowledge"),
    path("knowledge/add/", views.knowledge_add, name="sifo_next_knowledge_add"),
    path("knowledge/search/", views.knowledge_search, name="sifo_next_knowledge_search"),
    path("knowledge/<str:item_id>/delete/", views.knowledge_delete, name="sifo_next_knowledge_delete"),
    path("files/", views.files_list, name="sifo_next_files"),
    path("files/write/", views.files_write, name="sifo_next_files_write"),
    path("files/read/", views.files_read, name="sifo_next_files_read"),
    path("files/delete/", views.files_delete, name="sifo_next_files_delete"),
    path("skills/", views.skills_list, name="sifo_next_skills"),
    path("skills/save/", views.skills_save, name="sifo_next_skills_save"),
    path("skills/delete/", views.skills_delete, name="sifo_next_skills_delete"),
    path("system/", views.system_status, name="sifo_next_system"),
    path("voice/", views.voice_status, name="sifo_next_voice"),
    path("voice/tts/", views.voice_tts, name="sifo_next_voice_tts"),
    path("voice/stt/", views.voice_stt, name="sifo_next_voice_stt"),
    path("voice/audio/<str:audio_id>/", views.voice_audio, name="sifo_next_voice_audio"),
    path("chat/", views.chat, name="sifo_next_chat"),
    path("conversations/", views.conversations, name="sifo_next_conversations"),
    path("conversations/<str:conversation_id>/", views.conversation_history, name="sifo_next_conversation_history"),
    path("conversations/<str:conversation_id>/delete/", views.conversation_delete, name="sifo_next_conversation_delete"),
    path("collaborator/", views.collaborator_start, name="sifo_next_collaborator_start"),
    path("collaborator/sessions/", views.collaborator_sessions, name="sifo_next_collaborator_sessions"),
    path("collaborator/<str:session_id>/", views.collaborator_status, name="sifo_next_collaborator_status"),
    path("collaborator/<str:session_id>/pause/", views.collaborator_pause, name="sifo_next_collaborator_pause"),
    path("collaborator/<str:session_id>/resume/", views.collaborator_resume, name="sifo_next_collaborator_resume"),
    path("collaborator/<str:session_id>/stop/", views.collaborator_stop, name="sifo_next_collaborator_stop"),
]
