# Demo Recording Notes

Date: 2026-05-01

## Requested outcome

Requested artifact:

- laptop happy-path demo recording after deployment

## Result

A real video recording was **not** produced in this environment.

## Why recording was blocked

- `ffmpeg` is not installed on this machine
- `psr.exe` exists, but failed to initialize with error `0xc0000142`
- the in-app browser automation runtime could not open the external deployed preview for visual capture because it failed to start its local app-server helper

Because of that, returning a fake video or a stitched pseudo-recording would have been misleading.

## Honest fallback

Use this manual happy-path demo checklist on a laptop:

1. Open the public preview:
   - `https://frontend-amber-three-62.vercel.app`
2. Show the `Life²?` branding and the About Us footer.
3. Show that the preview is mobile-friendly and publicly reachable.
4. Explain that the public preview is UI-only because no public backend is hosted yet.
5. Open the local validated workflow if you want to demonstrate real scraping:
   - start backend with `powershell -NoProfile -ExecutionPolicy Bypass -File .\start-server.ps1`
   - open `http://127.0.0.1:8000/`
   - select a role
   - click `Start Curation`
   - show the running state
   - show the completed or degraded state
   - click `Download Excel`

## Suggested demo script

- “This is Life²?, a finance job discovery assistant.”
- “The public URL shows the branded, mobile-friendly shell.”
- “The real scraping workflow has been validated locally against LinkedIn public results.”
- “To make this work fully from mobile, the next step is a public backend.”

## Related validation docs

- `docs/WEBSITE_LOCAL_WORKFLOW_VALIDATION.md`
- `docs/DEPLOYMENT_NOTES.md`
