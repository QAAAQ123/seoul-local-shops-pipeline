# 공공데이터포털 공통 응답 코드: resultCode → (에러메시지, 설명)
RESULT_CODES = {
    "01": (
        "APPLICATION_ERROR",
        "GW 내부 처리 중 예기치 않은 오류가 발생했습니다. 잠시 후 다시 호출하고, "
        "문제가 반복되면 활용지원센터로 문의해 주세요.",
    ),
    "04": (
        "HTTP_ERROR",
        "허용되지 않은 HTTP 요청이거나 기관 API 응답 처리에 실패했습니다. "
        "요청 방식과 호출 URL을 확인해 주세요.",
    ),
    "05": (
        "SERVICETIMEOUT_ERROR",
        "기관 API 또는 GW 연계 서비스와의 연결에 실패했거나 응답 대기시간을 "
        "초과했습니다. 잠시 후 다시 호출해 주세요.",
    ),
    "10": (
        "INVALID_REQUEST_PARAMETER_ERROR",
        "요청 파라미터의 값이나 형식이 올바르지 않습니다. API 명세에서 파라미터 "
        "이름, 형식 및 허용값을 확인해 주세요.",
    ),
    "12": (
        "NO_OPENAPI_SERVICE_ERROR",
        "요청한 오픈API 서비스가 존재하지 않거나 폐기되었습니다. 호출 URL에 "
        "오타가 없는지 확인해 주세요.",
    ),
    "20": (
        "SERVICE_KEY_IS_NULL | PERMISSION_DENIED | SERVICE_ACCESS_DENIED_ERROR",
        "인증키가 요청에 없거나, GW 접근 권한 검사에서 거부되었거나, 서비스 이용 "
        "권한이 확인되지 않습니다. 인증키 포함 여부와 활용신청·승인 또는 "
        "일시중지 상태를 확인해 주세요.",
    ),
    "22": (
        "LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR",
        "API 서비스의 일일 호출 허용량을 초과했습니다. 호출량이 초기화된 이후 "
        "다시 이용하거나 트래픽 증설을 신청해 주세요.",
    ),
    "23": (
        "LIMITED_NUMBER_OF_SERVICE_REQUESTS_PER_SECOND_EXCEEDS_ERROR",
        "짧은 시간에 많은 요청이 발생하여 초당 호출 허용량을 초과했습니다. "
        "잠시 후 다시 호출해 주세요.",
    ),
    "29": (
        "BLACKLIST_IP_ACCESS_ERROR",
        "차단된 IP에서 호출한 요청입니다. 호출 서버의 IP를 확인하고, 차단 해제가 "
        "필요한 경우 활용지원센터로 문의해 주세요.",
    ),
    "30": (
        "SERVICE_KEY_IS_NOT_REGISTERED_ERROR",
        "등록되지 않은 API 인증키입니다. 인증키가 정확한지와 해당 서비스의 "
        "활용신청이 정상적으로 완료되었는지 확인해 주세요.",
    ),
    "31": (
        "DEADLINE_HAS_EXPIRED_ERROR",
        "API 인증키의 사용 기한이 만료되었습니다. 공공데이터포털에서 이용 기간을 "
        "확인하거나 갱신해 주세요.",
    ),
}
