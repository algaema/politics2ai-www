# politics2ai-www

AI-generated, sourced comparisons of party policies for Australian elections: <https://www.politics2ai.site>. Informational and educational. Not intended to influence how anyone votes.

One Expo (React Native) project builds the website and the iOS app (Android later). Content lives in JSON, never in the UI code.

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

## iOS app ("Election Countdown")

The same Expo project. It builds three ways (below), and none of them needs a paid Expo plan. It opens on the countdown screen "Next Australian Election: When?" (`app/src/components/Home.tsx`), which is also the website's home page at `/` (`/au` keeps the list of comparisons): the next election on a split-flap board (`app/src/components/Flap.tsx`: days on the first line, hours, minutes and seconds on the second), then the other elections in two columns. Each election's name links to its comparison page, and the statements are at the bottom, as on every page.

- **Dates stay current without a release:** the app fetches `https://www.politics2ai.site/api/v1/manifest.json` at launch and when it returns to the foreground (at most hourly), takes only the date fields from it, and caches it for offline use (`app/src/live.ts`). Comparisons and translations are as bundled, plus the translated strings the app already fetches.
- **Reminders:** for a confirmed or called date only, a "Remind me" switch schedules two local notifications, a week before polls open and when they open (`app/src/reminders.ts`, `app/src/notify.native.ts`). Nothing goes through a server; the schedule follows date and language changes. The web build uses `app/src/notify.ts`, which has none.
- **Language:** follows the iPhone's language; there is no switcher.
- CI builds the iOS JavaScript bundle on every PR (`npm --prefix app run export:ios`), and the `ios` workflow compiles the app when `app/` changes. EAS runs `eas-build-post-install` (`app/package.json`) to build `app/src/generated` from `config/`, `data/` and `lang/`, which are gitignored there.

### Building and uploading

All three ways make the same app; Apple's Developer Program (yearly fee) is needed for each.

**1. GitHub Actions (`.github/workflows/ios.yml`): no Mac, no Expo account.** Free GitHub-hosted Macs (the repo is public). Every PR that touches `app/` gets an unsigned build to prove it compiles. A manual run on main builds, signs and uploads to App Store Connect. One-time setup:

1. In the Apple Developer site, Certificates, IDs & Profiles > Identifiers > +: an App ID `site.politics2ai.app`. Then in App Store Connect, Apps > + > New App with that bundle ID.
2. App Store Connect > Users and Access > Integrations > App Store Connect API > Team Keys: generate a key with the **Admin** role (it lets Xcode make the distribution certificate and profile). Download the `.p8` (only possible once); note the Key ID and the Issuer ID.
3. GitHub > Settings > Environments > New environment `app-store`, deployment branches: `main` only. Then, from a terminal (so the key never passes through a browser or chat):

   ```bash
   gh secret set ASC_KEY_P8 --env app-store < AuthKey_XXXXXXXXXX.p8
   gh secret set ASC_KEY_ID --env app-store          # paste the Key ID
   gh secret set ASC_ISSUER_ID --env app-store       # paste the Issuer ID
   gh variable set APPLE_TEAM_ID --env app-store     # the Team ID from Membership details
   ```

4. Actions > ios > Run workflow (branch main). Leave the build number empty to use the run number, or give a higher one if a build was uploaded another way. The build appears in TestFlight after Apple's processing.

**2. Your own Mac with Xcode.** Install Xcode and CocoaPods, then:

```bash
npm ci && npm run content && npm --prefix app ci
cd app && npx expo prebuild -p ios --clean     # makes app/ios (gitignored)
open ios/ElectionCountdown.xcworkspace
```

In Xcode choose your team under Signing & Capabilities, run on a connected iPhone, or Product > Archive > Distribute App to upload. Raise the build number for each upload. `npx eas-cli@latest build -p ios --local` does the same from the command line.

