import json
import math
import os
from datetime import UTC, date, datetime, timedelta

import requests

from seoul_shops.common.data_go_kr_codes import RESULT_CODES
from seoul_shops.common.industries import API_URL, INDUSTRIES
from seoul_shops.common.storage import BUCKET, put_manifest, put_raw, raw_key

PAGE_SIZE = 100
TIMEOUT = 60
SEOUL_ALL = "6110000_ALL"


def extract_api(client, industry: str, bucket: str = BUCKET) -> str:
    """공공데이터포털 /info로 서울 전체를 받아 초기 적재 data.json으로 저장하고 키를 반환한다.

    Args:
        client: S3 클라이언트.
        industry: 업종 영어 키.
        bucket: 버킷 이름.

    Returns:
        저장한 data.json 객체 키.

    Raises:
        RuntimeError: 인증키가 없거나, HTTP·API 오류이거나, 응답이 JSON이 아닐 때.
    """
    return _extract(client, industry, "info", {}, None, bucket)


def extract_history(
    client, industry: str, collected_date: date, bucket: str = BUCKET
) -> str:
    """공공데이터포털 /history로 수집일자 D의 변동분을 받아 증분 data.json으로 저장하고 키를 반환한다.

    기준일자 D+1, 데이터갱신시점 [D, D+1)로 조회한다.

    Args:
        client: S3 클라이언트.
        industry: 업종 영어 키.
        collected_date: 수집일자 D. 저장 키의 date.
        bucket: 버킷 이름.

    Returns:
        저장한 data.json 객체 키.

    Raises:
        RuntimeError: 인증키가 없거나, HTTP·API 오류이거나, 응답이 JSON이 아닐 때.
    """
    next_day = collected_date + timedelta(days=1)
    conditions = {
        "BASE_DATE::EQ": f"{next_day:%Y%m%d}",
        "DAT_UPDT_PNT::GTE": f"{collected_date:%Y%m%d}000000",
        "DAT_UPDT_PNT::LT": f"{next_day:%Y%m%d}000000",
    }
    return _extract(client, industry, "history", conditions, collected_date, bucket)


def _extract(
    client,
    industry: str,
    endpoint: str,
    conditions: dict,
    collected_date: date | None,
    bucket: str,
) -> str:
    """API를 페이지 단위로 받아 items를 합쳐 data.json으로 저장하고 키를 반환한다.

    모든 페이지를 받은 뒤에만 data.json과 manifest를 쓴다. 인증키는 어디에도 저장하지 않는다.

    Args:
        client: S3 클라이언트.
        industry: 업종 영어 키.
        endpoint: "info" 또는 "history".
        conditions: 서울 전체 조건에 더할 조회 조건.
        collected_date: 증분의 수집일자. None이면 초기 적재.
        bucket: 버킷 이름.

    Returns:
        저장한 data.json 객체 키.

    Raises:
        RuntimeError: 인증키가 없거나, HTTP·API 오류이거나, 응답이 JSON이 아닐 때.
    """
    api_key = os.environ.get("DATA_GO_KR_API_KEY")
    if not api_key:
        raise RuntimeError("환경변수 DATA_GO_KR_API_KEY가 없다")
    url = API_URL.format(api_path=INDUSTRIES[industry].api_path, endpoint=endpoint)
    conditions = {"OPN_ATMY_GRP_CD::EQ": SEOUL_ALL} | conditions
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
        if not resp.ok or code != "0":
            name, desc = RESULT_CODES.get(code, ("UNKNOWN_ERROR", "알 수 없는 코드"))
            raise RuntimeError(
                f"API 오류 응답: {industry} "
                f"(HTTP {resp.status_code}, resultCode={code}, {name}) {desc}"
            )
        body = data["response"].get("body")
        if body is None:
            raise RuntimeError(f"API 오류 응답: {industry} (body 없음)")
        total = int(body["totalCount"])
        pages = max(1, math.ceil(total / PAGE_SIZE))
        items = (body.get("items") or {}).get("item") or []
        rows += items if isinstance(items, list) else [items]

    key = raw_key(industry, "data.json", collected_date)
    body = json.dumps(rows, ensure_ascii=False).encode("utf-8")
    put_raw(client, key, body, bucket)
    manifest = {
        "downloaded_at": datetime.now(UTC).isoformat(),
        "source_url": url,
        "bytes": len(body),
        "row_count": total,
        "conditions": conditions,
        "pages": pages,
    }
    put_manifest(client, industry, manifest, collected_date, bucket)
    return key
