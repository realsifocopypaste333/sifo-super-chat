from pathlib import Path
from mimetypes import guess_type

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie


FRONTEND_DIST = settings.BASE_DIR / "frontend" / "dist"


@login_required(login_url="/accounts/login/")
@ensure_csrf_cookie
@never_cache
def app_index(request):
    index = FRONTEND_DIST / "index.html"
    if not index.is_file():
        raise Http404("Frontend belum dibangun. Jalankan npm run build di rebuild/frontend.")
    return FileResponse(index.open("rb"), content_type="text/html; charset=utf-8")


@login_required(login_url="/accounts/login/")
@never_cache
def frontend_asset(request, asset_path):
    root = (FRONTEND_DIST / "assets").resolve()
    target = (root / asset_path).resolve()
    if target.parent != root and root not in target.parents:
        raise Http404
    if not target.is_file() or target.is_symlink():
        raise Http404
    content_type = guess_type(target.name)[0] or "application/octet-stream"
    return FileResponse(target.open("rb"), content_type=content_type)
