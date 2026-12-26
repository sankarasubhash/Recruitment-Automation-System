import re
from collections.abc import Sequence
from difflib import SequenceMatcher


_STOP_WORDS = {
    "about", "after", "all", "also", "and", "any", "are", "because", "been",
    "being", "best", "but", "can", "could", "describe", "did", "does", "during",
    "for", "from", "give", "has", "have", "how", "into", "its", "job", "more",
    "most", "much", "not", "our", "out", "please", "should", "some", "such",
    "tell", "than", "that", "the", "their", "them", "then", "there", "these",
    "they", "this", "through", "time", "was", "were", "what", "when", "where",
    "which", "while", "who", "why", "will", "with", "would", "your",
}

_CONTEXT_SYNONYMS = {
    "challenge": {"problem", "issue", "incident", "difficult"},
    "collaboration": {"collaborate", "collaborated", "team", "teammate", "partner"},
    "result": {"outcome", "impact", "improved", "reduced", "resolved", "faster"},
    "responsibility": {"task", "role", "work", "own"},
    "experience": {"project", "built", "developed", "worked"},
    "prioritize": {
        "prioritized", "priority", "priorities", "deadline", "urgent", "dependencies",
    },
    "feedback": {
        "review", "reviewer", "suggestion", "criticism", "concern", "response",
    },
    "respond": {"responded", "addressed", "updated", "changed", "added", "implemented"},
    "openness": {"accepted", "acted", "addressed", "responded", "changed"},
    "improvement": {"improved", "updated", "changed", "prevented"},
    "mistake": {"error", "missed", "overlooked", "failure"},
    "learning": {"learned", "lesson", "regression", "now"},
    "behavior": {"approach", "practice", "habit", "checklist"},
    "change": {"changed", "updated", "fixed", "adjusted", "added", "verified"},
    "quality": {"test", "testing", "validation", "reliable", "correctness"},
    "explain": {"communicate", "communication", "audience", "plain"},
    "learn": {"learning", "improve", "growth", "goal"},
    "apply": {"used", "use", "applied"},
}

_ACTION_WORDS = {
    "added", "asked", "built", "changed", "checked", "communicated", "confirmed",
    "created", "designed", "developed", "diagnosed", "delivered", "explained",
    "fixed", "improved", "implemented", "identified", "inspected", "measured",
    "monitored", "planned", "prioritized", "reduced", "removed", "reproduced",
    "prevented", "reviewed", "shipped", "split", "succeeded", "tested", "updated",
    "validated", "verified", "wrote",
}

_RESULT_WORDS = {
    "benefit", "faster", "fewer", "improved", "impact", "increased", "outcome",
    "prevented", "reduced", "result", "resolved", "saved", "succeeded",
    "successful", "successfully",
}

_CONCRETE_WORDS = {
    "api", "apis", "database", "data", "endpoint", "feature", "incident",
    "project", "production", "report", "service", "team", "test", "tests",
    "user", "users",
}


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _has_specific_example(answer: str, tokens: set[str]) -> int:
    has_example_marker = bool(
        re.search(
            r"\b(for example|in my (?:last|previous) (?:project|role|job)|once|when i|during (?:a|an|the))\b",
            answer,
            flags=re.IGNORECASE,
        )
    )
    has_concrete_detail = bool(tokens & _CONCRETE_WORDS) or bool(
        re.search(r"\b\d+(?:\.\d+)?%?\b", answer)
    )
    has_first_person = bool(re.search(r"\b(i|we|my|our)\b", answer, flags=re.IGNORECASE))

    if has_example_marker and has_concrete_detail:
        return 2
    if has_concrete_detail and has_first_person:
        return 1
    if has_example_marker or has_concrete_detail:
        return 1
    return 0


def _is_copied(answer: str, previous_answers: Sequence[str]) -> bool:
    answer_tokens = _tokens(answer)
    if len(answer_tokens) < 8:
        return False

    for previous_answer in previous_answers:
        previous_tokens = _tokens(previous_answer)
        if len(previous_tokens) >= 8 and SequenceMatcher(
            None, answer_tokens, previous_tokens
        ).ratio() >= 0.88:
            return True
    return False


def score_answer(
    answer_text: str,
    question_text: str,
    expected_points: Sequence[str],
    previous_answers: Sequence[str] = (),
) -> tuple[float, str]:
    """Score an answer with a deterministic, explainable mock rubric."""
    answer = answer_text.strip()
    answer_tokens = _tokens(answer)
    if not answer_tokens:
        return 0.0, "No answer was provided. Respond directly with an example, actions, and a result."

    context_tokens = {
        token
        for token in _tokens(f"{question_text} {' '.join(expected_points)}")
        if token not in _STOP_WORDS and len(token) > 2
    }
    expanded_context = set(context_tokens)
    for concept, synonyms in _CONTEXT_SYNONYMS.items():
        if concept in context_tokens or context_tokens.intersection(synonyms):
            expanded_context.add(concept)
            expanded_context.update(synonyms)

    answer_terms = {
        token for token in answer_tokens if token not in _STOP_WORDS and len(token) > 2
    }
    relevance_score = min(3, len(answer_terms & expanded_context))
    example_score = _has_specific_example(answer, set(answer_tokens))
    action_count = len(answer_terms & _ACTION_WORDS)
    has_result = bool(answer_terms & _RESULT_WORDS)
    action_result_score = min(2, action_count) + int(has_result)
    word_count = len(answer_tokens)
    detail_score = 2 if word_count >= 25 else 1 if word_count >= 10 else 0

    score = float(
        relevance_score + example_score + action_result_score + detail_score
    )
    copied = _is_copied(answer, previous_answers)
    if copied or relevance_score == 0:
        score = min(score, 2.0)

    rubric = (
        f"Mock rubric - relevance {relevance_score}/3, example {example_score}/2, "
        f"actions/results {action_result_score}/3, detail {detail_score}/2."
    )
    if copied:
        suggestion = " This closely repeats an earlier answer; tailor it to this question."
    elif relevance_score == 0:
        suggestion = " This does not address the question; focus on the specific topic asked."
    else:
        suggestions = []
        if example_score < 2:
            suggestions.append("Add a concrete situation or project.")
        if action_result_score < 3:
            suggestions.append("Explain what you did and the outcome.")
        if detail_score < 2:
            suggestions.append("Add enough detail to show your reasoning.")
        if suggestions:
            suggestion = " " + " ".join(suggestions)
        else:
            suggestion = " Strong, relevant answer with a concrete example and clear impact."

    return score, rubric + suggestion
