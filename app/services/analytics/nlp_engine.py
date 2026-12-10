import re
import math
from functools import lru_cache

import spacy

ENGINE_ID = "sustainability-nlp-v1"


@lru_cache(maxsize=1)
def pipeline():
    nlp = spacy.blank("en")
    nlp.add_pipe("sentencizer")
    return nlp


CHANGE = re.compile(
    r"^(?:our\s+)?scope\s+([123])\s+emissions\s+"
    r"(?:have\s+)?"
    r"(decreased|reduced|fell|increased|rose|grew)"
    r"\s+by\s+(\d+(?:\.\d+)?)\s*"
    r"(?:%|percent)\s*[.!]?$",
    re.I,
)

ENVIRONMENT = re.compile(
    r"\b(emissions?|carbon|climate|sustainab\w*|"
    r"net.zero|environmental|green)\b",
    re.I,
)

TARGET = re.compile(
    r"\b(aim|target|intend|plan|aspire|hope|commit|will)\b",
    re.I,
)

NEUTRAL = re.compile(
    r"\b(carbon.neutral|net.zero|zero.emissions|"
    r"climate.neutral)\b",
    re.I,
)


def extract_claims(text):

    if not isinstance(text, str):
        raise ValueError("Report must contain text")

    if not 1 <= len(text.strip()) <= 30000:
        raise ValueError("Invalid report length")

    results = []

    for sentence in pipeline()(text).sents:

        original = sentence.text.strip()

        if not ENVIRONMENT.search(original):
            continue

        item = {
            "sentence": original,
            "start_character": sentence.start_char,
            "end_character": sentence.end_char,
        }

        match = CHANGE.fullmatch(original)

        if TARGET.search(original):

            item["type"] = "future_target"

        elif match:

            scope, direction, value = match.groups()
            percentage = float(value)

            if direction.lower() in {
                "decreased", "reduced", "fell"
            }:
                percentage = -percentage

            if not math.isfinite(percentage) or percentage < -100:

                item["type"] = "invalid_quantitative_claim"

            else:

                item.update({
                    "type": "quantitative_emissions_change",
                    "scope": int(scope),
                    "claimed_change_pct": percentage,
                })

        elif NEUTRAL.search(original):

            item["type"] = "neutrality_claim"

        else:

            item["type"] = "unresolved_environmental_claim"

        results.append(item)

    return results
