# PakBeacon Media — corrected automatic news publisher

This project checks Pakistan-focused RSS feeds every 15 minutes and publishes new headlines plus links to the original publisher on your Blogger site. It is designed to run on GitHub Actions, so your laptop does not need to stay on.

## What this version does

- Runs every 15 minutes using the `Asia/Karachi` timezone, and can also be started manually.
- Reads Urdu and English feeds; original headlines stay in their source language.
- Uses Pakistan-focused feeds, including Pakistan, politics, cricket, entertainment/movies and business sections.
- Adds Blogger labels such as Politics, Sports, Entertainment, Business, Urdu/English and source.
- Remembers successfully published URLs in `published.json` to prevent repeat posts.
- Publishes headline + publisher/source link only. It does not copy full articles or images, and it does not translate between Urdu and English.

## IMPORTANT: Upload the contents to the repository ROOT

The workflow file must be at `.github/workflows/news.yml` from the top level of your GitHub repository. Do not leave this project nested inside another folder. Extract this ZIP and upload **all the files and folders inside it** to the top level of:

`https://github.com/pakbeaconmedia-code/pakbeacon-news-engine`

After upload, your repository should show this structure:

```text
pakbeacon-news-engine/
├── .github/
│   └── workflows/
│       └── news.yml
├── feeds.json
├── main.py
├── published.json
├── requirements.txt
├── requirements-token.txt
├── get_refresh_token.py
├── GET_TOKEN_WINDOWS.bat
└── README.md
```

The old `PakBeacon_AutoNews_Starter` folder can be deleted after the root-level files are uploaded. Do not upload the downloaded Google `client_secret.json` file.

## Part 1 — Google Cloud and Blogger API

Use **Personal mode** because this automation is for your own Blogger account. This mode authorizes only the Google Account that creates it, does not require OAuth verification, and is not subject to the 7-day test-user refresh-token expiry. The choice is permanent for that Cloud project, so make sure you are signed into the same Google Account that owns your Blogger blog before creating it.

1. Sign in at https://console.cloud.google.com/ using the same Google Account that owns your Blogger blog.
2. Open the Google Auth Platform Personal mode setup page: https://console.cloud.google.com/auth/overview/personal
3. On that page, choose **Create a new Personal mode project** (or select an existing Personal mode project). Do not create an External/Testing project first.
4. For **Application type**, choose **Desktop app**. Continue and accept the terms.
5. When the client is created, copy the **Client ID** and **Client secret**, or choose **Download JSON**. Keep this file private. If you close the dialog before saving the full secret, you may need to create a new client secret.
6. In the same Cloud project, open **APIs & Services → Library**, search for **Blogger API v3**, open it and click **Enable**. If the API does not appear enabled automatically, enable it manually.
7. Confirm you created the Personal mode app while signed into the Google Account that owns your Blogger blog. A Personal mode app cannot be authorized by a different Google Account.

Official Google references:
- Personal mode and its limits: https://support.google.com/cloud/answer/15544987
- Blogger API setup: https://developers.google.com/blogger/docs/3.0/getting_started
- Blogger post creation and required OAuth scope: https://developers.google.com/blogger/docs/3.0/reference/posts/insert
- OAuth refresh-token behaviour: https://developers.google.com/identity/protocols/oauth2

## Part 2 — Create your refresh token on Windows

1. Install Python 3 from https://www.python.org/downloads/windows/ if it is not already installed. During setup, tick **Add Python to PATH**.
2. Make sure `client_secret.json` is in this folder beside `GET_TOKEN_WINDOWS.bat`.
3. Double-click `GET_TOKEN_WINDOWS.bat`. A browser window will open. Select the Google account that owns your blog and allow Blogger access.
4. The black window will display a long refresh token. Copy it. Treat it like a password. Do not post it in chat and do not upload it as a file to GitHub.