**3. EAS (Expo's cloud).** Its free plan includes a few iOS builds a month:

```bash
cd app
npx eas-cli@latest login            # free Expo account
npx eas-cli@latest init             # links the project; commit the projectId it adds
npx eas-cli@latest build -p ios --profile production    # asks for the Apple Developer account and makes the certificates
npx eas-cli@latest submit -p ios --latest               # uploads to App Store Connect, then test with TestFlight
```

`preview` builds install directly on registered iPhones (`eas device:create`). In App Store Connect: name "Election Countdown for Australia", privacy "Data Not Collected", and say in the review notes that the content is AI-generated and informational. The icon's source is `app/assets/icon.svg`.

## Rules the build enforces

- Every bullet has a source, unless it is `not_found`. Every party has an entry for every topic.
- The AI notice, the "digitally generated" statement and the purpose statement are in every page's static HTML and in every language.
- A translation is dropped, and English shown, as soon as its English source text changes.
- An election without a data file gets a placeholder page (`noindex`, not in the sitemap). Publishing it is a data task: add `parties` and `topics` to its config, its data file, `lang/en/<id>.json`, and colours for any new party in `app/src/theme.ts`.

Bullet IDs are permanent: they are used in shared links and will be used for comment threads. Never renumber or reuse one.

## Licence

Code: MIT (`LICENSE`). Content in `data/` and `lang/`: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Research pipeline (`pipeline/`)

Python, run by the `research` GitHub Actions workflow (`.github/workflows/research.yml`): the researcher agent and the verifier panel, one matrix job per election, opening one review PR per election.

- `pipeline/models.yaml`: the LiteLLM model string for each provider and stage, the cost cap and the verifier panel. Change models here, not in code.
- `pipeline/gateway.py`: every model call goes through here. It stops the run when the cost cap is reached (an unpriced model counts a flat amount, so the cap still works) and never reads or stores API keys: LiteLLM takes them from the usual environment variables. Set `LITELLM_API_BASE` and `LITELLM_API_KEY` to go through a LiteLLM proxy instead (see the research workflow below).
- `pipeline/extract.py`: one election, one party, one topic. The model sees only source text that was already fetched, labelled as untrusted data, and has no tools. Its reply is checked, then written in the published bullet schema; an empty or rejected result becomes a `not_found` bullet.
- `pipeline/checks.py`: no-AI checks. Every number in a bullet must appear in a cited source, and quotations must be exact and at most 15 words.
- `pipeline/fetch.py`: reads one public page as plain text. The URL is untrusted input: http/https on ports 80/443 only, no credentials, the host must resolve only to public addresses (no loopback, private, link-local or cloud-metadata ranges), the connection goes to the address that was checked (no DNS rebinding), every redirect is checked again, `robots.txt` is respected, and body size, wait time and content type are capped. PDFs are read with pypdf (page, size and text caps; encrypted or malformed files are refused). A long page or PDF is cut down to the passages that mention the query words.
- `pipeline/search.py`: finds candidate pages with SearXNG when `SEARXNG_URL` is set (no per-search fee), otherwise, or when SearXNG fails or finds nothing, with the provider's own web search. Only the result URLs the search engine returned are used, never URLs the model typed. Candidates are not evidence until `fetch.py` has read them and the checks pass.
- `pipeline/gather.py`: reads the cell's seed pages first (`seed_urls: {party: {topic: [url]}}` in the election config: a party's current policy pages, checked by a person to be readable), then searches and fetches. Pages that cannot be read are listed in the report. A bullet citing only seed pages may be undated.
- `pipeline/balance.py`: balance and wording checks across parties, plain code with no model. Per party: bullets, topics covered, "not found" cells, words and sources per bullet, source sites, share of government sources, undated share, share stated as fact, and attribution verbs (says, promises, proposes, supports). It flags a party more than 2× above or below the other parties' median, loaded words outside quotes ("claims that", "controversial", "slams", ...), and party claims with no attribution, which read as fact or as a slogan. It reports and never fails: the table goes into each research PR's report and, for every election, into the CI summary.
- `pipeline/verify.py`: the verifier panel. Models from other providers than the author's (`verifiers` in `models.yaml`) each check every bullet against the text it cites and answer `supported`, `not_supported`, `wrong_party`, `wrong_period` or `not_neutral`. A bullet is verified only if at least `panel.min_verifiers` verifiers all say `supported` and its newest cited source has a publication date. Errors, unreadable replies and a panel smaller than `panel.min_verifiers` all count as not verified. Bullets don't name the outlet or the publication date in their text; the site shows them with each source (a tooltip on mouse devices). Party rules, in both the research and the verify prompt: the governing party's decisions, budgets and programs count as its policy; in a state election the same party's federal policy is allowed only when the sources give no state policy on that point, and the bullet must say it is federal. The panel is Gemini (`gemini-3.6-flash`, paid tier) alone and `min_verifiers` is 1, so a Gemini outage or rate limit (an `error` verdict) means nothing is published: it fails closed. Only public text goes to it (the claim and the pages it cites). Raise `min_verifiers` to 2 when a second provider is added; 0 publishes unverified bullets with the review PR as the only check.
- `python -m pipeline.run --election qld --party lab --topic housing --query "…" [--query "…"]` runs search, fetch and extraction. Needs `ANTHROPIC_API_KEY` in the environment (one search plus extraction cost about $0.03).
- `python -m pipeline.run --election qld --party lab --topic housing --sources sources.json --dry-run` prints the model and the exact messages without sending anything.

