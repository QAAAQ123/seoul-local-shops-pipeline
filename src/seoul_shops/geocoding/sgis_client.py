"""SGIS 관리 클래스
1. SGIS AccessToken 발급 관리(4시간마다 재발급 필요)
2. 지오코딩(WGS84)을 요청
"""

import requests


class SGISClient:
    ACCESS_TOKEN_URL = "https://sgisapi.mods.go.kr/OpenAPI3/auth/authentication.json"
    GEOCODING_URL = "https://sgisapi.mods.go.kr/OpenAPI3/addr/geocodewgs84.json"

    def __init__(self, consumer_key: str, consumer_secret: str):
        self.consumer_key = consumer_key
        self.consumer_secret = consumer_secret
        self.timeout = 0

    def get_access_token() -> tuple[str, str]:
        pass

    def convert_to_coor():
        pass

    def _fetch_data():
        pass
