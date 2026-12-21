"""Split explicit numbered prompts without breaking ordinary multiline questions."""
import re


def questions(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    matches = [re.fullmatch(r"[0-9]+[.)]\s+(.+)", line) for line in lines]
    if len(lines) > 1 and all(matches):
        if len(lines) > 5:
            raise ValueError("Send up to five numbered questions at a time.")
        return [match.group(1) for match in matches]
    return [text.strip()]
