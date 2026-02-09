"""
NOTAM parser (ICAO format).

Reference: FAA Order 7930.2, ICAO NOTAM format
- Q line: FIR/NOTAM_CODE/TRAFFIC/PURPOSE/SCOPE/LOWER/UPPER/COORDINATES_RADIUS
- A) Location (FIR or aerodrome)
- B) Effective date/time (UTC)
- C) Expiration date/time (UTC)
- D) Schedule (optional)
- E) Plain text description
- F) Lower altitude (optional)
- G) Upper altitude (optional)
"""

import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class NotamRecord:
    """
    NOTAM 정형 레코드 (요청 필드 구조).
    """

    issueDateTime: str = ""      # 발행일시
    location: str = ""           # 적용 공항 코드
    notamNumber: str = ""        # NOTAM 고유번호
    type: str = ""               # NOTAM 종류 (NOTAMN/NOTAMR/NOTAMC)
    qualifiedCode: str = ""     # 고시보 분류 코드 (Q line 전체)
    startDateTime: str = ""      # 발효일시
    endDateTime: str = ""        # 종료일시
    scope: str = ""              # 적용범위
    purpose: str = ""             # 전문목적
    traffic: str = ""             # 비행방식
    upperLimit: str = ""         # 상한고도
    lowerLimit: str = ""         # 하한고도
    centerCoordinate: str = ""   # 중심위치 좌표
    radius: str = ""              # 반경
    boundBoxCoordinates: str = ""  # 구역 좌표
    notamDescript: str = ""      # NOTAM 전문

    def to_parsed_txt_lines(self) -> list[str]:
        """notam_parsed.txt 한 NOTAM 블록용 라인 목록 (필드명\t값)."""
        return [
            "issueDateTime\t" + self.issueDateTime,
            "location\t" + self.location,
            "notamNumber\t" + self.notamNumber,
            "type\t" + self.type,
            "qualifiedCode\t" + self.qualifiedCode,
            "startDateTime\t" + self.startDateTime,
            "endDateTime\t" + self.endDateTime,
            "scope\t" + self.scope,
            "purpose\t" + self.purpose,
            "traffic\t" + self.traffic,
            "upperLimit\t" + self.upperLimit,
            "lowerLimit\t" + self.lowerLimit,
            "centerCoordinate\t" + self.centerCoordinate,
            "radius\t" + self.radius,
            "boundBoxCoordinates\t" + self.boundBoxCoordinates,
            "notamDescript\t" + self.notamDescript.replace("\n", " ").strip(),
        ]


@dataclass
class QLine:
    """Q line qualifier: 8 fields separated by '/'."""

    fir: str = ""
    notam_code: str = ""
    traffic: str = ""
    purpose: str = ""
    scope: str = ""
    lower: str = ""
    upper: str = ""
    coordinates_radius: str = ""

    @classmethod
    def from_string(cls, s: str) -> "QLine":
        parts = s.replace(")", "").strip().split("/")
        return cls(
            fir=parts[0] if len(parts) > 0 else "",
            notam_code=parts[1] if len(parts) > 1 else "",
            traffic=parts[2] if len(parts) > 2 else "",
            purpose=parts[3] if len(parts) > 3 else "",
            scope=parts[4] if len(parts) > 4 else "",
            lower=parts[5] if len(parts) > 5 else "",
            upper=parts[6] if len(parts) > 6 else "",
            coordinates_radius=parts[7] if len(parts) > 7 else "",
        )


def _parse_coord_radius(s: str) -> tuple[str, str]:
    """Q line 8번째 필드에서 중심좌표·반경 추출. 예: 3728N12626E005 -> (3728N12626E, 005)."""
    s = (s or "").strip()
    if not s:
        return "", ""
    # 끝 3자리가 반경(NM), 그 앞이 좌표
    if len(s) >= 3 and s[-3:].isdigit():
        return s[:-3], s[-3:]
    return s, ""


def _parse_issue_datetime_from_raw(raw: str) -> str:
    """원문에서 발행일시 추출. 헤더의 6자리 DDHHMM(예: 080854) 또는 10자리 YYMMDDHHMM."""
    if not raw:
        return ""
    # 헤더: GG 다음 줄 등에 오는 6자리+공백+영문 (발행 DDHHMM)
    header = raw[:220]
    m = re.search(r"\n\s*(\d{6})\s+[A-Z]", header)
    if m:
        return m.group(1)
    m = re.search(r"(\d{6})\s+[A-Z]{2}", header)
    if m:
        return m.group(1)
    # 10자리: 줄 시작 한 줄만 (B)/C) 값과 구분)
    m = re.search(r"^\s*(\d{10})\s*$", raw[:400], re.MULTILINE)
    if m:
        return m.group(1)
    return ""


