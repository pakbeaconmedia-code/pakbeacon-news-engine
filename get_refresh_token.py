"""Run locally on your Windows computer to create a Blogger OAuth refresh token.

Keep client_secret.json private. Never upload it to GitHub or send it in chat.
"""

import json
import os
import sys

try:
    from google_auth_oauthlib.flow import InstalledAppFlow
except ImportError:
    print("Missing package. Run: py -m pip install -r requirements-token.txt")
    sys.exit(1)

CLIENT_FILE = "client_secret.json"
SCOPES = ["https://www.googleapis.com/auth/blogger"]

if not os.path.isfile(CLIENT_FILE):
    print("ERROR: client_secret.json not found.")
    print("Put the downloaded Google OAuth Desktop-app JSON in this folder and rename it client_secret.json.")
    sys.exit(1)

try:
    flow = InstalledAppFlow.from_client_secrets_file(CLIENT_FILE, scopes=SCOPES)
    credentials = flow.run_local_server(host="localhost", port=0, access_type="offline", prompt="consent")
    if not credentials.refresh_token:
        print("Google did not return a refresh token. Remove this app's access from your Google Account and run again, or create a new OAuth client.")
        sys.exit(2)
    print("\nSUCCESS — copy the REFRESH TOKEN below into GitHub Secret GOOGLE_REFRESH_TOKEN.\n")
    print(credentials.refresh_token)
    print("\nDo NOT share this value, paste it into a public file, or commit it to GitHub.")
except Exception as exc:
    print(f"OAuth failed: {exc}")
    sys.exit(3)
