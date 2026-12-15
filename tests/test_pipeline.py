import json
import unittest

from src.evaluation import evaluate, extraction_metrics, load
from src.extraction import extract, mask
from src.sentiment import ROOT, WORDS, analyze, aspects


class ExtractionTests(unittest.TestCase):
    def test_combined(self):
        result = extract("A.B@TEAM.Example.kr로 02 123 4567, 2024년 2월 29일, 1억 2천만원, $100, https://EXAMPLE.org/a?q=1")
        self.assertEqual(result, {"email": ["A.B@team.example.kr"], "phone": ["02-123-4567"],
                                  "date": ["2024-02-29"], "money": [120000000, 100],
                                  "url": ["https://example.org/a?q=1"]})
        self.assertEqual(extract("₩1만원")["money"], [10000])
        self.assertEqual(extract("1만원,2만원")["money"], [10000, 20000])
        self.assertEqual(extract("₩1만원,₩2만원,$100,$1,200")["money"], [10000, 20000, 100, 1200])

    def test_invalid(self):
        self.assertFalse(any(extract("x..y@example.org 2023/02/29 2020-01/02 010-23-456").values()))
        for text in ("1.5만원", "₩1.5만원", "12,34원", "₩12,34원", "$12,34", "$1.50"):
            self.assertEqual(extract(text)["money"], [], text)

    def test_private(self):
        for sep in ("-", " "):
            original = ("010-1234-5678 1234-5678-9012-3456 990101-1234567 "
                        "서울시 종로구 예시로 100 201동 102호 a@example.org").replace("-", sep)
            self.assertEqual(mask(original),
                             "010-****-5678 ****-****-****-3456 990101-******* 서울시 *** ***@example.org")
        self.assertEqual(mask("1111222233334444"), "****-****-****-4444")

    def test_fixture(self):
        self.assertEqual(len(extraction_metrics()["errors"]), 10)


class SentimentTests(unittest.TestCase):
    def test_dictionary(self):
        self.assertGreaterEqual(len(WORDS), 200)
        self.assertGreaterEqual(sum(kind == "movie" for _, kind in WORDS.values()), 30)

    def test_modifiers(self):
        for text, value in [("좋지 않다", -2), ("매우 좋다", 3), ("정말 맛있지 않았어요", -3),
                            ("좋지 않지 않다", 2), ("좋지 않았지 않다", 2), ("안 나쁘다", 2),
                            ("좋지 못하다", -2), ("훌륭하지 않다", -3), ("안 좋지 않다", 2)]:
            self.assertEqual(analyze(text)["score"], value, text)
        self.assertEqual(analyze("매우 좋지 않다", modifiers=False)["score"], 2)

    def test_context(self):
        self.assertEqual(analyze("참 잘한다ㅋㅋ")["score"], -2)
        self.assertEqual(analyze("연기가 죽여준다")["score"], 3)
        self.assertEqual(analyze("사람을 죽여")["score"], 0)
        self.assertGreater(analyze("가격이 싸요")["score"], 0)
        self.assertLess(analyze("싸 보여요")["score"], 0)

    def test_aspects(self):
        result = aspects("음식은 맛있는데 가격이 비싸요")
        self.assertEqual([result[k]["label"] for k in ("음식", "가격")], [1, 0])


class ReproductionTests(unittest.TestCase):
    def test_split(self):
        train, test = load()
        self.assertEqual(len(train), 1600)
        self.assertEqual(len(test), 400)
        self.assertEqual(len({row[0] for row in train + test}), 2000)

    def test_results(self):
        expected = json.loads((ROOT / "docs/results.json").read_text(encoding="utf8"))
        self.assertEqual(evaluate(), expected)