def _parse_notam_type_from_raw(raw: str) -> str:
    """원문에서 NOTAM 종류 추출. NOTAMN, NOTAMR, NOTAMC."""
    if not raw:
        return ""
    m = re.search(r"NOTAM([NCR])\b", raw, re.IGNORECASE)
    if m:
        return "NOTAM" + m.group(1).upper()
    return ""


@dataclass
class ParsedNotam:
    """Single NOTAM with parsed items."""

    raw: str = ""
    notam_id: str = ""  # e.g. A1234/24
    q: Optional[QLine] = None
    item_a: str = ""  # Location
    item_b: str = ""  # Effective date/time
    item_c: str = ""  # Expiration date/time
    item_d: str = ""  # Schedule
    item_e: str = ""  # Plain text
    item_f: str = ""  # Lower altitude
    item_g: str = ""  # Upper altitude

    def to_dict(self) -> dict:
        return {
            "raw": self.raw,
            "notam_id": self.notam_id,
            "q": (
                {
                    "fir": self.q.fir,
                    "notam_code": self.q.notam_code,
                    "traffic": self.q.traffic,
                    "purpose": self.q.purpose,
                    "scope": self.q.scope,
                    "lower": self.q.lower,
                    "upper": self.q.upper,
                    "coordinates_radius": self.q.coordinates_radius,
                }
                if self.q
                else None
            ),
            "A": self.item_a,
            "B": self.item_b,
            "C": self.item_c,
            "D": self.item_d,
            "E": self.item_e,
            "F": self.item_f,
            "G": self.item_g,
        }

    def to_readable_text(self) -> str:
        lines = [
            f"NOTAM ID: {self.notam_id}",
            f"Q) {self._q_line()}" if self.q else "",
            f"A) {self.item_a}" if self.item_a else "",
            f"B) {self.item_b}" if self.item_b else "",
            f"C) {self.item_c}" if self.item_c else "",
            f"D) {self.item_d}" if self.item_d else "",
            f"E) {self.item_e}" if self.item_e else "",
            f"F) {self.item_f}" if self.item_f else "",
            f"G) {self.item_g}" if self.item_g else "",
        ]
        return "\n".join(l for l in lines if l).strip()

    def _q_line(self) -> str:
        if not self.q:
            return ""
        return "/".join(
            [
                self.q.fir,
                self.q.notam_code,
                self.q.traffic,
                self.q.purpose,
                self.q.scope,
                self.q.lower,
                self.q.upper,
                self.q.coordinates_radius,
            ]
        )

    def to_notam_record(self) -> NotamRecord:
        """ParsedNotam -> NotamRecord 변환."""
        rec = NotamRecord()
        rec.issueDateTime = _parse_issue_datetime_from_raw(self.raw)
        rec.location = self.item_a.strip()
        rec.notamNumber = self.notam_id.strip()
        rec.type = _parse_notam_type_from_raw(self.raw)
        rec.qualifiedCode = self._q_line() if self.q else ""
        rec.startDateTime = self.item_b.strip()
        rec.endDateTime = self.item_c.strip()
        rec.notamDescript = self.item_e.strip()
        if self.q:
            rec.scope = self.q.scope
            rec.purpose = self.q.purpose
            rec.traffic = self.q.traffic
            # item_g/item_f가 숫자형 FL이 아니면 Q line 값 사용
            g_val = self.item_g.strip().replace(")", "").strip()
            f_val = self.item_f.strip().replace(")", "").strip()
            rec.upperLimit = g_val if g_val and (g_val.isdigit() or g_val == "UNL") else self.q.upper
            rec.lowerLimit = f_val if f_val and (f_val.isdigit() or f_val == "UNL") else self.q.lower
            rec.centerCoordinate, rec.radius = _parse_coord_radius(
                self.q.coordinates_radius
            )
        rec.boundBoxCoordinates = ""  # 원문에 없으면 비움
        return rec


# Item pattern: A), B), C), D), E), F), G) at start of line (after possible whitespace)
_ITEM_PATTERN = re.compile(
    r"^([A-G]\))\s*(.*)$",
    re.MULTILINE,
)
# NOTAM number at start: e.g. A1234/24 or (A1234/24)
_NOTAM_ID_PATTERN = re.compile(
    r"^\(?([A-Z]\d{4}/\d{2})\)?\s*$",
    re.MULTILINE,
)
# Q line: Q) followed by encoded data
_Q_PATTERN = re.compile(
    r"^Q\)\s*(.+)$",
    re.MULTILINE,
)


