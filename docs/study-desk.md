# Study Desk and Google sign-in

A candidate signs in with Google, opens **Study Desk**, and enters a public coding handle. The desk shows the accepted questions it imported, filters completed questions out of the topic suggestions and gives the candidate a notebook for each topic. Drive, Sheets and Gmail have separate controls from sign-in.

## Configure Google for a deployment

1. In Google Cloud, configure the OAuth consent screen and create a **Web application** OAuth client. Register the exact backend callback, for example `http://localhost:8000/auth/google/callback`. Add test users while the project is in testing. Enable the Google Drive and Google Sheets APIs for workbooks, and the Gmail API for the recruiting agent. [Google web-server OAuth](https://developers.google.com/identity/protocols/oauth2/web-server)
2. Set `AUTH_MODE=google`, `GOOGLE_WEB_CLIENT_ID`, `GOOGLE_WEB_CLIENT_SECRET`, `GOOGLE_CALLBACK_URL`, and `FRONTEND_ORIGIN` in the backend environment. Use the frontend's exact origin without a trailing slash. Generate a persistent `GOOGLE_TOKEN_KEY` with the command below. Provide the same key and client settings to the API and workspace worker. Keep the key in a secret store and include it in the deployment recovery plan.
3. For hosted use, set `APP_ENV=production`, use HTTPS and put the UI and API on the same site, such as `app.example.com` and `api.example.com`. Configure `VITE_API_BASE_URL` when building the frontend. Configure access logs to omit the query string on the OAuth callback. Review Google's publishing and verification requirements for the scopes the public application requests. [OAuth production readiness](https://developers.google.com/identity/protocols/oauth2/production-readiness/overview)
4. For live video search, enable **YouTube Data API v3** and set a server-side `YOUTUBE_API_KEY` restricted to that API. A verified video walkthrough for each topic is bundled for installations without a key or when search is unavailable. Public searches use the topic name. [YouTube search API](https://developers.google.com/youtube/v3/docs/search/list)
5. Apply `python -m alembic upgrade head`. Start the API, dashboard and `python -m src.workspace.worker` using the repository setup. Compose handles the migration and worker. The default `AUTH_MODE=local` preserves the trusted-machine onboarding and desktop pairing flow.

```bash
python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

## What the user authorizes

| Action | Access | Result |
| --- | --- | --- |
| Continue with Google | OpenID, email and profile | Camrity identifies the account by Google's stable subject and starts a seven-day browser session. |
| Connect Drive and Sheets | Drive files created or opened with the app, plus spreadsheet access | Create a workbook in the user's Drive or paste an existing editable spreadsheet in Workspace. |
| Connect Gmail | Read mail and send messages | The candidate can enable monitoring in Workspace and set reply preferences. |
| Import a coding handle | Public submission history | The handle is selected by the user. The connection does not establish ownership of a judge account. |

The API binds additional permissions to the same signed-in Google subject and checks the scopes Google actually returned. Session cookies are HTTP-only. PostgreSQL stores session digests and encrypted refresh tokens. Existing local profiles can link automatically when Google is authoritative for the verified email address. Address collisions or non-authoritative legacy matches require operator review. Workspace automation on a newly linked legacy profile starts paused.

**Disconnect** removes that feature's stored credential and stops its queued automation. Users can revoke the entire Google-side authorization from their Google account. Signing out ends the browser session. Background actions that the candidate enabled continue until paused or disconnected. [Manage Google connections](https://myaccount.google.com/connections)

## Coding history and recommendations

| Platform | Import behavior |
| --- | --- |
| LeetCode | Uses the public site's undocumented GraphQL interface for up to 20 recent accepted submissions. Repeated imports accumulate distinct problems. Private history and older solves outside that window may be absent. |
| Codeforces | Uses the official `user.status` method and the `OK` verdict. Each sync reads up to 200 submissions. **Import next page** walks older pages. After the last page, sync starts at the newest submissions again. [Codeforces API](https://codeforces.com/apiHelp/methods#user.status) |
| AtCoder | Uses the community AtCoder Problems submissions archive and the `AC` result. Each sync reads up to 500 submissions and resumes from the saved timestamp. An empty archive result can also mean the handle is unknown. [AtCoder Problems API](https://github.com/kenkoooo/AtCoderProblems/blob/master/doc/api.md) |

Each import merges by platform and problem ID. A successful handle replacement starts a new history for that platform. A failed import preserves the previous handle and results. Disconnecting a coding profile clears its imported history from Camrity. The displayed score counts distinct imported problems on each platform.

The initial collection covers arrays and hashing, binary search, graph traversal and dynamic programming. Each topic has a question from each judge. The desk filters imported solves and puts connected judges first. Video search caches results per topic for one hour per API process. Provider pacing is scoped to one API process; deployments with multiple replicas should coordinate their outbound coding-platform quotas.

## Notes and workbook sync

Save an edit in **Topic notebook**. Connect Drive and Sheets and select **Create preparation workbook**, or enter an existing workbook in **Workspace**. Select **Sync workbook**, or enable automatic sync in Workspace. Workspace displays worker errors and the last successful sync.

The worker updates three tabs in a single Sheets batch. **Camrity Jobs** contains job status, **Camrity Prep** is the candidate's editable job worksheet, and **Camrity Study** publishes the saved topic notes, suggested question links and featured video for each topic. Camrity writes note text as literal cell values. It recognizes managed tabs by developer metadata and rejects a conflicting name before changing the workbook. The Study Desk is the source for its four exported columns. Edits and extra columns in the separate Prep worksheet remain user-owned.

The existing Codex skill's live commands target the trusted local API. Its offline examples and saved skill-radar snapshots also work independently of a dashboard session.

## Company questions and GeeksforGeeks

Open **Preparation → Company questions** to search companies, filter by difficulty and time window, and sort by frequency, acceptance or title. Selecting a question opens LeetCode. The workbook download includes every company and time-window entry from the July 12, 2026 snapshot. A problem can appear in several windows. Share a filtered view by copying its URL.

The catalog comes from [snehasishroy’s company question CSVs](https://github.com/snehasishroy/leetcode-companywise-interview-questions/tree/e095c259cfd036e3ddb6886e84d7075c2faac477). To populate a new installation, apply the database migrations and run `python -m scripts.import_company_questions /path/to/checkout`. Add `--dry-run` to validate the CSVs and preview the unique question, company and entry counts before writing. The importer updates matching entries by company, window and problem ID. The downloadable workbook is a fixed snapshot. Company marks are bundled locally from LeetCode’s company directory and website favicons.

Study Desk also accepts public GeeksforGeeks handles. **Import solves** retrieves problem titles, direct GFG links and the submission dates available from GFG. The heatmap uses GFG’s displayed calendar date because the response omits a time zone.
