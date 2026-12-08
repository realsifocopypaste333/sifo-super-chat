"""End-to-end smoke test for Node gateway, Django session auth, and local assets."""
from __future__ import annotations

import http.cookiejar
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
NODE_SERVER = ROOT / "node" / "server.mjs"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def request(opener, url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    return opener.open(req, timeout=5)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="sifo-next-node-smoke-") as temp:
        state = Path(temp)
        public_port, backend_port = free_port(), free_port()
        base = f"http://127.0.0.1:{public_port}"
        env = os.environ.copy()
        env.update({
            "PYTHONPATH": str(BACKEND),
            "DJANGO_SETTINGS_MODULE": "sifo_next_project.settings",
            "SIFO_NEXT_STATE_DIR": str(state),
            "SIFO_NEXT_DB_PATH": str(state / "sifo-next.sqlite3"),
            "SIFO_NEXT_DATA_DIR": str(state / "data"),
            "SIFO_NEXT_PORT": str(public_port),
            "SIFO_NEXT_BACKEND_PORT": str(backend_port),
            "SIFO_NEXT_BIND_HOST": "127.0.0.1",
            "SIFO_NEXT_PYTHON": sys.executable,
            "DJANGO_ALLOWED_HOSTS": "127.0.0.1,localhost",
            "DJANGO_DEBUG": "0",
        })
        subprocess.run(
            [sys.executable, str(BACKEND / "manage.py"), "migrate", "--noinput"],
            cwd=ROOT, env=env, check=True, stdout=subprocess.DEVNULL,
        )
        create_user = (
            "from django.contrib.auth import get_user_model; "
            "U=get_user_model(); U.objects.filter(username='sifo-smoke').delete(); "
            "U.objects.create_user('sifo-smoke', password='SifoSmoke-Only-For-CI-2026')"
        )
        subprocess.run(
            [sys.executable, str(BACKEND / "manage.py"), "shell", "-c", create_user],
            cwd=ROOT, env=env, check=True, stdout=subprocess.DEVNULL,
        )

        node = subprocess.Popen(
            ["node", str(NODE_SERVER)], cwd=ROOT, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if node.poll() is not None:
                    output = node.stdout.read() if node.stdout else ""
                    raise AssertionError(f"Node gateway exited during startup: {output}")
                try:
                    with request(opener, base + "/healthz") as response:
                        health = json.loads(response.read())
                    if health.get("ok") and health.get("backend"):
                        break
                except (OSError, urllib.error.URLError):
                    time.sleep(0.2)
            else:
                raise AssertionError("Node gateway health check timed out")

            # Anonymous users must be redirected to Django's login page.
            with request(opener, base + "/") as response:
                assert "/accounts/login/" in response.geturl(), response.geturl()
                login_html = response.read().decode("utf-8")
            token_match = re.search(
                r'name="csrfmiddlewaretoken" value="([^"]+)"', login_html
            )
            assert token_match, "Django login form did not expose its CSRF token"

            form = urllib.parse.urlencode({
                "username": "sifo-smoke",
                "password": "SifoSmoke-Only-For-CI-2026",
                "csrfmiddlewaretoken": token_match.group(1),
                "next": "/",
            }).encode()
            with request(opener, base + "/accounts/login/", form, {
                "Content-Type": "application/x-www-form-urlencoded",
                "Referer": base + "/accounts/login/",
            }) as response:
                html = response.read().decode("utf-8")
                assert response.geturl() == base + "/", response.geturl()
                assert "NEURAL WORKSPACE" in html

            script_match = re.search(r'src="(/assets/[^"]+\.js)"', html)
            style_match = re.search(r'href="(/assets/[^"]+\.css)"', html)
            assert script_match and style_match, "Built frontend assets are missing from index.html"
            with request(opener, base + script_match.group(1)) as response:
                js = response.read()
                assert response.status == 200 and len(js) > 1_000
                assert "javascript" in response.headers.get("Content-Type", "")
            with request(opener, base + style_match.group(1)) as response:
                css = response.read()
                assert response.status == 200 and len(css) > 1000

            # Every generated JS chunk must be reachable through the authenticated Node server.
            js_assets = sorted((ROOT / "frontend" / "dist" / "assets").glob("*.js"))
            assert len(js_assets) >= 2, "Babylon bundle was not split into local chunks"
            babylon_scene = [asset for asset in js_assets if "reactor-shell" in asset.read_text(errors="ignore")]
            assert babylon_scene, "Local Babylon reactor scene is missing from the bundle"
            for asset in js_assets:
                with request(opener, base + "/assets/" + asset.name) as response:
                    body = response.read()
                    assert response.status == 200 and len(body) == asset.stat().st_size, asset.name

            with request(opener, base + "/api/next/session/") as response:
                session = json.loads(response.read())
                assert session == {"authenticated": True}

            csrf_cookie = next((cookie.value for cookie in jar if cookie.name == "csrftoken"), "")
            assert csrf_cookie, "CSRF cookie missing after login"
            with request(opener, base + "/accounts/logout/", b"", {
                "X-CSRFToken": csrf_cookie,
                "Referer": base + "/",
            }) as response:
                assert "/accounts/login/" in response.geturl(), response.geturl()
            with request(opener, base + "/") as response:
                assert "/accounts/login/" in response.geturl(), response.geturl()

            print("PASS: Node gateway, Django login/session, private static assets, API proxy, CSRF logout.")
        finally:
            node.terminate()
            try:
                node.wait(timeout=8)
            except subprocess.TimeoutExpired:
                node.kill()
                node.wait(timeout=3)
            if node.stdout:
                node.stdout.close()


if __name__ == "__main__":
    main()
