"""Validate the paired sample, evaluate extraction and compare sentiment models."""
import csv
import hashlib
import math
import random
from collections import Counter
from pathlib import Path

from .extraction import FIELDS, extract
from .sentiment import ROOT, analyze

DATA = ROOT / "data"
DEFAULT_SPLIT = DATA / "split.csv"
DEFAULT_RATINGS = DATA / "nsmc_sample.tsv"
SAMPLE_SHA256 = "1241b628ffb9acbcaf7f96d27961bc555598c5b493d03829d2000bc10734cbc5"
CORPUS_SHA256 = "7d1d8e66323eb5a64feb2e299178f58827d8302111c434195dfeef48506e1256"


def load(split=DEFAULT_SPLIT, ratings=DEFAULT_RATINGS):
    path = Path(ratings)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() not in {SAMPLE_SHA256, CORPUS_SHA256}:
        raise ValueError(f"NSMC 데이터 SHA-256 불일치: {path}")
    with Path(split).open(encoding="utf-8-sig") as file:
        header = file.readline()
        file.seek(0)
        rows = list(csv.DictReader(file, delimiter="\t" if "\t" in header else ","))
    ids = {row["id"] for row in rows}
    if len(ids) != len(rows):
        raise ValueError("중복 ID")
    selected = {}
    for line in raw.decode().splitlines()[1:]:
        key, text, label = line.split("\t")
        if key in ids:
            selected[key] = (key, text.strip(), int(label))
    groups = {"train": [], "test": []}
    seen = set()
    for row in rows:
        key = row["id"]
        if key not in selected or int(row["label"]) != selected[key][2]:
            raise ValueError(f"ID 또는 레이블 불일치 {key}")
        item = selected[key]
        canonical = "".join(ch for ch in item[1] if "가" <= ch <= "힣")
        if not canonical or canonical in seen:
            raise ValueError(f"빈 한글 본문 또는 중복 {key}")
        seen.add(canonical)
        groups[row["split"]].append(item)
    for part, size in (("train", 800), ("test", 200)):
        if Counter(row[2] for row in groups[part]) != {0: size, 1: size}:
            raise ValueError(f"{part} 레이블별 {size}건 필요")
    return groups["train"], groups["test"]


def ratio(a, b):
    return round(a / b, 6) if b else 0.0


def extraction_metrics():
    totals = {k: Counter() for k in FIELDS}
    errors = []
    with (DATA / "extraction.tsv").open(encoding="utf8") as file:
        for line, row in enumerate(csv.DictReader(file, delimiter="\t"), 2):
            found = extract(row["text"])
            expected = row["expected"]
            answers = Counter(expected.split("|")) if expected else Counter()
            for field in FIELDS:
                gold = answers if field == row["field"] else Counter()
                predicted = Counter(map(str, found[field]))
                tp = (gold & predicted).total()
                totals[field].update(tp=tp, fp=predicted.total() - tp, fn=gold.total() - tp)
                if gold != predicted:
                    errors.append(dict(line=line, field=field, gold=list(gold.elements()), found=found[field]))
    for counts in totals.values():
        t = counts["tp"]
        counts.update(precision=ratio(t, t + counts["fp"]), recall=ratio(t, t + counts["fn"]))
    return {"fields": totals, "errors": errors}


def grams(text):
    text = "".join(text.split())
    return Counter(text[i:i+n] for n in (1, 2, 3) for i in range(len(text) - n + 1))


def unit(vector):
    norm = math.sqrt(sum(x*x for x in vector.values())) or 1
    return {k: v / norm for k, v in vector.items()}


def tfidf(train, test):
    documents = [(grams(text), label) for _, text, label in train]
    df = Counter()
    for doc, _ in documents:
        df.update(doc.keys())
    idf = {k: 1 + math.log((1 + len(train)) / (1 + freq)) for k, freq in df.items()}

    def vector(doc):
        return unit({k: n * idf[k] for k, n in doc.items() if k in idf})

    centers = [Counter(), Counter()]
    for doc, label in documents:
        centers[label].update(vector(doc))
    centers = list(map(unit, centers))
    for _, text, _ in test:
        v = vector(grams(text))
        scores = [sum(x * center.get(k, 0) for k, x in v.items()) for center in centers]
        yield int(scores[1] > scores[0])


def metrics(test, predictions):
    table = Counter((row[2], p) for row, p in zip(test, predictions, strict=True))
    tp, tn, fp, fn = (table[key] for key in ((1, 1), (0, 0), (0, 1), (1, 0)))
    return dict(tp=tp, tn=tn, fp=fp, fn=fn, accuracy=ratio(tp + tn, len(test)),
                f1=ratio(2*tp, 2*tp + fp + fn))


def evaluate(split=DEFAULT_SPLIT, ratings=DEFAULT_RATINGS):
    train, test = load(split, ratings)
    rules = {}
    for name, modifiers, context in (("lexicon", False, False), ("modifiers", True, False),
                                     ("full", True, True)):
        rules[name] = [analyze(text, modifiers=modifiers, context=context)["label"]
                       for _, text, _ in test]
    rng = random.Random(42)
    groups = [[row for row in train if row[2] == label] for label in (0, 1)]
    for group in groups:
        rng.shuffle(group)
    ordered = [row for pair in zip(*groups) for row in pair]
    sentiment = {name: metrics(test, predictions) for name, predictions in rules.items()}
    for n in (10, 100, 1000, 1600):
        sentiment[f"tfidf_{n}"] = metrics(test, tfidf(ordered[:n], test))
    return {
        "split_sha256": hashlib.sha256(Path(split).read_bytes()).hexdigest(),
        "extraction": extraction_metrics(),
        "sentiment": sentiment,
        "changed": [row[0] for i, row in enumerate(test) if rules["lexicon"][i] != rules["modifiers"][i]],
        "errors": [row[0] for i, row in enumerate(test) if row[2] != rules["full"][i]],
    }
