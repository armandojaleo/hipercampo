# Publish the viewer to VS Code Marketplace

Publishing the extension is separate from pushing the repository. A generated `.vsix`
can always be installed manually; Marketplace publication additionally needs a publisher
account (a token is no longer needed: see below). [Leer en español](PUBLISHING.es.md).

## Simplest path: upload the .vsix by hand (no token)

Still works, and is the fallback if the automated publish fails:

1. Open <https://marketplace.visualstudio.com/manage> with a Microsoft account and create
   the **`armandojaleo`** publisher, matching `publisher` in `package.json`.
2. `npx @vscode/vsce package` (see below), then on the publisher page choose
   **+ New extension → Visual Studio Code** and upload the generated `.vsix`.
3. Updates: re-package and upload again (or **Update** on the existing extension).

Because `package.json` sets `"preview": true`, the listing shows a **Preview** badge.

## Automated release (trusted publishing, no token)

The `.github/workflows/vsix.yml` workflow runs on tags shaped as `viewer-vX.Y.Z`.
The tag must exactly match `editor/package.json`:

```bash
git tag -a viewer-v0.9.24 -m "hipercampo viewer 0.9.24"
git push origin viewer-v0.9.24
```

Job `package` installs locked dependencies, compiles TypeScript, runs the
localization/icon contract and Playwright webview tests in Chromium, checks the tag
version, packages the `.vsix` and **attaches it to that tag's GitHub release**.

Job `publish` then waits for **your approval** (the `marketplace` environment has you as
required reviewer) and publishes that same `.vsix` with `vsce publish --oidc`:
Marketplace **Trusted Publishing**. GitHub proves to the Marketplace that the request
comes from this repository, `vsix.yml` and the `marketplace` environment, and receives a
credential that expires in 15 minutes. **No token is stored** in GitHub or anywhere else;
there is no `VSCE_PAT`.

One-time setup (already done for `armandojaleo/hipercampo`):

1. Marketplace → <https://marketplace.visualstudio.com/manage> → publisher
   `armandojaleo` → **Trusted Publishing → Create**: owner `armandojaleo`, repository
   `hipercampo`, workflow `vsix.yml`, environment `marketplace`.
2. GitHub → *Settings → Environments → `marketplace`*: **Required reviewers** = the owner.

If the policy does not match (for example, `vsix.yml` was renamed), `vsce` fails and
publishes nothing; it never falls back to a token. Global PATs ("All accessible
organizations") were retired on 2026-12-01, so the old `VSCE_PAT` route is gone anyway.

## Build and inspect locally

```bash
cd editor
npm ci
npx playwright install chromium
npm run test:all
npx @vscode/vsce package
npx @vscode/vsce ls
```

Install the resulting file through **Extensions → … → Install from VSIX…**. Verify both
an English and Spanish VS Code profile before creating the release tag.

The Marketplace icon is `media/icon.png` (128×128), the Activity Bar uses the
theme-aware monochrome `media/brain.svg`. The README screenshots (English and Spanish,
dark and light) are regenerated with `npm run screenshots` from invented sample data in
`tools/showcase.js`; do it whenever the viewer's look changes. They are linked by URL
from `main`, so they are not packed into the `.vsix`.
