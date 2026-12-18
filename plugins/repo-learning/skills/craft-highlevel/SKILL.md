---
name: craft-highlevel
description: Generate a docs/highlevel/ folder for a repo — one Markdown file per important flow (each user action, background job, startup, auth, failure path), each with mermaid diagrams checked against the code, plus a README index. Unlike the other repo-learning skills it writes the docs itself instead of quizzing. Use when the user runs /craft-highlevel, or asks for high-level flow docs / flow diagrams / a module map of a repo.
argument-hint: "[repo path] [focus area]"
---

# craft-highlevel

Write a `highlevel/` folder that lets a newcomer see every important flow of the repo without reading the code
first. **One file = one flow.** Documents and replies in Traditional Chinese (港台用詞); keep identifiers, paths,
endpoint names, log events and technical terms in English.

This skill writes the docs itself. It is the reference to keep after `repo-tour-guide`, not a replacement for it.

## 0. Where to write

- Repo: the argument, else the current working directory (must be a git repo).
- Folder: `<repo>/docs/highlevel/`. Use the repo's own docs folder if it has another name (`doc/`, `documentation/`).
- Read the repo's `CLAUDE.md` / `AGENTS.md` and any `CLAUDE.md` inside the docs folder first. **Their rules win**
  over this skill: file naming (e.g. a `-YYYYMMDD` date suffix), language, "do not edit existing docs", etc.
- If `highlevel/` already exists: read it, update or add files, never create a second copy of a flow. Rename only
  with `git mv`.
- Never commit. Never edit source code: bugs you find go into the docs and the final reply.

## 1. Inventory the flows

Find every way execution starts, then group them into flows. Check each source; skip ones the repo does not have.

| Source | Where to look |
|---|---|
| HTTP / RPC endpoints | route registration (`include_router`, `@app.get`, `urls.py`, `router.get(...)`, controllers) |
| CLI / scripts | `[project.scripts]`, `__main__.py`, `scripts/`, `Makefile`, `package.json` scripts |
| Background work | workers, queues, Celery / RQ / BullMQ, `asyncio.create_task`, cron, scheduled jobs |
| Startup / shutdown | `main`, lifespan / app factory, DI container, migrations on boot |
| Event consumers | webhooks, message handlers, pub/sub, signals, DB triggers |
| Cross-cutting | auth / permissions, multi-tenancy, middleware, caching and invalidation, rate limits |
| Branches inside one flow | a router / strategy / state machine that sends one request down different paths |
| Failure paths | retries, fallbacks, timeouts, degradation, dead-letter, cleanup on error |

Rules for grouping:
- A flow is something a person can name ("上傳文件", "用 username 登入", "GLOBAL 問題怎麼回答"), not a folder.
- Split when the path differs: if one endpoint routes into 6 branches with different data sources, that is 6 flows
  (plus one for the routing decision itself).
- Merge trivial CRUD endpoints that share one path into one flow ("使用者資料 CRUD").
- Keep a failure path inside its flow, unless it is a mechanism of its own (a fallback chain, a lease / retry queue).

Rank by importance: the main user action first, then what it depends on (auth, data written earlier), then
background and failure paths, then admin / maintenance. Show the user the ranked list in one short message, then
continue without waiting, unless the repo is large enough (over ~25 flows) that picking matters: then ask which to
cover first.

## 2. Plan the files

Layout: one sub-folder per feature, one file per flow inside it. No number prefix on file names.

```
highlevel/
├── README.md              index, grouped by folder
├── overview.md
├── auth/login.md, auth/register.md, ...
├── chat/..., ingestion/..., branches/..., shared/..., ops/...
```

- Folders: name them after the repo's features, short kebab-case (`auth/`, `knowledge-base/`, `ingestion/`,
  `chat/`). Typical extras: `startup/` (boot and shutdown), `branches/` (one file per path of a router or strategy),
  `shared/` (mechanisms several flows use, e.g. retrieval, LLM fallback), `ops/` (healthcheck, scripts,
  migrations). Inside a folder, drop words the folder already says (`branches/lookup.md`, not
  `branches/lookup-branch.md`).
- `README.md`: one section per folder, files in reading order. List flows not yet written as plain text (no empty
  files), each with one line on why it was left out.
- `overview.md` at the top level: the whole system on one page: actors, the main flows as arrows between top-level
  modules and stores (DB, vector store, file storage, external APIs). Link every arrow group to its flow file.
- Apply the repo's naming rule on top of this if it has one (e.g. `auth/login-YYYYMMDD.md`).
- Link between flows by title, never by number: `見 [處理一份文件](../ingestion/process-document.md)`. Code links
  are relative to the file's own folder, so they get one more `../` per sub-folder level.

## 3. Write each flow file

Template:

```markdown
# <flow 名稱>

> 查證日期：YYYY-MM-DD（commit `<short sha>`，<language + version>）。<what was run / what is only read from code>

**觸發：** `POST /api/v1/...` / `uv run python -m scripts.x` / worker loop / app startup
**結論：** 1–2 sentences: what happens and the one thing worth remembering.

## <階段 1>
<mermaid diagram>
- 1–3 bullets: what to look at, with `[file.py:42](../../path/file.py:42)` links.

## <階段 2 / 失敗時>
...

## 延伸閱讀
```

Diagram rules:
- Pick the type that fits: `flowchart` for decisions and branches, `sequenceDiagram` for calls between
  components over time, `stateDiagram-v2` for status fields (e.g. `PENDING → PROCESSING → INDEXED`).
- One stage per diagram. Draw the request path and the failure path separately when either is non-trivial.
- Use this repo's real names: endpoint paths, function / node names, table names, status values, config keys with
  their defaults (`MAX_TOOL_CALLS=3`). Put an example input on decision edges, including one that goes the
  surprising way (`"新版本的退款政策有什麼改變？" → 沒命中`).
- Quote every label that has non-ASCII text, punctuation or brackets, edge labels too. No HTML entities, no `<br/>`,
  no `<` `>` in labels; keep labels short and move detail to the bullets.
- Numbers in diagrams (limits, timeouts, top-k, weights) must come from the code or from a run. Mark anything else
  `示意` or `推論`.

## 4. Verify

- Every edge and every number: open the code that implements it. Do not trust comments, docstrings or older docs;
  when they disagree with the code, write what the code does and note the difference.
- Run what is cheap and safe to get real examples: pure functions, regex / rule matchers, parsers, a graph's
  `get_graph().draw_mermaid()`. No external API calls, no writes to real databases, no paid calls, unless the user
  asks. If importing the code needs required settings (a DB URL, a secret key, API keys), set dummy values as
  environment variables for that one command instead of reading the real env files.
- Check every relative link resolves.
- Render every mermaid block. If `mmdc` is installed use it; otherwise serve a scratch HTML page from localhost that
  renders the blocks with mermaid from a CDN, open it in the browser, and read back which blocks failed. Fix and
  re-render until all pass. Stop the server afterwards.

## 5. Report

Reply with:
- The files written (links), in reading order.
- Bugs and doc / code mismatches found while reading, each with `path:line`. Do not fix them; offer to.
- Flows left out and why.
- That nothing was committed.