The helper requests offline access and asks for consent so Google returns a refresh token. Personal mode is intended only for the Google Account that created the app.

## Part 3 — Find your Blogger Blog ID

1. Open https://www.blogger.com/ and select `PakBeacon Media`.
2. Open the **Posts** page.
3. Look at the browser address. It will resemble `https://www.blogger.com/blog/posts/1234567890123456789`.
4. Copy only the long number at the end. That is your `BLOGGER_BLOG_ID`.

Google help: https://support.google.com/blogger/answer/41386

## Part 4 — Add the four GitHub Secrets

Open the repository:
https://github.com/pakbeaconmedia-code/pakbeacon-news-engine

1. Click **Settings**.
2. In the left menu, open **Secrets and variables → Actions**.
3. Click **New repository secret** and create each of these four secrets, one by one. The name must match exactly:

| Secret name | Value to paste |
|---|---|
| `BLOGGER_BLOG_ID` | The long numeric Blog ID from Part 3 |
| `GOOGLE_CLIENT_ID` | Client ID shown in/downloaded OAuth Desktop client JSON |
| `GOOGLE_CLIENT_SECRET` | Client secret shown in/downloaded OAuth Desktop client JSON |
| `GOOGLE_REFRESH_TOKEN` | Refresh token printed by the Windows helper |

Do not add quotation marks or spaces around the values. Never put these values in `main.py`, `feeds.json`, README, or any public file.

## Part 5 — Enable and test GitHub Actions

1. Open the repository's **Actions** tab.
2. If GitHub asks, click **I understand my workflows, go ahead and enable them**.
3. Open **PakBeacon Auto News Publisher** in the left workflow list.
4. Click **Run workflow → Run workflow** to test it immediately.
5. Open the new run. A successful run should show lines beginning with `PUBLISHED:` or `No new Pakistan news items`.
6. Open your Blogger site and check whether a post appeared.
7. Once this manual test succeeds, the schedule will continue automatically every 15 minutes. The laptop can be shut down.

GitHub's scheduled runs can be delayed during heavy load, so 15 minutes is the target interval, not a guaranteed exact delivery time. Scheduled workflows run from the default branch. Public repositories may have scheduled workflows disabled after 60 days without repository activity.

## Feed editing and limits

- Edit `feeds.json` to add/remove RSS sources. Use official RSS/Atom URLs from publishers.
- Edit `KEYWORDS` inside `main.py` to improve category labels.
- `MAX_POSTS_PER_RUN` defaults to 10; the workflow sets it to 10. Increase carefully if your feeds publish many items.
- The first run may catch up on older items in batches of 10; it publishes oldest unseen items first.
- A feed may stop working or change format; check the Actions log periodically.
- The keyword category is a simple rule-based label, not an AI fact-check or importance ranking. Always check sensitive news, allegations, crime and political stories at the original publisher.
- Check each publisher's terms before enabling its feed. Credit and a source link do not automatically grant republication permission. This version avoids copying article text and images: it posts the headline, publisher and original link. Remove any feed whose terms do not permit your intended use, or obtain permission.
- Urdu and English are both supported as incoming languages. Automatic translation is not included.

## Troubleshooting

- **No workflow appears in Actions:** confirm `.github/workflows/news.yml` is at the repository root and on the default branch (`main`).
- **`Missing one or more GitHub Actions secrets`:** one of the four secret names/values is missing or misspelled.
- **Google `invalid_grant`:** refresh token may have been revoked or otherwise expired. Re-run the token helper and replace `GOOGLE_REFRESH_TOKEN`.
- **Blogger 403 / insufficient permissions:** enable Blogger API v3 and generate the token using the Google account that owns the blog with the Blogger scope.
- **Blogger 404:** check the numeric Blog ID carefully.
- **No new posts:** the feeds may have no unseen items; inspect the run log for feed errors.

This is a starter automation and is not activated until you complete the setup and a manual workflow run succeeds.
