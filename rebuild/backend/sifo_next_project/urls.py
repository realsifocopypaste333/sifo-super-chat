from django.contrib.auth import views as auth_views
from django.urls import include, path
from django.views.decorators.csrf import ensure_csrf_cookie
from django.shortcuts import render
from django.contrib.auth import logout
from django.http import HttpResponseRedirect
from django.views.decorators.http import require_POST

from .views import app_index, frontend_asset


@require_POST
def logout_view(request):
    logout(request)
    return HttpResponseRedirect("/accounts/login/")


urlpatterns = [
    path("accounts/login/", auth_views.LoginView.as_view(template_name="login.html"), name="login"),
    path("accounts/logout/", logout_view, name="logout"),
    path("api/next/", include("sifo_next.urls")),
    path("assets/<path:asset_path>", frontend_asset, name="frontend_asset"),
    path("", app_index, name="app_index"),
]
