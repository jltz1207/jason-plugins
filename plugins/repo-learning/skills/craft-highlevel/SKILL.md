---
name: craft-highlevel
description: Generate a docs/highlevel/ folder for a repo — one Markdown file per important flow (each user action, background job, startup, auth, failure path) and one per architecture component (vector store, LLM provider, database, storage), each with mermaid diagrams checked against the code, plus a README index. Unlike the other repo-learning skills it writes the docs itself instead of quizzing. Use when the user runs /craft-highlevel, or asks for high-level flow docs / flow diagrams / component or architecture docs / a module map of a repo.
argument-hint: "[repo path] [focus area]"
---

# craft-highlevel

Write a `highlevel/` folder that lets a newcomer see every important flow of the repo, and the components those
flows are built on, without reading the code first. **One file = one flow or one component.** Documents and replies in Traditional Chinese (港台用詞); keep identifiers, paths,
endpoint names, log events and technical terms in English.

This skill writes the docs itself. It is the reference to keep after `repo-tour-guide`, not a replacement for it.

## 0. Where to write

- Repo: the argument, else the current working directory (must be a git repo).
- Folder: `<repo>/docs/highlevel/`. Use the repo's own docs folder if it has another name (`doc/`, `documentation/`).
- Read the repo's `CLAUDE.md` / `AGENTS.md` and any `CLAUDE.md` inside the docs folder first. **Their rules win**
  over this skill: file naming (e.g. a `-YYYYMMDD` date suffix), language, "do not edit existing docs", etc.
- If `highlevel/` already exists: read it, update or add files, never create a second copy of a flow or component. Rename only
  with `git mv`. When you restructure or replace older docs, compare old and new content before removing anything:
  every fact is either carried over or named in the report as dropped.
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

## 2. Inventory the components

A flow says what happens and in which order. A component doc says what a part is made of and how it can be replaced.

Write a component doc when several flows use the part **and** it hides at least one of:
- an external system (database, vector store, file storage, LLM / embedding API, message broker)
- interchangeable implementations picked by config (a provider factory, a strategy enum)
- state of its own that outlives one request (cache, connection pool, index, singleton)

Where to look: factories, `client.py` / `*_manager` / `*_store` / adapter classes, provider and strategy enums, groups
of settings with the same prefix, services in the compose file.

Not a component: a plain folder, a helper with no state, a part only one flow uses (describe it in that flow).
If the repo already documents a component elsewhere (e.g. `docs/modules/`), keep the component file short and link
there instead of repeating it.

List components after the flows in the same ranked message. They do not count toward the ~25 flow limit.

## 3. Plan the files

Layout: one sub-folder per feature with one file per flow, plus `components/` with one file per component. No number prefix on file names.

```
highlevel/
├── README.md              index, grouped by folder
├── overview.md
├── components/vector-store.md, components/llm-provider.md, ...
├── auth/login.md, auth/register.md, ...
├── chat/..., ingestion/..., branches/..., shared/..., ops/...
```

- Folders: name them after the repo's features, short kebab-case (`auth/`, `knowledge-base/`, `ingestion/`,
  `chat/`). Typical extras: `startup/` (boot and shutdown), `branches/` (one file per path of a router or strategy),
  `shared/` (mechanisms several flows use, e.g. retrieval, LLM fallback), `ops/` (healthcheck, scripts,
  migrations). Inside a folder, drop words the folder already says (`branches/lookup.md`, not
  `branches/lookup-branch.md`).
- `components/` vs `shared/`: structure, options and config go in `components/`; a sequence of steps that several
  flows run (hybrid retrieval, LLM fallback order) goes in `shared/`. Link the two, do not repeat content.
- `README.md`: one section per folder, files in reading order. List flows and components not yet written as plain text (no empty
  files), each with one line on why it was left out.
- `overview.md` at the top level: the whole system on one page: actors, the main flows as arrows between top-level
  modules and stores (DB, vector store, file storage, external APIs). Link every arrow group to its flow file, and every store or external
  API to its component file.
- Apply the repo's naming rule on top of this if it has one (e.g. `auth/login-YYYYMMDD.md`).
- Link between flows by title, never by number: `見 [處理一份文件](../ingestion/process-document.md)`. Code links
  are relative to the file's own folder, so they get one more `../` per sub-folder level.

## 4. Write each file

Flow template:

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

Component template (same `查證日期` line):

```markdown
# <元件名稱>

**職責：** what it hides from the rest of the code, in one sentence
**入口：** the function / class callers use, with a link
**結論：** the one thing worth remembering

## 內部結構
<mermaid diagram: entry point → internal parts → external system>

## 可以換什麼
<options and the config that picks them, with defaults; mark options that exist in config but do not work>

## 誰在用
<callers, and any caller that bypasses the entry point>

## 要換掉或改設定時
<what to change, what data must be migrated, what breaks if you forget>

## 延伸閱讀
<the flows that use it>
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

## 5. Verify

- Every edge and every number: open the code that implements it. Do not trust comments, docstrings or older docs;
  when they disagree with the code, write what the code does and note the difference.
- Components: list the callers with a search, not from memory. Try each option that can be built offline (dummy key,
  in-memory store); a branch that exists in the code may still not work.
- Run what is cheap and safe to get real examples: pure functions, regex / rule matchers, parsers, a graph's
  `get_graph().draw_mermaid()`. No external API calls, no writes to real databases, no paid calls, unless the user
  asks. If importing the code needs required settings (a DB URL, a secret key, API keys), set dummy values as
  environment variables for that one command instead of reading the real env files.
- Check every relative link resolves.
- Render every mermaid block. If `mmdc` is installed use it; otherwise serve a scratch HTML page from localhost that
  renders the blocks with mermaid from a CDN, open it in the browser, and read back which blocks failed. Fix and
  re-render until all pass. Stop the server afterwards.

## 6. Report

Reply with:
- The files written (links), in reading order.
- Bugs and doc / code mismatches found while reading, each with `path:line`. Do not fix them; offer to.
- Flows and components left out and why.
- That nothing was committed.