- `pipeline/election.py`: a whole election, every party and topic (polling is not researched yet). Applies the publish rule: a cell changes only when the panel verifies its new bullets; otherwise the previous bullets stay, and a new "not found" never replaces sourced bullets. Writes the dataset, the new sources and `report.md` (the PR description) to `--out`, never into the repo. A run with no verified change leaves the dataset byte-for-byte the same.
- `pipeline/translate.py`: translates what is new or changed, into every language, with the provider's `translate` model (Haiku): only bullets and UI strings whose English text has no translation yet or a stale one (the stored `src_hash` no longer matches). Each translation must keep the English's numbers (zeros are ignored for Chinese, Japanese and Korean, which write 100,000 as 10万) and be in the language's own script, learned from the translations already in the repo; one that fails stays in English and is listed in the report. Writes `translations/<code>.json` to the run output; changes nothing in the repo. Translations are the model's, unverified; English is the reference.
- `python -m pipeline.translate --ui [--lang it]`: translates the shared interface strings (`lang/en/ui.json`: headings, buttons, notices, and each election's name and date note, which it copies there from `config/elections/` as `name_<id>` and `note_<id>`) that a language is missing or that changed since (`lang/ui-src.json` holds the hash of the English each key was translated from), and writes them into `lang/<code>/ui.json`. Run it locally after changing `lang/en/ui.json` or an election's name or date note (the validator fails until you do) and review the result in a PR; research runs do not touch these strings. The same checks apply, and a `{d}` or `{p}` placeholder must survive.
- `pipeline/lang.py`: the hash the site uses to tell a translation is current, and the English UI strings with their "Last updated" date following the dataset's `updated_at`.
- `pipeline/apply.py`: copies a run's output into the repo after checking it (right election and provider; new source ids only, prefixed with the election), merges the checked translation files, keeps the English "Last updated" line in step with `updated_at`, and drops translations of bullets that no longer exist. Standard library only.
- `pipeline/plan.py`: which elections a run covers, from each `election_date`: weekly (Mondays) in the last 3 months, monthly (first Monday) otherwise; never daily; any one or all from "Run workflow". `--count 365` prints how many runs each election gets in a year.
- `pipeline/config.py`: reads election configs as YAML 1.2, so One Nation's party id `on` stays a string.

### The research workflow

- Fires daily at 19:00 UTC (6am in Melbourne); `plan.py` picks the elections that are due. "Run workflow" researches one election or `all`, whatever its cadence.
- `research` jobs hold `ANTHROPIC_API_KEY` and read web pages, but have a read-only token. `propose` jobs can push but hold no key: they check the output, run `npm run validate` and open or update the PR on `research/<election>`, then start CI on it (PRs opened by the workflow's token do not trigger CI by themselves). Nothing is pushed to main.
- `propose` runs one election at a time, each applied on the latest `main`, so the PRs of one run never conflict with each other.
- Auto-merge, for lab: set the repository variable `AUTO_MERGE` to `all` or to election ids (`nsw qld`), and the `AUTOMERGE_TOKEN` secret to a fine-grained personal access token for this repository only (Contents and Pull requests: read and write). `propose` then pushes and opens the PR with that token (so CI starts by itself), waits for the required checks, and merges that exact commit; main's CI then publishes to lab. Production still changes only through the manual `promote` workflow. If CI fails the PR stays open for review. Without the token, or with `AUTO_MERGE` unset, PRs wait for review as before. The token never reaches the `research` job, and it is not stored in the checkout while `npm ci` runs.
- The report is also on each run's summary page, so runs with nothing verified (and so no PR) can still be read.
- Kill switch: repository variable `RESEARCH_PAUSE` set to `all`, or to election ids to skip (`nsw qld`). It stops manual runs too.
- Setup (repo admin): the `ANTHROPIC_API_KEY` secret, and Settings → Actions → General → "Allow GitHub Actions to create and approve pull requests".
- Optional, through the lab cluster: set the repository variables `RESEARCH_RUNNER` (the self-hosted runner scale set's name) and `LITELLM_API_BASE` (the LiteLLM proxy's in-cluster URL), and the `LITELLM_API_KEY` secret (a budget-limited LiteLLM virtual key). The research jobs then run on ephemeral runner pods and call models through the proxy, which holds the provider keys and shows spend per key on its admin page. `plan` and `propose` stay on GitHub's runners. The proxy needs a `model_name` equal to each model id in `models.yaml` (for example `claude-sonnet-5-5`). Unset the variables to go back to GitHub's runners and `ANTHROPIC_API_KEY`. Set `SEARXNG_URL` too (the lab cluster's SearXNG) to search without the per-search fee; it only works from the self-hosted runners.

Tests (`python3 -m pytest -q pipeline`) use a fake model, so they need no network and no keys.
