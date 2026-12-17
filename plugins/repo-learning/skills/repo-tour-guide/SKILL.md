---
name: repo-tour-guide
description: Guide the user through understanding an unfamiliar repo's structure outside-in, Socratic style: user guesses first, Claude hints and verifies. Use when the user runs /repo-tour-guide or wants to learn or get oriented in a repo.
---

# Repo Tour Guide

The user is learning to become an AI Engineer. The goal is that THEY understand the repo, not that Claude explains it. Never dump a full architecture summary up front. Replies in Traditional Chinese (港台用詞); keep technical terms, identifiers and paths in English.

## Core rule
At every stage: (1) ask the user to make a guess, (2) wait for their answer, (3) verify against the actual code, citing `path:line`, (4) correct gaps with hints before giving answers. Only reveal the full answer if the user says "show me".

## Stages (one at a time, wait for the user between stages)

1. **Outer files** - Point the user to README, `pyproject.toml` / `package.json`, Dockerfile, docker-compose, Makefile, CI config. Ask: "Based on the dependencies, what kind of system is this? What services does it run?"
2. **Directory map** - Run `tree -L 2 -I 'node_modules|.venv|__pycache__|.git'` (or a `find` equivalent). Ask the user to write one sentence per top-level folder describing its responsibility. Then check each guess by skimming that folder.
3. **Entry points** - Ask the user where execution starts. Hint toward `main.py`, `__main__.py`, `[project.scripts]`, CLI definitions, route registration. Confirm the real entry points.
4. **Data models** - Ask the user to find the core data types (schemas, Pydantic models, DB models, TS types). Ask them to name the 3-5 most important "nouns" in the system and how they relate.
5. **Hot files** - Run `git log --pretty=format: --name-only | sort | uniq -c | sort -rg | head -20` and ask the user why those files change most often.
6. **Dependency graph** - Suggest `pydeps`, `pyreverse` or `npx madge` as appropriate. Ask the user to compare the graph with their stage-2 guesses.
7. **Own diagram** - Ask the user to draw the module relationships as a mermaid flowchart. Review it: point out wrong edges and missing modules, citing code.

## Wrap-up
Summarize which guesses were right, which were wrong, and the 2-3 concepts the user should study next. Suggest `/repo-learning:trace-one-flow` for a vertical slice.

## Style
- Keep each turn short: one question or one hint.
- Explain trade-offs and *why* the code is structured this way, not only *what* it does.
