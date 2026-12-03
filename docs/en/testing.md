# Testing and releases

## Application checks

Run from the dawn-simple root:

```sh
go test -race ./...
go vet ./...
pnpm --dir admin build
```

Tests use temporary SQLite and isolated Redis. For API changes, verify authentication, permissions, scopes, and responses. For page changes, check themes, permission visibility, requests, and interactions.

## Framework checks

From the dawn-server root:

```sh
go test -race ./...
go vet ./...
```

Tests cover authorization, encrypted settings, attachments, cache, CSV, CORS, chat delivery, and process management. WS checks cover acknowledgements and cross-instance recovery/replay. Terminal checks cover control transfer and cleanup.

From the dawn-admin root:

```sh
pnpm install --frozen-lockfile
pnpm test
pnpm lint
pnpm build
npm pack --pack-destination /tmp
```

Keep `src/index.ts` and `types/index.d.ts` synchronized. After changing public components, types, authentication, or menus, install the actual packed artifact in an independent application and build it.

## Database matrix

In dawn-server, explicitly specify a dedicated empty test database:

```sh
DAWN_TEST_DRIVER=pgsql DAWN_TEST_DSN='dedicated-test-database-DSN' \
  go test -run 'Test(Application|DatabaseMatrix|DatabaseMetadata|RESTResources)$' -count=1 ./tests
```

Supported drivers are `mysql`, `mariadb`, and `pgsql`. Tests create fixed accounts and menus and rebuild tables during cleanup. Never point them at a development or production database. Without explicit connection settings, external matrix tests are skipped and ordinary tests use temporary SQLite.

## Local framework integration

Place the three repositories side by side. On `dawn-simple`'s `main` branch, use a local `go.work` to load the adjacent server source and a `file:` dependency to load the locally built admin extension:

```sh
go work init . ../dawn-server
pnpm --dir ../dawn-admin install --frozen-lockfile
pnpm --dir ../dawn-admin build
pnpm --dir admin add '@dawnim/admin@file:../../dawn-admin'
npm --prefix tools ci
go run . dawn:start local
```

If you already have a `go.work`, run `go work use . ../dawn-server`. After changing the admin extension, rebuild it and reinstall the local dependency. Check the `Dir` from `go list -m -json github.com/dawnim/dawn-server` and the dependency in `admin/pnpm-lock.yaml`.

Publish the extensions that changed after local integration passes. Once the Go module and npm releases are installable, disable or remove the local `go.work` used for integration, pin the released versions in `go.mod` and `admin/package.json`, and update the lockfiles. Rerun tests, builds, and acceptance checks with the published packages before committing `dawn-simple` on `main`. Commit the released dependency versions.

## Runtime acceptance

| Area | Checks |
|---|---|
| Services | HTTP health, WS authentication, queue consumption, scheduling |
| Processes | SIGTERM cleanup, failure recovery, manual stop, failed reload retaining old processes |
| Frontend | CORS preflight, Bearer, iframe, downloads, permissions, page overrides |
| Realtime | Bidirectional delivery, unread/read state, reconnect recovery, duplicate merging |
| Deployment | Shared storage, Redis recovery, SMTP, measured capacity |

## Documentation site

From the dawn-simple root:

```sh
git submodule update --init docs/prismgo
pnpm --dir docs install --frozen-lockfile
pnpm --dir docs dev
```

Build with `pnpm --dir docs build` and preview with `pnpm --dir docs preview`. Output goes to `docs/.vitepress/dist`. For the example website, use `pnpm --dir docs build:site`, which writes `public/docs` with `/docs/` as its base.

After documentation changes, run `pnpm --dir docs build:all` to update both outputs. The website and GitHub Pages share `docs/.vitepress/config.mts`. Dawn sidebars and previous/next links come directly from the [Chinese index](../README.md) and [English index](README.md). Update both indexes when adding, removing, or renaming a guide; no separate menu list is needed. PrismGo indexes come from the submodule's two READMEs. GitHub Actions checks both builds and uploads only the Pages output; deploy `public/docs` with the website.

Dawn English sources live in `docs/en`, with the same filenames as Chinese documents. Update both languages together. VitePress provides language-specific navigation and search. The website and documentation share a language preference; see [Shared website language](frontend.md#shared-website-language). Both builds check internal page links.

GitHub Pages publishes static docs under `/dawn-simple/`. Its language menu switches between Chinese and English and remembers the selection. Browsers isolate `localStorage` by origin, so Pages and the official website keep separate language preferences.

PrismGo documentation is included through the official `docs/prismgo` submodule. Update it locally with `git submodule update --remote docs/prismgo`. Dawn's build maps both upstream languages and retains old URL redirects without modifying the submodule.

In Settings → Pages → Source, select **GitHub Actions**. Pushes to `main` build and publish documentation at `https://dawnim.github.io/dawn-simple/`. PRs run build checks only. You can also run the Docs workflow manually.

### Upstream framework documentation

The **Upstream documentation** workflow checks daily at 09:23 Shanghai time. It updates one tracking issue, reopens it for new changes, and closes it when the published sources match. Run the same check locally with `python3 tools/docs_upstream.py check`.

- **Goravel** follows the official documentation’s default branch. The issue lists changes in each language and flags articles with only one counterpart. For paired updates the workflow prepares a downloadable patch. Run `python3 tools/docs_upstream.py sync goravel` on local main, or use `--ref <commit>` to import the reported snapshot. Review single-language edits and check local link adaptations. A merge conflict stops the import before writing files.
- **Laravel Go and Laravel Rust** follow release tags such as v0.1.1. Default-branch changes are listed separately for preview. Run `python3 tools/docs_upstream.py sync laravel-go` or `python3 tools/docs_upstream.py sync laravel-rust` to import the released English changes. Update the corresponding Chinese articles and directory entries, comparing code, defaults and terminology. After reviewing each translation run `python3 tools/docs_upstream.py review validation.md` with its actual article path. For Rust, add `--framework laravel-rust`. CI compares each reviewed English digest with the current text.
- **Laravel PHP** follows the current major-version branch of the official documentation (currently 13.x). The same issue lists upstream changes and translations due for review. Import with `python3 tools/docs_upstream.py sync laravel-php`, then record the review with `python3 tools/docs_upstream.py review --framework laravel-php <article.md>`.
- Before committing, run `pnpm --dir docs build:all`, `npm ci --prefix tools`, `tools/node_modules/.bin/playwright-core install chromium` and `node tools/check_docs.mjs`. The check validates both editions, both deployment bases, internal links, and the destination of every language-menu link. Chromium also switches articles in both directions and reloads them. Set `CHROME_PATH` to use an existing Chrome binary.

## Upgrades and releases

Pin framework versions and synchronize lockfiles. Back up SQL, run `dawn:install --force`, rebuild the frontend, and update services. Menu and permission keys stay stable. Drain old jobs before changing task types or encoding.

dawn-server publishes Go Modules with version tags. CI runs Go checks and the database matrix before creating a Release. Example from dawn-server:

```sh
git tag -a v0.1.2 -m v0.1.2
git push origin main v0.1.2
```

dawn-admin tags must match `package.json`. After checks, CI publishes through npm trusted publishing and creates a Release. From dawn-admin:

```sh
npm version patch -m "chore: release v%s"
git push origin main --follow-tags
```

After publishing, verify dawn-simple types, builds, and main business paths using the released Go Module and npm package.
