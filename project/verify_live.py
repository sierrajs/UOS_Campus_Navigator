"""One-shot live verification without opening the GUI."""

from pathlib import Path

from uos_api import UosApiClient, load_api_key


def main() -> None:
    client = UosApiClient(load_api_key(Path(__file__).with_name(".env")), timeout=60)
    rows = client.search_locations("2026", "20", "창의공학기초설계")
    print(f"조회 결과: {len(rows)}건")
    for row in rows:
        print(
            f"{row.section}분반 | {row.department} | {row.professor} | "
            f"건물 {row.building_number} ({row.building_name}) | "
            f"강의실 {row.room} | {row.schedule} | {row.space_name or '-'}"
        )
    if len(rows) != 8:
        raise SystemExit("예상한 8개 분반과 결과 수가 다릅니다.")


if __name__ == "__main__":
    main()

