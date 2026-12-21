# Step 3: trd-update

## 읽어야 할 파일

- `/docs/requirements/TRD.md` (18줄 호출 한도)
- `/docs/CLAUDE.md` (docs 작성 규칙)

## 작업

SGIS 지오코딩 호출 한도가 "무제한 요청 가능"으로 정해졌다(SGIS API 소개 페이지: 일일 사용한도 무제한, 추후 정책 변경 가능). TRD의 호출 한도 문장만 고친다.

- `docs/requirements/TRD.md` 18줄 (줄 앞 탭 들여쓰기는 그대로 둔다)
  - 현재: `- 호출 한도: 일간 수집이 업종 API당 하루 500회 안에 든다. 지오코딩은 SGIS 키당 하루 50,000회 안에 든다.`
  - 변경: `- 호출 한도: 일간 수집이 업종 API당 하루 500회 안에 든다. 지오코딩(SGIS)은 무제한 요청 가능하다.`

## Acceptance Criteria

```bash
git diff --stat docs/requirements/TRD.md        # 1 file changed, 1 insertion(+), 1 deletion(-)
grep -n "무제한 요청 가능" docs/requirements/TRD.md
! grep -n "50,000" docs/requirements/TRD.md
uv run pytest -m unit
```

## 검증 절차

1. 위 AC 커맨드를 실행한다.
2. TRD.md에서 18줄 외에 바뀐 글자가 없는지 `git diff docs/requirements/TRD.md`로 확인한다.
3. 결과에 따라 `phases/13-geocoding/index.json`의 step 3을 업데이트한다:
   - 성공 → `"status": "completed"`, `"summary": "산출물 한 줄 요약"`
   - 실패 → `"status": "error"`, `"error_message": "구체적 에러 내용"`

## 금지사항

- TRD.md의 다른 줄을 수정하지 마라. 이유: 승인된 변경은 18줄 하나다.
- `todo.md`, ADR, PRD, `docs/domain/` 등 다른 문서를 수정하지 마라. 이유: 이번 변경 범위가 아니다.
- 코드 파일을 수정하지 마라. 이유: 문서 step이다.
- 기존 테스트를 깨뜨리지 마라
