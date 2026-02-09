"""
항공고시보 NOTAM 크롤러 (aim.koca.go.kr).

검색 페이지: https://aim.koca.go.kr/xNotam/index.do?type=search&language=ko_KR
날짜(발행 시작/종료)로 검색하여 NOTAM 목록 및 본문을 수집합니다.
"""

import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://aim.koca.go.kr"
SEARCH_PAGE = f"{BASE_URL}/xNotam/index.do"
# 유효 항공고시보 검색 (JSON 반환)
SEARCH_ACTION = f"{BASE_URL}/xNotam/searchValidNotam.do"

# 기본 헤더 (한국어 사이트)
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
    "Content-Type": "application/x-www-form-urlencoded",
}


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update(DEFAULT_HEADERS)
    s.timeout = 30
    return s


def _date_str(d: datetime) -> str:
    """YYYYMMDD"""
    return d.strftime("%Y%m%d")


def _time_str(d: datetime) -> str:
    """HHMM"""
    return d.strftime("%H%M")


def fetch_search_page(session: requests.Session | None = None) -> tuple[requests.Session, str]:
    """검색 페이지 GET 후 세션과 HTML 반환."""
    session = session or _session()
    params = {"type": "search", "language": "ko_KR"}
    r = session.get(SEARCH_PAGE, params=params)
    r.raise_for_status()
    r.encoding = r.apparent_encoding or "utf-8"
    return session, r.text


def build_form_data(
    start_date: datetime,
    end_date: datetime,
    location: str = "RKSI",
    series: str = "",
    notam_no: str = "",
    text_keyword: str = "",
    start_time: str | None = None,
    end_time: str | None = None,
) -> dict[str, str]:
    """
    검색 폼 데이터 구성 (aim.koca 실제 폼 필드명).
    sch_inorout: sch-inorout-d(국내), sch-inorout-i(국제)
    """
    data: dict[str, str] = {
        "sch_from_date": _date_str(start_date),
        "sch_to_date": _date_str(end_date),
        "sch_airport": location,
        "sch_series": series,
        "sch_notam_no": notam_no,
        "sch_full_text": text_keyword,
        "sch_inorout": "sch-inorout-d",
        "language": "ko_KR",
    }
    if start_time is not None:
        data["sch_from_time"] = start_time
    if end_time is not None:
        data["sch_to_time"] = end_time
    return data


def search_notam(
    start_date: datetime,
    end_date: datetime,
    location: str = "RKSI",
    session: requests.Session | None = None,
    form_overrides: dict[str, str] | None = None,
    save_html_path: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
) -> str:
    """
    발행일(·시간) 기준으로 NOTAM 검색 후 결과 HTML 반환.
    사이트 폼 필드명이 다를 경우 form_overrides로 덮어쓸 수 있음.
    """
    session = session or _session()
    fetch_search_page(session)

    form = build_form_data(
        start_date, end_date, location=location,
        start_time=start_time, end_time=end_time,
    )
    if form_overrides:
        form.update(form_overrides)

    r = session.post(SEARCH_ACTION, data=form, params={"language": "ko_KR"})
    r.raise_for_status()
    r.encoding = r.apparent_encoding or "utf-8"
    html = r.text

    if save_html_path:
        Path(save_html_path).write_text(html, encoding="utf-8")

    return html


def _normalize_notam_same_line_items(text: str) -> str:
    """한 줄에 붙은 A)B)C) 등을 줄 단위로 분리해 파서가 인식하도록 함. NOTAM 종류(NOTAMN 등)는 raw에 유지."""
    # (A0032/26 NOTAMN  -> (A0032/26)\nNOTAMN\n (type 파싱용 유지)
    text = re.sub(r"\(([A-Z]\d{4}/\d{2})\s+NOTAM([NCR])\s*", r"(\1)\nNOTAM\2\n", text)
    for letter in "BCDEFG":
        text = re.sub(rf"([ \t])({letter})\)", r"\n\2)", text)
    return text


