# Preparation workspace

A candidate can name their Camrity agent, keep a Google Sheet alongside their applications and review recruiting mail in the dashboard. For example, Rowan can match an interview invitation to an application, show an unread notification, open the original Gmail thread and link directly to that role’s interview rehearsal. A workbook sync puts the latest mail update beside the application’s submission status.

## Connect a profile

For web sign-in, connect Drive, Sheets or Gmail in Study Desk and enable the features in Workspace. [Google web account setup](study-desk.md)

### Desktop pairing in local mode

1. Create a Camrity profile using the email address of the Gmail account you intend to connect. In Google Cloud, enable **Gmail API** and **Google Sheets API**, configure OAuth consent and download a **Desktop app** client JSON. If the consent screen is in testing, add the account as a test user. Keep the downloaded file outside the repository. [Google desktop OAuth guide](https://developers.google.com/identity/protocols/oauth2/native-app)
2. Start Camrity using the [project setup guide](../README.md). For Compose on Linux, create the credential directories as your own user before starting the containers. The API mounts only the pairing directory, and the worker mounts the credential directory read-only.

   ```bash
   install -d -m 700 ~/.config/camrity/google/pairing ~/.config/camrity/google/tokens
   ```

3. On the computer where you open your browser, run the following from the repository with the Python environment active. Replace `7` and the client file path. The helper looks up the profile using the local API, opens Google consent, and verifies the signed-in Gmail address. Compose users can run the helper in a host Python environment with `google-auth-oauthlib` and `requests` installed.

   ```bash
   python -m src.workspace.google --user 7 --client /private/path/desktop-client.json
   ```

4. Open **Workspace**, paste the private pairing key printed by the helper, and choose **Pair this tab**. Give the agent a name and save its preferences. The key is specific to the profile and stays in that tab’s session storage. **Lock this tab** clears it. Running consent again issues a new key and invalidates the previous one.
5. Compose starts the worker after the migrated API becomes healthy. For a direct install, apply `python -m alembic upgrade head` and run `python -m src.workspace.worker` in its own process. `--once` processes one pass for diagnostics. The dashboard can be closed while the worker runs.

The helper requests Gmail read-only, Gmail send and Google Sheets access. Refresh credentials are saved under `~/.config/camrity/google/tokens`; the API verifies hashes under `pairing`. Set `CAMRITY_GOOGLE_TOKENS` to the same absolute host directory for the helper and deployment if using a custom location. Use the trusted local deployment described in the README. Other Camrity profile and application endpoints retain their existing local access model.

## Prepare in Google Sheets

Create or choose an editable workbook. Paste its URL into **Preparation workbook**, save and select **Sync now**. Enable automatic sync for a refresh approximately every five minutes while the worker is running.

| Tab | What it contains | What you can customize |
| --- | --- | --- |
| **Camrity Jobs** | Application ID, company, role, submission status and latest matched mail category | Colors, fonts and other formatting. Sync replaces the values in A–E below the header. Keep these five columns in their original order. |
| **Camrity Prep** | An application-ID dropdown and lookup columns for company, submission and mail update | Next actions, practice notes, links to Google Docs or interview resources, and additional columns or tabs. Camrity initializes this sheet only on first sync. |

Pick an application ID on each preparation row. The lookup uses that stable ID, so a change in the jobs list leaves your notes attached to the same application. Status flows **from Camrity to Sheets**. An interview email changes the mail-update column while the submission column continues to reflect the application tracker.

The first sync creates both tabs, applies frozen headers and formatting, and labels the source tab with developer metadata. A name collision with an existing unowned tab stops the operation. Later syncs locate the source by metadata and refresh only managed values. Jobs with text beginning with an equals sign are written as strings. A single Sheets batch applies each refresh. [Google Sheets batch updates](https://developers.google.com/workspace/sheets/api/guides/batchupdate)

## Mail and replies

The worker scans Inbox messages from the last 24 hours on enable, then advances a saved time cursor. After downtime it catches up in windows of up to one day. It reads headers and a snippet, matches the company name against the profile’s tracked jobs, and uses the role title to resolve multiple matches. Ambiguous matches and unrecognized wording are skipped. Rules recognize English-language interview, offer, rejection, receipt and action-request messages. No language-model provider receives the mail.

Matched messages appear in the recruiting inbox. The unread count is visible in dashboard navigation while a paired tab is open. Opening the original thread lets the candidate see the full context before approving a reply. Notifications persist in Camrity while the dashboard is closed.

| Reply state | Meaning |
| --- | --- |
| `none` | Informational message or no usable reply address. |
| `review` | A suggested acknowledgement is editable. **Approve and send** queues the exact text for the displayed recipient. |
| `auto_queued` | The candidate configured an exact sender address. A new message from that address requests confirmation of receipt, the reply address matches and the domain passes the Gmail authentication check. Only the fixed acknowledgement is queued. Offer or commitment language stays in review, and a thread Camrity already answered requires review for further replies. |
| `queued` | A candidate-approved reply is waiting for the worker. |
| `sent` | Gmail accepted the reply in the original thread. |
| `check_sent` | Delivery was claimed but the outcome is unconfirmed. Inspect Gmail Sent before sending anything manually. |

Pausing mail monitoring returns queued replies to review. Changing the trusted sender withdraws queued auto-acknowledgements. A send already claimed by a worker may finish. The fixed acknowledgement confirms receipt only. Scheduling commitments, requested documents and offer decisions need candidate-written or candidate-approved text. Threaded replies include the Gmail thread ID and RFC reply headers. [Gmail threading requirements](https://developers.google.com/workspace/gmail/api/guides/threads)

## Architecture and recovery

```mermaid
flowchart LR
    UI[Paired dashboard] --> API[FastAPI workspace routes]
    API --> DB[(Preferences and inbox updates)]
    Worker[Polling worker] --> DB
    Worker -->|scan and send| Gmail[Gmail API]
    Worker -->|batch update| Sheets[Sheets API]
    UI -->|edit notes| Sheets
    Desktop[Desktop OAuth helper] -->|refresh credential| Worker
    Desktop -->|pairing key| UI
```

The worker processes mail, replies and Sheets separately. Each scan commits its cursor and notifications together. A per-profile lock serializes work, and a unique profile/message constraint deduplicates repeat scans. The worker durably claims a reply before calling Gmail. After a timeout or crash it leaves the claim for inspection, which prevents a retry from sending a second copy. Workbook retries replace the same source snapshot.

The database stores matched message subjects, addressing and thread identifiers, classifications, reviewed reply text and delivery state. Full message bodies and attachments stay in Gmail. A queued sync with no progress means the worker may be stopped. A Google 403 can indicate missing consent, a disabled API or a workbook the connected user cannot edit. Reconnect through the helper after revoked consent. To disconnect entirely, pause monitoring and automatic sync, clear the selected workbook, and revoke Camrity’s grant in the Google account.

Implementation lives in [the worker and Google adapters](../src/workspace), [workspace routes](../src/api/routes/workspace.py), and [the dashboard](../frontend/src/pages/WorkspacePage.jsx). [Integration tests](../tests/test_workspace.py) exercise PostgreSQL, reply races and sheet ownership with a Google test double.
