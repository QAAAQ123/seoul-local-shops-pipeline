"""SGIS 토큰 발급과 주소 1건 지오코딩(WGS84)."""

import time

import requests

TIMEOUT = 10
TOKEN_RETRIES = 5
# 만료 직전 요청이 무효 토큰으로 실패하지 않도록 1분 일찍 재발급
TOKEN_MARGIN_MS = 60_000


class SGISClient:
    """SGIS AccessToken을 관리하고 주소를 WGS84 좌표로 바꾼다."""

    ACCESS_TOKEN_URL = "https://sgisapi.mods.go.kr/OpenAPI3/auth/authentication.json"
    GEOCODING_URL = "https://sgisapi.mods.go.kr/OpenAPI3/addr/geocodewgs84.json"

    def __init__(self, consumer_key: str, consumer_secret: str) -> None:
        """클라이언트를 만든다. 토큰은 첫 지오코딩 때 발급한다.

        Args:
            consumer_key: SGIS 서비스 ID.
            consumer_secret: SGIS 보안 키.
        """
        self.consumer_key = consumer_key
        self.consumer_secret = consumer_secret
        self._token: str | None = None
        self._expires_at_ms = 0
        self._request_count = 0

    @property
    def request_count(self) -> int:
        """이 인스턴스가 보낸 지오코딩 요청 수. 토큰 발급 요청은 세지 않는다."""
        return self._request_count

    def _is_token_valid(self) -> bool:
        """토큰이 있고 만료 예정 시각까지 여유 시간(1분)보다 많이 남았는지 확인한다.

        Returns:
            유효하면 True.
        """
        return (
            self._token is not None
            and time.time() * 1000 < self._expires_at_ms - TOKEN_MARGIN_MS
        )

    def _issue_token(self) -> None:
        """토큰을 발급받아 토큰과 만료 예정 시각(epoch 밀리초)을 저장한다.

        실패하면 최대 5회 더 요청한다.

        Raises:
            RuntimeError: 6회 모두 실패했을 때.
        """
        params = {
            "consumer_key": self.consumer_key,
            "consumer_secret": self.consumer_secret,
        }
        for _ in range(1 + TOKEN_RETRIES):
            try:
                data = requests.get(
                    self.ACCESS_TOKEN_URL, params=params, timeout=TIMEOUT
                ).json()
                if data["errCd"] == 0:
                    self._token = data["result"]["accessToken"]
                    self._expires_at_ms = int(data["result"]["accessTimeout"])
                    return
            except (requests.RequestException, ValueError, KeyError, TypeError):
                pass
        raise RuntimeError(f"SGIS 토큰 발급 실패 ({1 + TOKEN_RETRIES}회)")

    def geocode(self, address: str) -> tuple[float | None, float | None, str]:
        """주소 1건을 지오코딩한다.

        -401(토큰 오류)이면 토큰을 재발급해 1번 재요청한다. 그 외 실패는
        재요청하거나 예외를 내지 않는다.

        Args:
            address: 주소.

        Returns:
            (x 경도, y 위도, 응답 코드). 응답 코드는 errCd 문자열(성공 "0"),
            "addr_type N"(지번·건물 단위가 아닌 결과), "timeout", "server error",
            "unexpected error" 중 하나. 실패면 x, y는 None.

        Raises:
            RuntimeError: 토큰 발급이 실패했을 때.
        """
        if not self._is_token_valid():
            self._issue_token()
        result = self._request(address)
        if result[2] == "-401":
            self._issue_token()
            result = self._request(address)
        return result

    def _request(self, address: str) -> tuple[float | None, float | None, str]:
        """현재 토큰으로 지오코딩 요청을 1번 보낸다.

        Args:
            address: 주소.

        Returns:
            geocode와 같은 (x, y, 응답 코드).
        """
        self._request_count += 1
        try:
            resp = requests.get(
                self.GEOCODING_URL,
                params={"accessToken": self._token, "address": address},
                timeout=TIMEOUT,
            )
            if resp.status_code >= 500:
                return None, None, "server error"
            data = resp.json()
            if data["errCd"] != 0:
                return None, None, str(data["errCd"])
            point = data["result"]["resultdata"][0]
            # 6(지번·건물)이 아니면 동 대표 좌표 등이라 실패
            if point["addr_type"] != "6":
                return None, None, f"addr_type {point['addr_type']}"
            return float(point["x"]), float(point["y"]), "0"
        except requests.Timeout:
            return None, None, "timeout"
        except Exception:
            return None, None, "unexpected error"
