import json
import math
import os
from datetime import UTC, date, datetime

import requests

from seoul_shops.common.data_go_kr_codes import RESULT_CODES
from seoul_shops.common.industries import API_URL, INDUSTRIES
from seoul_shops.common.storage import BUCKET, put_manifest, put_raw, raw_key

PAGE_SIZE = 100
TIMEOUT = 60
SEOUL_ALL = "6110000_ALL"


def extract_api(
    client,
    industry: str,
    run_date: date,
    since: datetime | None = None,
    until: datetime | None = None,
    bucket: str = BUCKET,
) -> str:
    """공공데이터포털 /info를 페이지 단위로 받아 items를 합쳐 data.json으로 저장하고 키를 반환한다.

    모든 페이지를 받은 뒤에만 data.json과 manifest를 쓴다. 인증키는 어디에도 저장하지 않는다.

    Args:
        client: S3 클라이언트.
        industry: 업종 영어 키.
        run_date: 수집일. 저장 키의 date.
        since: 데이터갱신시점 하한(이상). None이면 조건 없음.
        until: 데이터갱신시점 상한(미만). None이면 조건 없음.
        bucket: 버킷 이름.

    Returns:
        저장한 data.json 객체 키.

    Raises:
        RuntimeError: 인증키가 없거나, HTTP·API 오류이거나, 응답이 JSON이 아닐 때.
    """
    api_key = os.environ.get("DATA_GO_KR_API_KEY")
    if not api_key:
        raise RuntimeError("환경변수 DATA_GO_KR_API_KEY가 없다")
    url = API_URL.format(api_path=INDUSTRIES[industry].api_path)
    conditions = {"OPN_ATMY_GRP_CD::EQ": SEOUL_ALL}
    if since:
        conditions["DAT_UPDT_PNT::GTE"] = f"{since:%Y%m%d%H%M%S}"
    if until:
        conditions["DAT_UPDT_PNT::LT"] = f"{until:%Y%m%d%H%M%S}"
    params = {
        "serviceKey": api_key,
        "numOfRows": PAGE_SIZE,
        "returnType": "json",
    } | {f"cond[{k}]": v for k, v in conditions.items()}

    rows, page_no, pages = [], 0, 1
    while page_no < pages:
        page_no += 1
        try:
            resp = requests.get(
                url, params=params | {"pageNo": page_no}, timeout=TIMEOUT
            )
        except requests.RequestException as e:
            raise RuntimeError(
                f"API 요청 실패: {industry} ({type(e).__name__})"
            ) from None
        try:
            data = resp.json()
        except ValueError:
            raise RuntimeError(
                f"API 응답 형식 오류: {industry} (HTTP {resp.status_code})"
            ) from None
        # 정상 응답은 response.header, 게이트웨이 오류는 cmmMsgHeader에 코드가 있다
        header = data.get("response", {}).get("header") or data.get(
            "OpenAPI_ServiceResponse", {}
        ).get("cmmMsgHeader", {})
        code = header.get("resultCode", header.get("returnReasonCode"))
        if not resp.ok or code not in ("00", None):
            name, desc = RESULT_CODES.get(code, ("UNKNOWN_ERROR", "알 수 없는 코드"))
            raise RuntimeError(
                f"API 오류 응답: {industry} "
                f"(HTTP {resp.status_code}, resultCode={code}, {name}) {desc}"
            )
        body = data["response"]["body"]
        total = int(body["totalCount"])
        pages = max(1, math.ceil(total / PAGE_SIZE))
        items = (body.get("items") or {}).get("item") or []
        rows += items if isinstance(items, list) else [items]

    key = raw_key("api", industry, run_date, "data.json")
    put_raw(client, key, json.dumps(rows, ensure_ascii=False).encode("utf-8"), bucket)
    manifest = {
        "downloaded_at": datetime.now(UTC).isoformat(),
        "source_url": url,
        "conditions": conditions
        | {"since": since and since.isoformat(), "until": until and until.isoformat()},
        "total_count": total,
        "pages": pages,
    }
    put_manifest(client, "api", industry, run_date, manifest, bucket)
    return key
