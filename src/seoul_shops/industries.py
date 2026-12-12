from dataclasses import dataclass


@dataclass(frozen=True)
class Industry:
    """업종별 원천 식별자.

    Attributes:
        key: 영어 키 (예: "pharmacy").
        csv_inf_id: 서울 열린데이터광장 infId. CSV가 없으면 None.
        api_path: 공공데이터포털 API 경로.
    """

    key: str
    csv_inf_id: str | None
    api_path: str


CSV_URL = (
    "https://datafile.seoul.go.kr/bigfile/iot/sheet/csv/download.do?infId={csv_inf_id}"
)
API_URL = "https://apis.data.go.kr/1741000/{api_path}/info"

INDUSTRIES: dict[str, Industry] = {
    i.key: i
    for i in (
        Industry("pharmacy", "OA-16484", "pharmacies"),
        Industry("clinic", "OA-16480", "clinics"),
        Industry("optician", "OA-16490", "optical_shops"),
        Industry("pet_grooming", None, "pet_grooming"),
        Industry("animal_hospital", "OA-16007", "animal_hospitals"),
        Industry("karaoke", "OA-16037", "karaoke_rooms"),
        Industry("internet_cafe", "OA-16018", "pc_bangs"),
        Industry("lodging", "OA-16044", "lodgings"),
        Industry("beauty_salon", "OA-16063", "beauty_salons"),
        Industry("barbershop", "OA-16064", "barber_shops"),
        Industry("laundry", "OA-16065", "laundries"),
        Industry("billiards", "OA-16133", "billiard_halls"),
        Industry("gym", "OA-16142", "fitness_centers"),
        Industry("martial_arts", "OA-16141", "martial_arts_dojo"),
        Industry("bathhouse", "OA-16146", "public_baths"),
        Industry("bakery", "OA-16084", "bakeries"),
        Industry("restaurant", "OA-16094", "general_restaurants"),
        Industry("snack_bar", "OA-16095", "rest_cafes"),
        Industry("karaoke_bar", "OA-16089", "singing_bars"),
        Industry("entertainment_bar", "OA-16090", "entertainment_bars"),
    )
}
