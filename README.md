# Ahl-e-Sunnat Videos (GitHub Pages site)

Thumbnails, durations, channel avatars, sections, topic chips, an inline watch page and comments.
Videos are fetched from YouTube every hour by a GitHub Action.

## Setup (about 15 minutes, free)

1. **Upload**: create a GitHub repository and upload everything in this folder (keep the `.github` folder).
   Settings > Pages > Deploy from branch > `main` / root.
2. **YouTube API key**: Google Cloud Console > new project > enable "YouTube Data API v3" > Credentials > API key.
3. **Add the key**: repository Settings > Secrets and variables > Actions > New secret named `YT_API_KEY`.
   Then Actions > "Update videos" > Run workflow. Run it again each day for the first few days: the first
   runs look up channel ids (100 quota each) and download older videos a few pages at a time.
4. **Comments, feedback and suggestions** (optional, no sign-in for visitors): make a Google Sheet,
   Extensions > Apps Script, paste `apps-script/Code.gs`, Deploy > New deployment > Web app,
   Execute as: Me, Who has access: Anyone. Copy the URL into `config.js` (`API_URL`).
5. **Check channels**: open `channels.json`. Ids found by name search can be wrong for similar names;
   correct any by putting the right `"id": "UC..."` (from the channel's YouTube page). Names that
   could not be matched stay without an id.

## Notes
- Install on iPhone: Safari > Share > Add to Home Screen. On Android/desktop an "Install app" button appears.
- Topics are assigned from keywords in each title (see `TOPICS` in `scripts/update.py`). Edit them freely.
- Keep the repository public so the Action and Pages stay free.
