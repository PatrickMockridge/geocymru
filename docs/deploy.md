# Deployment

The site is a static build. The source lives on `main`; the built artifact is
published to the `gh-pages` branch and served by GitHub Pages at:

`https://patrickmockridge.github.io/geocymru/`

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
2. Adds `origin` if needed and pushes `main`.
3. Builds with `VITE_BASE=/geocymru/` so assets and data resolve under the
   project path.
4. Copies `web/dist` into a temporary orphan `gh-pages` branch, adds `.nojekyll`,
   commits and force-pushes it.
5. Sets the Pages source to the `gh-pages` branch root.

Override `OWNER`, `REPO` or `REMOTE` if the repository lives elsewhere:

```bash
OWNER=someone REPO=geocymru scripts/deploy_pages.sh
```

## Manual fallback

```bash
cd web
VITE_BASE=/geocymru/ npm run build
cd ..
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

## AGPL section 13

The deployed map is built from this public source, and the application shows a
visible "Source code (AGPL-3.0-or-later)" link in the MapLibre attribution and
the sidebar footer. This is the section 13 offer of Corresponding Source.

Deploy a build of this repository, not an unpublished fork. If the deployment
is built from a different source tree, that tree must also be public and the
source link must point to it.

## Notes

- `web/public/data/` and `web/dist/` are generated and gitignored. The Pages
  artifact is self-contained because `web/dist` contains `data/`.
- The workflow file that would rebuild data in Actions was removed: the full
  pipeline needs a 3.6 GB LiDAR download and Docker, so deployment is a local
  build of a verified artifact.
- CI (`.github/workflows/ci.yml`) runs the data-free subset only (`make ci`).
  It does not run `geocymru validate`, build tiles or deploy.
- After changing site data, rerun `make data` and then the deploy script.
