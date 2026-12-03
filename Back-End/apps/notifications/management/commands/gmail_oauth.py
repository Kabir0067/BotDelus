"""Obtain a Gmail API refresh token (only needed for EMAIL_PROVIDER=gmail_api).

Usage:
    python manage.py gmail_oauth
Add http://localhost:8765/ as an authorized redirect URI of your Google OAuth client first.
"""
import http.server
import threading
import urllib.parse
import webbrowser

import httpx
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

REDIRECT = "http://localhost:8765/"
SCOPE = "https://www.googleapis.com/auth/gmail.send"


class Command(BaseCommand):
    help = "Run a local OAuth flow and print GMAIL_API_REFRESH_TOKEN"

    def handle(self, *args, **options):
        client_id, secret = settings.GMAIL_API_CLIENT_ID, settings.GMAIL_API_CLIENT_SECRET
        if not client_id or not secret:
            raise CommandError("Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET (or GMAIL_API_*) in .env first.")
        captured = {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                captured["code"] = (query.get("code") or [""])[0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write("<h2>BotDelus: done. You can close this tab.</h2>".encode())

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("localhost", 8765), Handler)
        thread = threading.Thread(target=server.handle_request, daemon=True)
        thread.start()
        url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
            "client_id": client_id, "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPE,
            "access_type": "offline", "prompt": "consent",
        })
        self.stdout.write(f"Open this URL and sign in with the sender Gmail account:\n{url}\n")
        webbrowser.open(url)
        thread.join(timeout=300)
        server.server_close()
        if not captured.get("code"):
            raise CommandError("No authorization code received.")
        response = httpx.post("https://oauth2.googleapis.com/token", data={
            "code": captured["code"], "client_id": client_id, "client_secret": secret,
            "redirect_uri": REDIRECT, "grant_type": "authorization_code",
        }, timeout=20)
        if response.status_code != 200:
            raise CommandError(f"Token exchange failed: {response.text}")
        token = response.json().get("refresh_token")
        self.stdout.write(self.style.SUCCESS(f"\nGMAIL_API_REFRESH_TOKEN={token}\nEMAIL_PROVIDER=gmail_api\n"))
