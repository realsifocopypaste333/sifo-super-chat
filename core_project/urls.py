# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - core_project/urls.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
from django.urls import path, include
from django.contrib import admin

from brain_app import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    path("", views.index, name="index"),
    path("api/chat/", views.api_chat, name="api_chat"),
    path("api/chat/stop/", views.api_chat_stop, name="api_chat_stop"),
    path("api/peta/", views.api_peta, name="api_peta"),
    path("api/sync/", views.api_sync, name="api_sync"),
    path("api/tambah/", views.api_tambah, name="api_tambah"),
    path("api/git-log/", views.api_git_log, name="api_git_log"),
    path("api/catatan/", views.api_catatan, name="api_catatan"),
    path("api/konfig/", views.api_konfig, name="api_konfig"),
    path("api/provider/test/", views.api_provider_test, name="api_provider_test"),
    path("api/skill/", views.api_skill, name="api_skill"),
    path("api/skill/simpan/", views.api_skill_simpan, name="api_skill_simpan"),
    path("api/skill/hapus/", views.api_skill_hapus, name="api_skill_hapus"),
    path("api/skill/run/", views.api_skill_run, name="api_skill_run"),
    path("api/skill/sync/", views.api_skill_sync, name="api_skill_sync"),
    path("api/skill/log/", views.api_skill_log, name="api_skill_log"),
    path("api/skill/contoh/", views.api_skill_contoh, name="api_skill_contoh"),
    path("api/cli/", views.api_cli, name="api_cli"),
    path("api/file/", views.api_file, name="api_file"),
    path("api/file/upload/", views.api_file_upload, name="api_file_upload"),
    path("api/file/download/", views.api_file_download, name="api_file_download"),
    path("api/file/preview/", views.api_file_preview, name="api_file_preview"),
    path("api/file/hapus/", views.api_file_hapus, name="api_file_hapus"),
    path("api/suara/status/", views.api_suara_status, name="api_suara_status"),
    path("api/suara/voices/", views.api_suara_voices, name="api_suara_voices"),
    path("api/suara/voices/catalog/", views.api_suara_voice_catalog, name="api_suara_voice_catalog"),
    path("api/suara/voices/download/", views.api_suara_voice_download, name="api_suara_voice_download"),
    path("api/suara/voices/save/", views.api_suara_voice_save, name="api_suara_voice_save"),
    path("api/suara/voices/delete/", views.api_suara_voice_delete, name="api_suara_voice_delete"),
    path("api/suara/tts/", views.api_suara_tts, name="api_suara_tts"),
    path("api/suara/karaoke/", views.api_suara_karaoke, name="api_suara_karaoke"),
    path("api/suara/stt/", views.api_suara_stt, name="api_suara_stt"),
    path("api/debat/otak/", views.api_debat_otak, name="api_debat_otak"),
    path("api/debat/mulai/", views.api_debat_mulai, name="api_debat_mulai"),
    path("api/debat/hentikan/", views.api_debat_hentikan, name="api_debat_hentikan"),
    path("api/debat/status/", views.api_debat_status, name="api_debat_status"),
    path("api/debat/riwayat/", views.api_debat_riwayat, name="api_debat_riwayat"),
    path("api/stats/", views.api_stats, name="api_stats"),
    path("api/shutdown/", views.api_shutdown, name="api_shutdown"),
    path("api/chat/history/", views.api_chat_history, name="api_chat_history"),
    path("api/chat/history/<str:conversation_id>/", views.api_chat_conversation_detail, name="api_chat_conversation_detail"),
    path("api/chat/history/<str:conversation_id>/delete/", views.api_chat_conversation_delete, name="api_chat_conversation_delete"),
    path("api/chat/upload/", views.api_chat_upload, name="api_chat_upload"),
    path("api/ollama/manager/", views.api_ollama_manager, name="api_ollama_manager"),
    path("api/ollama/pull/", views.api_ollama_pull, name="api_ollama_pull"),
    path("api/ollama/pull/status/", views.api_ollama_pull_status, name="api_ollama_pull_status"),
    path("api/ollama/delete/", views.api_ollama_delete, name="api_ollama_delete"),
    path("api/ollama/show/", views.api_ollama_show, name="api_ollama_show"),
    path("api/models/", views.api_models, name="api_models"),
    path("api/set-model/", views.api_set_model, name="api_set_model"),
]
