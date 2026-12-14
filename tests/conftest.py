MARKERS = ("unit", "integration", "e2e")


def pytest_collection_modifyitems(items):
    """tests/ 하위 디렉터리 이름(unit·integration·e2e)을 테스트 마커로 붙인다.

    Args:
        items: 수집된 테스트 목록.
    """
    for item in items:
        for name in MARKERS:
            if name in item.path.parts:
                item.add_marker(name)
