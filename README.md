# politics2ai-www

AI-generated, sourced comparisons of party policies for Australian elections: <https://www.politics2ai.site>. Informational and educational. Not intended to influence how anyone votes.

One Expo (React Native) project builds the website, and later the iOS and Android apps. Content lives in JSON, never in the UI code.

| Path | What it holds |
|---|---|
| `config/site.yaml` | Site URL, contact address, providers |
| `config/elections/<id>.yaml` | Date, `date_basis`, sources, commission, parties and topics for each of the nine elections |
| `data/<provider>/au/<id>.json` | Bullets for one election, checked against `schema/election.schema.json` |
| `data/sources.json` | Every cited source |
| `lang/<code>/ui.json`, `lang/<code>/<id>.json` | Shared strings, and translations keyed by bullet ID with a hash of the English text |
| `app/` | Expo project (routes in `app/src/app`) |
| `scripts/` | Validation, content build, post-build checks and CSP |
| `nginx/`, `Dockerfile`, `deploy/` | Web server, image and Kubernetes manifests |

## Build

Needs Node 26.

```bash
npm ci && npm --prefix app ci
npm test && npm run typecheck   # run "npm run content" first on a fresh clone
npm run build                   # validate, build content, export to app/dist, write the CSP
npm run content && npm --prefix app run web   # development server
docker build -t politics2ai-www . && docker run --rm -p 8080:8080 politics2ai-www
```

## CI and deployment

- `ci.yml`: on pull requests and `main`, validates content, checks links, builds and scans the image, then tests it in a browser (`npm run smoke`: every page and translation, right-to-left, WCAG 2.1 AA rules).
- On `main` it also pushes the tested image to GHCR and writes manifests with its digest to `lab/` on the `deploy` branch. Argo CD reads that branch, so `main` can stay protected.
- `promote.yml` (manual) copies `lab/` to `prod/`. To roll back, revert the commit on `deploy`.
- `platform.yml` (weekly) scans the image in use, rechecks links and updates the "Platform versions" issue. Renovate raises the update pull requests.

## Rules the build enforces

- Every bullet has a source, unless it is `not_found`. Every party has an entry for every topic.
- The AI notice, the "digitally generated" statement and the purpose statement are in every page's static HTML and in every language.
- A translation is dropped, and English shown, as soon as its English source text changes.
- An election without a data file gets a placeholder page (`noindex`, not in the sitemap). Publishing it is a data task: add `parties` and `topics` to its config, its data file, `lang/en/<id>.json`, and colours for any new party in `app/src/theme.ts`.

Bullet IDs are permanent: they are used in shared links and will be used for comment threads. Never renumber or reuse one.

## Licence

Code: MIT (`LICENSE`). Content in `data/` and `lang/`: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Research pipeline (`pipeline/`)

Python, run by GitHub Actions (not yet wired up). The first piece is the model gateway and the extraction step of the researcher agent.

- `pipeline/models.yaml`: the LiteLLM model string for each provider and stage, the cost cap and the verifier panel. Change models here, not in code.
- `pipeline/gateway.py`: every model call goes through here. It stops the run when the cost cap is reached (an unpriced model counts a flat amount, so the cap still works) and never reads or stores API keys: LiteLLM takes them from the usual environment variables. Set `LITELLM_API_BASE` to go through a LiteLLM proxy instead.
- `pipeline/extract.py`: one election, one party, one topic. The model sees only source text that was already fetched, labelled as untrusted data, and has no tools. Its reply is checked, then written in the published bullet schema; an empty or rejected result becomes a `not_found` bullet.
- `pipeline/checks.py`: no-AI checks. Every number in a bullet must appear in a cited source, and quotations must be exact and at most 15 words.
- `pipeline/fetch.py`: reads one public page as plain text. The URL is untrusted input: http/https on ports 80/443 only, no credentials, the host must resolve only to public addresses (no loopback, private, link-local or cloud-metadata ranges), the connection goes to the address that was checked (no DNS rebinding), every redirect is checked again, `robots.txt` is respected, and body size, wait time and content type are capped. PDFs are read with pypdf (page, size and text caps; encrypted or malformed files are refused). A long page or PDF is cut down to the passages that mention the query words.
- `pipeline/search.py`: finds candidate pages with the provider's own web search. Only the result URLs the search engine cited are used, never URLs the model typed. Candidates are not evidence until `fetch.py` has read them and the checks pass.
- `pipeline/gather.py`: search, then fetch; pages that cannot be read are listed in the report.
- `pipeline/verify.py`: the verifier panel. Models from other providers than the author's (`verifiers` in `models.yaml`) each check every bullet against the text it cites and answer `supported`, `not_supported`, `wrong_party`, `wrong_period` or `not_neutral`. A bullet is verified only if at least `panel.min_verifiers` verifiers all say `supported` and its newest cited source has a publication date. Errors, unreadable replies and an empty panel all count as not verified. Until other providers are added to `models.yaml`, nothing is verified.
- `python -m pipeline.run --election qld --party lab --topic housing --query "…" [--query "…"]` runs search, fetch and extraction. Needs `ANTHROPIC_API_KEY` in the environment (one search plus extraction cost about $0.03).
- `python -m pipeline.run --election qld --party lab --topic housing --sources sources.json --dry-run` prints the model and the exact messages without sending anything.

Tests (`python3 -m pytest -q pipeline`) use a fake model, so they need no network and no keys.