def extract_notam_texts_from_json(json_text: str) -> list[str]:
    """
    검색 결과 JSON에서 NOTAM 본문(FULL_TEXT) 추출.
    응답 형식: {"DATA": [{"FULL_TEXT": "..."}, ...], "Total": n}
    """
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError:
        return []
    items = data.get("DATA") if isinstance(data, dict) else []
    if not isinstance(items, list):
        return []
    texts = []
    for item in items:
        if isinstance(item, dict) and "FULL_TEXT" in item:
            raw = item["FULL_TEXT"].strip()
            if raw:
                raw = _normalize_notam_same_line_items(raw)
                texts.append(_normalize_notam_block(raw))
    return texts


def extract_notam_texts_from_html(html: str) -> list[str]:
    """
    검색 결과 HTML에서 NOTAM 본문 텍스트들을 추출.
    테이블/리스트 구조에 맞게 파싱. (사이트 구조에 따라 셀렉터 조정 필요)
    """
    soup = BeautifulSoup(html, "html.parser")

    texts: list[str] = []

    # 1) 테이블에서 NOTAM 텍스트가 있는 셀 찾기
    for table in soup.find_all("table"):
        for row in table.find_all("tr"):
            cells = row.find_all(["td", "th"])
            for cell in cells:
                raw = cell.get_text(separator="\n", strip=True)
                if _looks_like_notam(raw):
                    texts.append(_normalize_notam_block(raw))

    # 2) pre, .notam-text 등 블록
    for tag in soup.find_all(["pre", "div", "span"], class_=re.compile(r"notam|text|content", re.I)):
        raw = tag.get_text(separator="\n", strip=True)
        if _looks_like_notam(raw):
            texts.append(_normalize_notam_block(raw))

    # 3) 전체 본문에서 NOTAM 패턴으로 분리 (Q) 또는 A) B) C) E) 등)
    if not texts:
        body = soup.get_text(separator="\n", strip=True)
        chunks = _split_raw_into_notam_blocks(body)
        texts.extend(chunks)

    return list(dict.fromkeys(texts))  # 중복 제거 유지


def _looks_like_notam(s: str) -> bool:
    if len(s) < 20:
        return False
    # Q) 라인 또는 A) B) E) 등이 있거나, NOTAM 번호 패턴
    if re.search(r"Q\)\s*\w+/\w+/\w+", s):
        return True
    if re.search(r"[A-G]\)", s) and re.search(r"[A-Z]\d{4}/\d{2}", s):
        return True
    return False


def _normalize_notam_block(s: str) -> str:
    s = s.strip()
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s


def _split_raw_into_notam_blocks(body: str) -> list[str]:
    """본문에서 NOTAM 번호(A1234/24) 또는 Q) 로 시작하는 블록으로 분리."""
    blocks: list[str] = []
    # NOTAM 번호로 스플릿
    parts = re.split(r"\n\s*\(?([A-Z]\d{4}/\d{2})\)?\s*\n", body)
    if len(parts) <= 1:
        if _looks_like_notam(body):
            blocks.append(_normalize_notam_block(body))
        return blocks
    for i in range(1, len(parts), 2):
        notam_id = parts[i] if i < len(parts) else ""
        content = (parts[i + 1] if i + 1 < len(parts) else "").strip()
        block = f"({notam_id})\n{content}" if notam_id else content
        if _looks_like_notam(block):
            blocks.append(_normalize_notam_block(block))
    return blocks


def crawl_and_collect_raw(
    start_date: datetime,
    end_date: datetime,
    location: str = "RKSI",
    out_path: str | None = None,
    delay_seconds: float = 1.0,
    save_html_path: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
) -> list[str]:
    """
    검색 실행 후 NOTAM 원문 목록 반환. optionally 저장.
    save_html_path: 검색 결과 HTML 저장 경로 (폼/테이블 확인용).
    start_time/end_time: "HHMM" 형식(선택).
    """
    response_text = search_notam(
        start_date, end_date, location=location, save_html_path=save_html_path,
        start_time=start_time, end_time=end_time,
    )
    time.sleep(delay_seconds)

    # API가 JSON을 반환하면 JSON에서 추출, 아니면 HTML 파싱
    raw_notams = extract_notam_texts_from_json(response_text)
    if not raw_notams:
        raw_notams = extract_notam_texts_from_html(response_text)

    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n\n========== NOTAM RAW ==========\n\n")
            for i, t in enumerate(raw_notams, 1):
                f.write(f"--- NOTAM {i} ---\n\n")
                f.write(t)
                f.write("\n\n")
    return raw_notams
