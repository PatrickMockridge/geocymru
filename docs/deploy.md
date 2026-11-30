# Deployment

The site is a static build. The source lives on `main`; the built artifact is
published to the `gh-pages` branch and served by GitHub Pages at:

- map: `https://patrickmockridge.github.io/geocymru/`
- handbook: `https://patrickmockridge.github.io/geocymru/docs/`

The handbook is an mdBook built from `docs/` into `web/public/docs/`. Vite
copies it into `web/dist/docs/`, so one artifact contains both the map and the
book.

## One-time repository creation

Create an **empty public repository** named `geocymru` under the owner account.
Do not add a README, licence or `.gitignore`; the local commit already contains
them. This step is deliberately manual.

## Deploy

```bash
scripts/deploy_pages.sh
```

The script:

1. Refuses to run if `PatrickMockridge/geocymru` does not exist.
2. Refuses to run without mdBook.
3. Adds `origin` if needed and pushes `main`.
4. Runs `make site` with `VITE_BASE=/geocymru/`. `make site` cleans and builds
   the book into `web/public/docs/`, then builds the web client, which copies
   the book to `web/dist/docs/`.
5. Copies `web/dist` into a temporary orphan `gh-pages` branch, adds
   `.nojekyll`, commits and force-pushes it.
6. Sets the Pages source to the `gh-pages` branch root.

Override `OWNER`, `REPO` or `REMOTE` if the repository lives elsewhere:

```bash
OWNER=someone REPO=geocymru scripts/deploy_pages.sh
```

## Local development

```bash
make docs
cd web
npm run dev
```

The map is at `http://localhost:5173/` and the book at
`http://localhost:5173/docs/`. Vite serves `web/public/docs/` directly, so
rebuild the book after a docs change (`make docs`) or use `mdbook serve docs`
in a second terminal for live reload.

## Manual fallback

```bash
VITE_BASE=/geocymru/ make site
git push -u origin main

PAGES=$(mktemp -d)
cp -a web/dist/. "$PAGES"/
touch "$PAGES/.nojekyll"
cd "$PAGES"
git init -b gh-pages
git add -A
git commit -m "Deploy GeoCymru to GitHub Pages"
git remote add origin git@github.com:PatrickMockridge/geocymru.git
git push -f origin gh-pages
```

Then in the repository settings, set **Pages → Build and deployment → Source**
to **Deploy from a branch**, branch `gh-pages`, folder `/ (root)`.

## Generated paths

- `web/public/data/` — the published data contract.
- `web/public/docs/` — the built handbook.
- `web/dist/` — the complete Pages artifact.
- `book/` — legacy mdBook output; ignored and no longer used.

`docs-internal/` is tracked but is outside the mdBook source and is never
copied into the published artifact.

## AGPL section 13

The deployed map is built from this public source, and the application shows a
visible "Source code (AGPL-3.0-or-later)" link in the MapLibre attribution and
the sidebar footer. This is the section 13 offer of Corresponding Source.

Deploy a build of this repository, not an unpublished fork. If the deployment
is built from a different source tree, that tree must also be public and the
source link must point to it.

## Notes

- `web/public/data/` and `web/dist/` are generated and gitignored. The Pages
  artifact is self-contained because `web/dist` contains `data/` and `docs/`.
- The workflow file that would rebuild data in Actions was removed: the full
  pipeline needs a 3.6 GB LiDAR download and Docker, so deployment is a local
  build of a verified artifact.
- CI (`.github/workflows/ci.yml`) runs the data-free subset only (`make ci`).
  It does not run `geocymru validate`, build tiles or deploy.
- After changing site data, rerun `make data` and then the deploy script.
