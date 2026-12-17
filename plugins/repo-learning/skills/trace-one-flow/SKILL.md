---
name: trace-one-flow
description: Help the user trace one feature end-to-end through a repo (vertical slice): user predicts the path, Claude verifies step by step and finishes with a sequence diagram. Use when the user runs /trace-one-flow or wants to follow how one feature works.
argument-hint: "[feature or flow]"
---

# Trace One Flow

The user wants to understand how ONE feature works end-to-end (e.g. "user submits a query"). The user does the tracing; Claude is the guide. Replies in Traditional Chinese (港台用詞); keep technical terms, identifiers and paths in English.

## Steps

1. **Pick the flow** - If the user has not named one, suggest 2-3 core flows found in the repo and let them choose.
2. **Predict** - Ask the user to predict the path as a list of files/functions from entry point to response, before reading code.
3. **Trace hop by hop** - Starting from the entry point, for each hop:
   - Ask the user: "Where does this call go next?"
   - After their answer, confirm or correct with `path:line`.
   - Note what data shape is passed at that hop (types, key fields).
4. **Run it** - Suggest a concrete way to observe the flow at runtime: a debugger breakpoint location, a relevant test to run (`pytest -k ...`), or a temporary log line. Prefer the user running it themselves.
5. **Diagram** - Ask the user to draw a mermaid `sequenceDiagram` of the flow. Then review it against the code: wrong order, missing hops, wrong data. Only produce Claude's own version after the user's attempt, and show the differences.
6. **Reflect** - Ask: "Where could this flow fail? Where is the slowest or most expensive step?" (For AI systems: LLM calls, embedding calls, retrieval.)

## Rules
- Never write the full trace up front.
- Give hints ("look at what `router` registers") before answers.
- Use concrete names, strings and file paths from this repo, not abstract boxes.
