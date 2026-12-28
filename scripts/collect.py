#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""공개 앱테크 데이터 경량 수집 스크립트.

- npaycoin.hkrinfo.pe.kr 공개 HTML에서 오늘자 네이버페이 클릭 적립 목록을 파싱해 rewards로 저장
- quiz, public 배열은 기존 data/latest.json 값을 그대로 유지
- date / updated_at / rewards / content_hash / errors 를 갱신해 data/latest.json 에 기록
- 표준 라이브러리(urllib.request, re, json, hashlib, datetime, html)만 사용
- 개인정보·토큰·비공개 정보는 수집하거나 저장하지 않음
"""

import hashlib
import html
import json
import re
import urllib.request
from datetime import datetime, timedelta, timezone

SOURCE_URL = "https://npaycoin.hkrinfo.pe.kr"
USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)
TIMEOUT = 25
KST = timezone(timedelta(hours=9))

_HERE = __file__.replace("\\", "/")
DATA_PATH = _HERE.rsplit("/", 2)[0] + "/data/latest.json"

COIN_RE = re.compile(
    r'<a\b[^>]*\bclass\s*=\s*"[^"]*\bcoin\b[^"]*"[^>]*>(.*?)</a>', re.S
)
ATTR_RE = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')
SPAN_RE = {
    "slot": re.compile(r'<span\b[^>]*\bclass\s*=\s*"[^"]*\bslot\b[^"]*"[^>]*>(.*?)</span>', re.S),
    "amount": re.compile(r'<span\b[^>]*\bclass\s*=\s*"[^"]*\bamount\b[^"]*"[^>]*>(.*?)</span>', re.S),
    "full": re.compile(r'<span\b[^>]*\bclass\s*=\s*"[^"]*\bfull\b[^"]*"[^>]*>(.*?)</span>', re.S),
}
BOARD_DATE_RE = re.compile(r"board:date=(\d{4}-\d{2}-\d{2})")
TITLE_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
AMOUNT_RE = re.compile(r"(\d[\d,]*)\s*원")


def strip_tags(text):
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def parse_amount(text):
    m = AMOUNT_RE.search(text or "")
    if not m:
        return None
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return None


def clean_title(name, amt):
    """'SKT T로밍 12원' -> 'SKT T로밍', '연금 혜택 확인 20원 (주간)' -> '연금 혜택 확인 (주간)'."""
    name = re.sub(r"\s+", " ", (name or "")).strip()
    if not name:
        return ""
    m = re.match(r"^(.*?)\s*(\d[\d,]*)\s*원(\s*\([^)]*\))?\s*$", name)
    if not m:
        return name
    base = (m.group(1) or "").strip()
    suffix = (m.group(3) or "").strip()
    # '마이카 최대 12원'처럼 금액이 최대치를 뜻하는 경우엔 원래 이름을 유지
    if not base or base.endswith("최대"):
        return name
    return (base + (" " + suffix if suffix else "")).strip()


def parse_rewards(page):
    """HTML에서 class="coin" 링크들을 뽑아 rewards 목록으로 만든다."""
    rewards = []
    for match in COIN_RE.finditer(page):
        attrs_text, inner = match.group(0), match.group(1)
        attrs = {k.lower(): html.unescape(v) for k, v in ATTR_RE.findall(attrs_text)}
        url = (attrs.get("href") or "").strip()
        if not url.startswith("http"):
            continue

        name = (attrs.get("data-name") or "").strip()
        slot = (attrs.get("data-slot") or "").strip()
        hint = (attrs.get("data-hint") or "").strip()

        if not name:
            m = SPAN_RE["full"].search(inner)
            if m:
                name = strip_tags(m.group(1))
        if not slot:
            m = SPAN_RE["slot"].search(inner)
            if m:
                slot = strip_tags(m.group(1)).strip("[] ")
        if not hint:
            m = SPAN_RE["amount"].search(inner)
            if m:
                hint = strip_tags(m.group(1))

        amt = parse_amount(hint)
        if amt is None:
            amt = parse_amount(name)
        if amt is None:
            continue

        title = clean_title(name or strip_tags(inner), amt)
        if slot and slot not in ("수시",):
            title = "[" + slot + "] " + title

        rewards.append(
            {
                "id": "r%d" % (len(rewards) + 1),
                "title": title,
                "amt": amt,
                "unit": "원",
                "source": "npaycoin",
                "url": url,
            }
        )
    return rewards


def fetch(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ko-KR,ko;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
        raw = res.read()
        charset = res.headers.get_content_charset() or "utf-8"
    return raw.decode(charset, errors="replace")


def load_existing():
    try:
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except FileNotFoundError:
        pass
    except Exception as exc:  # noqa: BLE001 - 손상된 파일도 빈 구조로 이어서 진행
        print("[warn] 기존 data/latest.json 을 읽지 못했습니다: %s" % exc)
    return {}


def content_hash(rewards, quiz, public):
    payload = {"public": public, "quiz": quiz, "rewards": rewards}
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def main():
    now = datetime.now(KST)
    today = now.strftime("%Y-%m-%d")

    existing = load_existing()
    rewards = existing.get("rewards") if isinstance(existing.get("rewards"), list) else []
    quiz = existing.get("quiz") if isinstance(existing.get("quiz"), list) else []
    public = existing.get("public") if isinstance(existing.get("public"), list) else []

    errors = []
    try:
        page = fetch(SOURCE_URL)
        board_date = None
        m = BOARD_DATE_RE.search(page)
        if m:
            board_date = m.group(1)
        else:
            m = TITLE_DATE_RE.search(page[:2000])
            if m:
                board_date = m.group(1)

        if board_date and board_date != today:
            errors.append("npaycoin 페이지 기준일(%s)이 오늘(%s)과 달라 기존 rewards 유지" % (board_date, today))
        else:
            parsed = parse_rewards(page)
            if parsed:
                rewards = parsed
                print("[ok] npaycoin rewards %d건 수집 (%s)" % (len(rewards), board_date or today))
            else:
                errors.append("npaycoin HTML에서 적립 항목을 찾지 못해 기존 rewards 유지")
    except Exception as exc:  # noqa: BLE001 - 네트워크/파싱 실패 시 기존 값 유지
        errors.append("npaycoin 수집 실패: %s: %s" % (type(exc).__name__, exc))
        print("[warn] " + errors[-1])

    data = dict(existing)
    data["date"] = today
    data["updated_at"] = now.replace(microsecond=0).isoformat()
    data["rewards"] = rewards
    data["quiz"] = quiz
    data["public"] = public
    data["content_hash"] = content_hash(rewards, quiz, public)
    data["errors"] = errors

    ordered = {}
    for key in ("date", "updated_at", "rewards", "quiz", "public", "content_hash", "errors"):
        ordered[key] = data[key]
    for key, value in data.items():
        if key not in ordered:
            ordered[key] = value

    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(ordered, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print("[done] date=%s rewards=%d quiz=%d public=%d hash=%s errors=%d"
          % (ordered["date"], len(rewards), len(quiz), len(public), ordered["content_hash"], len(errors)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
