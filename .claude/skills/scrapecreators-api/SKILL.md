---
name: scrapecreators-api
description: Retrieve a YouTube short video list or transcript with the user’s own account.
---

Offline path: use a CSV or supplied transcript. Live path: check https://docs.scrapecreators.com for current prices and parameters first. After explicit credit approval use python3 scripts/fetch.py shorts HANDLE list.json --approved or python3 scripts/fetch.py transcript VIDEO_URL transcript.json --approved. Keep credentials in the environment. Never print them. Inspect the returned JSON and convert only title, integer views and URL into CSV. Keep IDs out of the public brief unless they are public video links. Log each request, remaining credits and errors. Avoid repeat calls by using the saved file.
