# apptech-dily

매일 아침 공개 앱테크 정보를 자동으로 모아 두는 저장소입니다.

- **네이버페이 클릭 적립**: `https://npaycoin.hkrinfo.pe.kr` 공개 목록에서 오늘자 적립 링크·제목·금액을 수집
- **퀴즈·공공 설문**: 별도로 정리해 둔 공개 항목을 그대로 유지
- **개인정보 0건**: 계정 정보, 쿠폰 번호, 토큰, 비공개 정보는 담지 않습니다. 누구나 볼 수 있는 공개 링크만 저장합니다.

## 수집 결과 (raw JSON)

- <https://raw.githubusercontent.com/jiwoo1496/apptech-dily/main/data/latest.json>

### `data/latest.json` 형식

| 키 | 설명 |
| --- | --- |
| `date` | 수집 기준 날짜 (KST `YYYY-MM-DD`) |
| `updated_at` | 마지막 갱신 시각 (KST ISO 8601) |
| `rewards` | 네이버페이 클릭 적립 목록 (`id`, `title`, `amt`, `unit`, `source`, `url`) |
| `quiz` | 퀴즈 목록 (기존 값 유지) |
| `public` | 공공기관 설문·이벤트 목록 (기존 값 유지) |
| `content_hash` | `rewards`·`quiz`·`public`을 정렬된 JSON으로 정규화한 SHA-256의 앞 16자 |
| `errors` | 이번 수집에서 생긴 오류 사유 (없으면 빈 배열) |

`content_hash` 계산식:

```python
payload = {"public": public, "quiz": quiz, "rewards": rewards}
raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
content_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
```

## 자동 수집

`.github/workflows/collect.yml`이 매일 07:30 KST(`cron: '30 22 * * *'`, UTC 기준)에
GitHub Actions에서 `scripts/collect.py`를 실행합니다. `workflow_dispatch`로 수동 실행도 됩니다.

- `scripts/collect.py`: 파이썬 표준 라이브러리만 사용하는 수집 스크립트
- 수집에 실패하면 기존 `rewards`를 그대로 두고 `errors`에 사유를 기록합니다.
- 내용이 바뀐 경우에만 `github-actions[bot]` 이름으로 `data/latest.json`을 자동 커밋·푸시합니다.
