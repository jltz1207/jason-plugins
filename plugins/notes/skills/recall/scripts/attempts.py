"""Read a question's record: how each attempt went, and whether its answer changed since."""


def before(question, day):
    """The attempts made before the issue of `day`."""
    return [h for h in question["history"] if h["date"] < day]


def result_since(question, day):
    """How the question went in the issue published on `day`: "recalled", "peeked" or None."""
    if not question["history"] or question["history"][-1]["date"] < day:
        return None
    return question["history"][-1].get("result", "recalled")


def streak(history):
    """Times recalled in a row, counted back from the last attempt. Entries without a result are recalled ones."""
    count = 0
    for attempt in reversed(history):
        if attempt.get("result") == "peeked":
            break
        count += 1
    return count


def outdated(question, history):
    """Did the answer change after these attempts, so that the user remembers the old one?"""
    return bool(history) and len(history) <= question.get("updated", {}).get("attempts", 0)


def kind(question, history):
    """Which part of the issue the question belongs to after these attempts."""
    if not history:
        return "new"
    return "review" if streak(history) and not outdated(question, history) else "relearn"
