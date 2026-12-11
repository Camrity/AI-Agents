"""Google HTTP boundary. OAuth refresh credentials stay on the worker's filesystem."""

import argparse
import base64
import os
from email.message import EmailMessage

import requests
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials

from src.workspace.pairing import directory, issue_key, private_write

GMAIL = "https://gmail.googleapis.com/gmail/v1/users/me"
SHEETS = "https://sheets.googleapis.com/v4/spreadsheets"
SCOPES = [
    "https://www.googleapis.com/auth/" + s
    for s in ("gmail.readonly", "gmail.send", "spreadsheets")
]


def token_path(user_id):
    return directory() / "tokens" / f"profile-{int(user_id)}.json"


class GoogleWorkspace:
    def __init__(self, user, credentials=None):
        if credentials is not None:
            self.http = AuthorizedSession(credentials)
            self.email = user.email
            return
        credentials = Credentials.from_authorized_user_file(
            str(token_path(user.id)), SCOPES
        )
        self.http = AuthorizedSession(credentials)
        self.email = user.email
        try:
            profile = self.request("GET", GMAIL + "/profile")
        except Exception:
            self.http.close()
            raise
        if profile["emailAddress"].casefold() != user.email.casefold():
            self.http.close()
            raise ValueError(
                "Connect the Google account matching this Camrity profile."
            )

    def request(self, method, url, **kwargs):
        response = self.http.request(method, url, timeout=20, **kwargs)
        response.raise_for_status()
        return response.json()

    def inbox(self, since, until):
        # Freeze the time window while walking Gmail's page tokens. Leave read labels untouched.
        params = {
            "q": (
                f"after:{since-1} before:{until} "
                "{interview application applying employment offer availability assessment receipt "
                "candidates forward schedule please}"
            ),
            "labelIds": "INBOX",
            "maxResults": 100,
        }
        while True:
            page = self.request("GET", GMAIL + "/messages", params=params)
            for item in page.get("messages", []):
                yield item["id"]
            if not page.get("nextPageToken"):
                return
            params["pageToken"] = page["nextPageToken"]

    def message(self, message_id):
        return self.request(
            "GET",
            GMAIL + "/messages/" + message_id,
            params={
                "format": "full",
                "fields": "id,threadId,labelIds,internalDate,snippet,payload/headers",
            },
        )

    def send(self, update):
        reply = EmailMessage()
        reply["Auto-Submitted"] = "auto-replied"
        reply["From"] = self.email
        reply["To"] = update.recipient
        reply["Subject"] = (
            update.subject
            if update.subject.lower().startswith("re:")
            else "Re: " + update.subject
        )
        reply["In-Reply-To"] = reply["References"] = update.internet_id
        reply.set_content(update.reply_text)
        raw = base64.urlsafe_b64encode(reply.as_bytes()).decode("ascii")
        self.request(
            "POST",
            GMAIL + "/messages/send",
            json={"threadId": update.thread_id, "raw": raw},
        )


def main():
    """Run interactive consent once on the machine where the user opens their browser."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    parser = argparse.ArgumentParser(
        description="Connect a Google account to a Camrity profile"
    )
    parser.add_argument("--user", type=int, required=True)
    parser.add_argument(
        "--client", required=True, help="Google desktop OAuth client JSON file"
    )
    parser.add_argument(
        "--api", default=os.getenv("CAMRITY_API_URL", "http://localhost:8000")
    )
    args = parser.parse_args()
    # Using the local API lets desktop consent work when Postgres is inside Compose.
    response = requests.get(f"{args.api.rstrip('/')}/profile/{args.user}", timeout=10)
    response.raise_for_status()
    email = response.json()["email"]
    flow = InstalledAppFlow.from_client_secrets_file(
        args.client, scopes=SCOPES, autogenerate_code_verifier=True
    )
    credentials = flow.run_local_server(
        host="127.0.0.1", port=0, prompt="consent", login_hint=email
    )
    with AuthorizedSession(credentials) as session:
        response = session.get(GMAIL + "/profile", timeout=20)
        response.raise_for_status()
        if (
            response.json()["emailAddress"].casefold() != email.casefold()
            or not credentials.refresh_token
        ):
            parser.error(
                "Connect the profile's Gmail account and grant offline access."
            )
    private_write(token_path(args.user), credentials.to_json())
    key = issue_key(args.user)
    print(
        f"Google connected for profile {args.user}. Paste this private pairing key into the Workspace tab:"
    )
    print(key)


if __name__ == "__main__":
    main()