def parse_notam(raw: str) -> list[ParsedNotam]:
    """
    Parse one or more NOTAMs from raw text (ICAO format).
    Returns a list of ParsedNotam (one per NOTAM in the block).
    """
    raw = raw.strip()
    if not raw:
        return []

    results: list[ParsedNotam] = []
    # Split by NOTAM id line to separate multiple NOTAMs
    blocks = re.split(r"\n(?=\(?[A-Z]\d{4}/\d{2}\)?)", raw)
    if not blocks[0].strip() and len(blocks) > 1:
        blocks = blocks[1:]

    # 첫 블록이 헤더(발행일시 등)만 있을 수 있음 → 다음 블록과 합쳐서 파싱해 raw에 포함
    header_block = blocks[0].strip() if blocks else ""
    rest_blocks = blocks[1:] if len(blocks) > 1 else (blocks if blocks else [])

    for i, block in enumerate(rest_blocks):
        block = block.strip()
        if not block:
            continue
        # 발행일시 추출을 위해 헤더가 있으면 앞에 붙여서 파싱 (첫 NOTAM만)
        full_block = (header_block + "\n" + block) if (i == 0 and header_block and not re.match(r"^\(?[A-Z]\d{4}/\d{2}", header_block)) else block
        parsed = _parse_single_notam(full_block)
        if parsed:
            results.append(parsed)
        header_block = ""  # 헤더는 첫 NOTAM에만 사용

    if not results and raw:
        results.append(_parse_single_notam(raw))

    return results


def _parse_single_notam(text: str) -> ParsedNotam | None:
    lines = text.split("\n")
    parsed = ParsedNotam(raw=text)
    current_item: str | None = None
    current_value: list[str] = []

    def flush_item(item: str, value: str) -> None:
        value = value.strip()
        if not value:
            return
        if item == "Q":
            try:
                parsed.q = QLine.from_string(value)
            except Exception:
                pass
        elif item == "A":
            parsed.item_a = value
        elif item == "B":
            parsed.item_b = value
        elif item == "C":
            parsed.item_c = value
        elif item == "D":
            parsed.item_d = value
        elif item == "E":
            parsed.item_e = value
        elif item == "F":
            parsed.item_f = value
        elif item == "G":
            parsed.item_g = value

    for line in lines:
        # NOTAM number line (e.g. A1234/24 or (A1234/24))
        id_match = re.match(r"^\(?([A-Z]\d{4}/\d{2})\)?\s*$", line.strip())
        if id_match:
            if current_item:
                flush_item(current_item, "\n".join(current_value))
            parsed.notam_id = id_match.group(1)
            current_item = None
            current_value = []
            continue

        # Q) line
        q_match = re.match(r"^Q\)\s*(.+)$", line)
        if q_match:
            if current_item:
                flush_item(current_item, "\n".join(current_value))
            try:
                parsed.q = QLine.from_string(q_match.group(1))
            except Exception:
                pass
            current_item = None
            current_value = []
            continue

        # A) .. G)
        item_match = re.match(r"^([A-G]\))\s*(.*)$", line)
        if item_match:
            if current_item:
                flush_item(current_item, "\n".join(current_value))
            current_item = item_match.group(1).replace(")", "")
            current_value = [item_match.group(2)] if item_match.group(2).strip() else []
            continue

        # Continuation of previous item
        if current_item:
            current_value.append(line)

    if current_item:
        flush_item(current_item, "\n".join(current_value))

    return parsed


def format_parsed_notams(parsed_list: list[ParsedNotam], sep: str = "\n\n---\n\n") -> str:
    """Format list of parsed NOTAMs to a single readable text (legacy)."""
    return sep.join(p.to_readable_text() for p in parsed_list)


def parsed_to_notam_records(parsed_list: list[ParsedNotam]) -> list[NotamRecord]:
    """ParsedNotam 리스트를 NotamRecord 리스트로 변환."""
    return [p.to_notam_record() for p in parsed_list]


def format_notam_records_txt(records: list[NotamRecord], block_sep: str = "\n\n") -> str:
    """NotamRecord 리스트를 notam_parsed.txt용 텍스트로 출력 (필드명\t값, 블록 구분)."""
    blocks = []
    for rec in records:
        blocks.append("\n".join(rec.to_parsed_txt_lines()))
    return block_sep.join(blocks)
