# 설치 및 실행

A4-2의 최상위 폴더에서 Python 3.10 이상으로 실행한다. 표준 라이브러리만 사용하며 검증 환경은 macOS, Python 3.10.22와 3.14.5다.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py --text '문의 user@domain.com, 02-123-4567, 2024년 1월 15일, 1억 2천만원, https://example.org/ 정말 좋지 않다'
python main.py --text '음식은 맛있는데 가격이 비싸요'
python main.py --mask '010-1234-5678 1234-5678-9012-3456 990101-1234567 서울시 종로구 예시로 100'
```

- `--text`의 JSON에는 정규화한 값(`fields`), 전체 점수와 단어별 내역(`sentiment`), 속성별 판정(`aspects`)이 담긴다. 첫 예시의 금액은 120000000, 감성 점수는 −3이다. 레이블 1은 긍정, 0은 부정이다.
- `--mask`는 가린 문자열만 출력한다. 예시 출력은 `010-****-5678 ****-****-****-3456 990101-******* 서울시 ***`이다. 명령 기록에 입력이 남을 수 있어 연습에는 가상 정보만 쓴다. 지원 형식을 벗어나면 노출될 수 있다.

## 데이터 준비와 평가

[검수한 NSMC 리뷰 2,000건](../data/nsmc_sample.tsv), [공통 분할](../data/split.csv), [직접 쓴 추출 문장](../data/extraction.tsv), [감성 사전](../data/lexicon.txt)은 A4-2에 포함한다. 기본 평가와 테스트는 이 파일들로 오프라인에서 바로 실행한다. 평가 전 NSMC 파일의 SHA-256을 검증한다.

```sh
python main.py --evaluate > /tmp/a4-2-results.json
diff -u docs/results.json /tmp/a4-2-results.json
python -m unittest discover -s tests -v
```

Python 3.10.22와 3.14.5에서 저장소에 포함할 파일만 복사한 별도 폴더로 평가를 재현했다. 기준 결과 JSON의 SHA-256은 `9e8bae863bc2e9be96208222b3c38849d838becd807aeb2f394138d23218a2e7`이다. 차이가 없으면 `diff` 출력이 없다. 테스트 10개에는 분할과 평가 결과의 재현 검증이 포함된다. [평가 결과](results.md)에서 집계표와 해석을 확인할 수 있다.

[NSMC 원본](https://raw.githubusercontent.com/e9t/nsmc/master/ratings.txt)을 이미 보관 중이면 그 로컬 파일도 명시적으로 지정할 수 있다. 아래 예시는 원본을 `data/ratings.txt`에 둔 경우다.

```sh
python main.py --evaluate --ratings data/ratings.txt --split data/split.csv
```

분할 파일은 UTF-8 CSV 또는 TSV로 `id,label,split` 세 열을 갖는다. 원본 레이블과 일치해야 하고 각 레이블에 train 800개와 test 200개가 있어야 한다. ID나 한글 음절만 남긴 본문이 중복되면 중단한다. 행 순서는 학습 부분집합 추출에 영향을 준다. 다른 파일로 실험할 때는 기준 결과 파일을 보존한다.
