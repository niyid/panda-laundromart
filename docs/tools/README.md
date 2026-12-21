# Regenerating the docs

`docs/index.html`, `docs/screenshots/` and `docs/media/` are generated from a seeded demo shop.

1. Install Odoo 20 and the module on a fresh database with Nigerian accounting: `-i panda_laundry,l10n_ng`.
2. Seed it: `odoo-bin shell -d panda_demo < docs/tools/seed_demo.py` (placeholder keys only; creates `admin`/`admin`).
3. Capture screens with headless Chromium (Playwright): `node docs/tools/capture.mjs` (edit the `act` action ids and ports at the top to match your database; use `from to` arguments to capture a range, and `DRY=1` to rebuild captions only).
4. `python3 docs/tools/build_video.py docs` (needs ffmpeg and Pillow) writes `media/panda-tour.mp4` and `.gif`.
5. `python3 docs/tools/build_docs.py docs` rewrites `index.html`.

Only demo data appears in the screenshots. Check them by eye before publishing: the settings screen must list only `panda_laundry.*` keys.
