"""Korean lexicon scoring with local modifiers and explicit contextual overrides."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_words():
    words = {}
    for line in (ROOT / "data/lexicon.txt").read_text(encoding="utf8").splitlines():
        if line and not line.startswith("#"):
            category, score, *forms = line.split()
            for word in forms:
                if word in words:
                    raise ValueError(word)
                words[word] = (int(score), category)
    return words


WORDS = load_words()
# Longest lexicon prefix wins over a shorter stem within the same word.
PREFIX = re.compile("|".join(map(re.escape, sorted(WORDS, key=len, reverse=True))))
# Separate Korean syllables from laughter consonants, digits and clause boundaries.
TOKEN = re.compile(r"[가-힣]+|[ㄱ-ㅎ]+|[0-9]+|[.!?,;\n]")
# Split on explicit particles to avoid reading 맛 in 맛있다 as an aspect.
ASPECT = re.compile(r"(음식|가격|서비스|배송|품질|연기|연출|스토리|결말|음악|영상|배우|각본|분위기)(?:은|는|이|가|도|만|은요|는요|(?=\s))")
# Only invert explicit praise followed by negative evidence, or sarcastic idioms.
IRONY = re.compile(r"(?:참|정말|아주)\s*(?:잘|대단|훌륭|좋).{0,15}(?:망쳤|망했|엉망|시간\s*낭비)|(?:참|아주)\s*잘(?:도|한다[ㅋㅎ]+)")
# Substitutions encode the local meaning for a small set of ambiguous predicates.
CONTEXT = [
    (re.compile(r"(?:연기|영상미|음악|액션|맛)(?:이|가|은|는)?\s*죽여(?:요|준다|주네)?"), " 최고 "),
    # Killing a person in the story carries no evaluation by itself.
    (re.compile(r"(?:사람|주인공|범인)(?:을|를)\s*죽여"), " "),
    # Cheap prices versus cheap-looking production.
    (re.compile(r"가격(?:은|이|도)?\s*싸(?:요|다|네|고)"), " 저렴 "),
    (re.compile(r"싸\s*보(?:이|여|인)"), " 조잡 "),
]
BOOST = {"매우": 1.5, "정말": 1.5, "너무": 1.5, "진짜": 1.5, "아주": 1.5, "엄청": 2, "완전": 2, "조금": 0.5}
# A single negator may have an ending. Repeating the group handles a double negative.
AFTER = re.compile(r"하?(?:지|진|지는|지도|지가|지만은)\s*(?:않았|못하|못했|못해|않아|않은|않는|않을|않)")
# Attached forms such as 안좋다, 못본다. Match only at the beginning.
BEFORE = re.compile(r"^(?:안|못)(?=[가-힣])")


def _count_negations(suffix):
    """Count up to two negators immediately following a predicate."""
    count = 0
    while count < 2 and (match := AFTER.match(suffix)):
        count += 1
        suffix = suffix[match.end():].lstrip()
    return count


def analyze(text, *, modifiers=True, context=True):
    if context and IRONY.search(text):
        return {"score": -2, "label": 0, "terms": [{"irony": -2}]}
    if context:
        for pattern, replacement in CONTEXT:
            text = pattern.sub(replacement, text)
    tokens = TOKEN.findall(text)
    terms = []
    weight, neg = 1, 0
    for i, token in enumerate(tokens):
        if token in BOOST:
            weight *= BOOST[token]
            continue
        if token in {"안", "못", "전혀", "절대"}:
            neg += token in {"안", "못"}
            continue
        if modifiers and i and tokens[i - 1].endswith(("지", "지도", "지는")) and token.startswith(("못하", "못해", "못했")):
            continue
        match = PREFIX.match(token)
        if not match and BEFORE.match(token):
            neg += 1
            match = PREFIX.match(token[1:])
        if match:
            word = match.group()
            base = WORDS[word][0]
            ending = match.string[match.end():]
            suffix = " ".join([ending, *tokens[i + 1:i + 4]]).lstrip()
            neg += _count_negations(suffix)
            value = base * (-1) ** neg * weight if modifiers else base
            terms.append({"word": word, "base": base, "negations": neg, "weight": weight, "value": value})
        weight, neg = 1, 0
    score = sum(term["value"] for term in terms)
    return {"score": score, "label": int(score > 0), "terms": terms}


def aspects(text):
    hits = list(ASPECT.finditer(text))
    result = {}
    for i, match in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        part = analyze(text[match.start():end])
        result.setdefault(match[1], 0)
        result[match[1]] += part["score"]
    return {key: {"score": score, "label": int(score > 0)} for key, score in result.items()}
