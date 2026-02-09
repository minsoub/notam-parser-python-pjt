# notam-pjt

항공고시보(NOTAM) 크롤링 및 파싱 프로젝트.  
[항공정보통합관리(AIM) 항공고시보](https://aim.koca.go.kr/xNotam/index.do?type=search&language=ko_KR)에서 발행일·시간으로 검색한 NOTAM을 수집하고, ICAO NOTAM 포맷으로 파싱해 텍스트로 저장합니다.

## NOTAM 포맷 (참고)

[FAA NOTAM Format](https://www.faa.gov/air_traffic/publications/atpubs/notam_html/chap8_section_1.html), ICAO 규격 기준:

- **Q line**: `Q) FIR/NOTAM_CODE/TRAFFIC/PURPOSE/SCOPE/LOWER/UPPER/COORDINATES_RADIUS`
- **A)** 항공장/FIR
- **B)** 시효 시작일시(UTC)
- **C)** 시효 종료일시(UTC)
- **D)** 일정(선택)
- **E)** 본문(평문)
- **F)** 하한고도(선택), **G)** 상한고도(선택)

## 환경 구성

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 사용법

### 크롤링 + 파싱 후 텍스트 저장

```bash
# 발행 시작일·종료일 지정 (필수)
python main.py --start 2025-02-01 --end 2025-02-07

# 공항/지역 코드 지정 (기본: RKSI)
python main.py --start 2025-02-01 --end 2025-02-07 --location RKSS

# 저장 디렉터리 지정 (기본: ./output)
python main.py --start 2025-02-01 --end 2025-02-07 --out ./output

# 검색 결과 HTML 저장 (폼/테이블 확인용)
python main.py --start 2025-02-01 --end 2025-02-07 --save-html
```

### 수집된 원문만 다시 파싱

```bash
# output/notam_raw.txt 가 있을 때, 크롤링 없이 파싱만 수행
python main.py --start 2025-02-01 --end 2025-02-07 --no-crawl
```

### 출력 파일

- `output/notam_raw.txt` — 수집한 NOTAM 원문
- `output/notam_parsed.txt` — 파싱된 NOTAM (항목별 정리)
- `output/notam_search_result.html` — `--save-html` 사용 시 검색 결과 HTML

## 프로젝트 구조

- `main.py` — CLI: 날짜/지역 설정, 크롤링·파싱 실행, 파일 저장
- `crawler.py` — aim.koca.go.kr 검색 요청 및 결과 HTML에서 NOTAM 텍스트 추출
- `notam_parser.py` — ICAO NOTAM 파서 (Q line, A~G 항목)
- `sample_notam.txt` — 파서 테스트용 샘플 NOTAM

## 참고

- 항공고시보 검색(전체): 발행일 기준 검색.  
  현재 유효 NOTAM만 보려면 사이트에서 "국내/외 유효 항공고시보" 메뉴를 이용하세요.
- 사이트 폼 필드명이 다를 수 있어, 검색이 실패하면 `--save-html`로 저장된 HTML을 확인한 뒤 `crawler.build_form_data()` 또는 `search_notam(..., form_overrides={...})` 에서 파라미터명을 맞춰 주세요.
