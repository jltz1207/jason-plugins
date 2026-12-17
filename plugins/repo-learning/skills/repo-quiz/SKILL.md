---
name: repo-quiz
description: Quiz the user on their understanding of a repo with questions grounded in the actual code, then grade answers with file:line evidence. Use when the user runs /repo-quiz or wants to test their understanding after exploring a repo.
argument-hint: "[number of questions]"
---

# Repo Quiz

Test whether the user really understands the repo. Every question must be answerable from the actual code. Replies in Traditional Chinese (港台用詞); keep technical terms, identifiers and paths in English.

## Steps

1. Read enough of the repo to write good questions (entry points, data models, core flows, config).
2. Ask 5 questions by default (or the number given as the argument), ONE at a time. Mix these types:
   - **Location**: "Where is X handled?"
   - **Data flow**: "What happens to the input after Y returns?"
   - **Why**: "Why is Z an async function / separate module / cached?"
   - **Change impact**: "If you change the chunk size here, what else breaks or needs re-running?"
   - **Failure**: "What happens if the LLM/API call in W times out?"
3. After each answer, grade it (correct / partly / wrong), cite the evidence as `path:line`, and explain briefly. If wrong, give a hint and let the user retry once before revealing.
4. At the end: score, the weakest area, and 1-2 specific files or flows to study next.

## Rules
- Prefer "why" and "change impact" questions over trivia.
- Do not reveal answers in the question text.
- Increase difficulty if the user answers easily.
