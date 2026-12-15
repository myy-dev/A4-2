"""Command-line interface for single inputs and complete evaluations."""
import argparse
import json
from pathlib import Path

from src.evaluation import DEFAULT_RATINGS, DEFAULT_SPLIT, evaluate
from src.extraction import extract, mask
from src.sentiment import analyze, aspects


def main():
    parser = argparse.ArgumentParser(description="정보 추출·감성 분석")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--text", help="원문에서 정규화된 정보와 감성 추출")
    mode.add_argument("--mask", help="개인정보를 가린 문장만 반환")
    mode.add_argument("--evaluate", action="store_true", help="전체 평가")
    parser.add_argument("--split", type=Path, default=DEFAULT_SPLIT, help="로컬 ID·레이블 분할 파일")
    parser.add_argument("--ratings", type=Path, default=DEFAULT_RATINGS,
                        help="로컬 NSMC 표본 또는 ratings.txt 원본 (기본값 data/nsmc_sample.tsv)")
    args = parser.parse_args()
    if args.mask is not None:
        print(mask(args.mask))
        return
    if args.evaluate:
        result = evaluate(args.split, args.ratings)
    else:
        result = {"fields": extract(args.text), "sentiment": analyze(args.text),
                  "aspects": aspects(args.text)}
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
