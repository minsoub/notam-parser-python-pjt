"""
notam-pjt: 항공고시보 NOTAM 크롤링 및 파싱.

사용법:
  python main.py --start 2025-02-01 --end 2025-02-07
  python main.py --start 2025-02-01 --end 2025-02-07 --location RKSS --out ./output
"""

import argparse
from datetime import datetime
from pathlib import Path

import re

from crawler import crawl_and_collect_raw, search_notam
from notam_parser import (
    format_notam_records_txt,
    parse_notam,
    parsed_to_notam_records,
)


def _looks_like_notam(s: str) -> bool:
    if len(s) < 20:
        return False
    return bool(re.search(r"Q\)\s*\w+/\w+", s) or re.search(r"[A-G]\)", s))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="항공고시보(aim.koca.go.kr) NOTAM 크롤링 및 파싱. 날짜로 검색 후 원문·파싱 결과를 텍스트로 저장합니다."
    )
    parser.add_argument(
        "--start",
        required=True,
        metavar="YYYY-MM-DD",
        help="발행 시작일",
    )
    parser.add_argument(
        "--end",
        required=True,
        metavar="YYYY-MM-DD",
        help="발행 종료일",
    )
    parser.add_argument(
        "--start-time",
        metavar="HHMM",
        default=None,
        help="발행 시작 시각 (예: 0000). 선택",
    )
    parser.add_argument(
        "--end-time",
        metavar="HHMM",
        default=None,
        help="발행 종료 시각 (예: 0717). 선택",
    )
    parser.add_argument(
        "--location",
        default="RKSI",
        help="공항/지역 코드 (예: RKSI, RKSS). 기본 RKSI",
    )
    parser.add_argument(
        "--out",
        type=str,
        default="./output",
        help="저장 디렉터리 (기본: ./output)",
    )
    parser.add_argument(
        "--no-crawl",
        action="store_true",
        help="크롤링 건너뛰고 기존 output 폴더의 raw 파일만 파싱",
    )
    parser.add_argument(
        "--save-html",
        action="store_true",
        help="검색 결과 HTML을 output/notam_search_result.html 로 저장 (디버깅용)",
    )
    args = parser.parse_args()

    start_d = datetime.strptime(args.start, "%Y-%m-%d")
    end_d = datetime.strptime(args.end, "%Y-%m-%d")
    start_time = getattr(args, "start_time", None) or None
    end_time = getattr(args, "end_time", None) or None
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    raw_path = out_dir / "notam_raw.txt"
    parsed_path = out_dir / "notam_parsed.txt"

    if args.no_crawl:
        if not raw_path.exists():
            print("--no-crawl 사용 시 기존 notam_raw.txt가 필요합니다.")
            return
        raw_text = raw_path.read_text(encoding="utf-8")
        raw_list = []
        for part in raw_text.split("--- NOTAM "):
            part = part.strip()
            if not part or "========== NOTAM RAW ==========" in part:
                continue
            # "1 ---\n\n(actual notam text)" 형태에서 본문만 추출
            if "---" in part:
                _, _, body = part.partition("---")
                part = body.strip()
            if part:
                raw_list.append(part)
    else:
        print(f"검색: {args.start} {start_time or ''} ~ {args.end} {end_time or ''}, location={args.location}")
        try:
            raw_list = crawl_and_collect_raw(
                start_d,
                end_d,
                location=args.location,
                out_path=str(raw_path),
                save_html_path=str(out_dir / "notam_search_result.html")
                if args.save_html
                else None,
                start_time=start_time,
                end_time=end_time,
            )
            print(f"수집 NOTAM 수: {len(raw_list)}")
        except Exception as e:
            print(f"크롤링 오류 (사이트 구조/폼 변경 가능): {e}")
            print("검색 결과 HTML을 저장한 뒤 --no-crawl과 notam_raw.txt로 파싱만 시도할 수 있습니다.")
            return

    # 파싱 (빈 항목 제외: NOTAM ID 또는 E 본문이 있는 것만)
    all_parsed = []
    for raw in raw_list:
        for p in parse_notam(raw):
            if not p:
                continue
            if p.notam_id or p.item_e or (p.raw and _looks_like_notam(p.raw)):
                all_parsed.append(p)

    # NotamRecord 구조로 변환 후 notam_parsed.txt 생성
    records = parsed_to_notam_records(all_parsed)
    parsed_content = format_notam_records_txt(records)
    parsed_path.write_text(parsed_content, encoding="utf-8")
    print(f"파싱된 NOTAM 수: {len(all_parsed)}")
    print(f"저장: {raw_path}, {parsed_path}")


if __name__ == "__main__":
    main()
