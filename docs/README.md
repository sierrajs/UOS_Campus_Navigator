# 서울시립대 교과목 강의실 찾기

## 폴더 구성

최상위의 `run_gui.cmd`, `run_map.cmd`, `run_leaflet.cmd`를 실행합니다.

- `project/`: Python 소스, HTML, 테스트 및 갱신 스크립트
- `project/data/`: 교과목 목록, 지도, 출입구 및 경로 검증 데이터
- `project/.env`: API 키 (Git 제외)
- `project/.env.example`: 키 설정 예시 (Git 포함)
- `docs/README.md`: 사용 설명
- `docs/references/`: API 명세 PDF와 참고 지도 이미지

이 문서 아래의 소스 파일명과 `data/` 경로는 `project/` 기준입니다. Python 스크립트를 직접 실행할 때에는 먼저 `cd project`로 이동하세요. 실행용 `.cmd` 파일은 프로젝트 최상위에 있습니다.

## Leaflet 경로 테스트

`run_leaflet.cmd`를 실행한 뒤 http://127.0.0.1:8765 에서 확인합니다. 지도에서 출발점과 도착점을 클릭하거나 '동서 경로 예시'를 누릅니다. Leaflet 라이브러리는 CDN에서 로드하므로 첫 접속에는 인터넷이 필요합니다. 지도 데이터와 경로 계산은 로컬에서 처리합니다.

동남쪽 돌출 부지는 위도 37.5824559 부근에서 연결한 안내용 경계로 제외했습니다. 원본은 `data/campus_map_osm_original.json`에 보관합니다. `campus_routing.py`를 실행하면 경계를 재생성하고 연결성 테스트 보고서를 저장합니다. OSM 갱신 스크립트도 이 변경을 다시 적용합니다.

경로는 통행 태그를 확인한 길의 동일 좌표·고도 레벨을 연결하고 다익스트라 알고리즘으로 계산합니다. 공유 OSM 노드 ID 대신 좌표로 연결하는 프로토타입이며 출입문 통행 제한, 건물 입구 연결, 실내 안내는 검증하지 않았습니다. 선택점은 70m 이내의 가장 가까운 기존 길 꼭짓점에 맞추며, 선택점부터 길까지의 연결은 경로에 포함하지 않습니다. 계단이 포함될 수 있습니다. 단절된 길은 자동 연결하지 않습니다.

## OSM 학교 경계 지도 확인

`run_map.cmd`를 더블 클릭하면 오프라인 지도 GUI가 열립니다. 휠로 확대/축소하고 드래그로 이동합니다. 지도를 클릭하면 위도·경도를 복사할 수 있습니다.

- 빨간 선: OSM 서울시립대학교 부지 경계 (`way/1012785889`)
- 회색 면: 건물, 파란 선: 보행로, 회색 선: 도로
- 초록색 출입구 심볼: 미래문(쪽문), 정문, 하늘문(후문), 이음문. '건물명·출입구명' 옵션으로 건물명과 출입구 이름을 함께 켜고 끕니다. 출입구 심볼은 유지됩니다.
- `data/campus_entrances.json`: 사용자가 제공한 출입구 좌표. 데스크톱 지도와 Leaflet 지도에서 공통 사용합니다.
- `data/campus_boundary.json`: GeoJSON 형식 학교 경계 (좌표 순서: 경도, 위도)
- `data/campus_map.json`: 학교 경계와 주변 비교용 건물·도로. 주변 요소는 경계로 잘라내지 않았습니다.
- `fetch_campus_map.py`: OSM 데이터 새로 받기

OSM에 등록된 부지를 보여주는 검토용 지도이며 측량 경계가 아닙니다. 이 미리보기는 way 건물을 표시하며 relation으로만 정의된 복합 건물은 포함하지 않습니다. 출입구 보완과 길찾기는 아직 연결하지 않았습니다.

지도 데이터 © OpenStreetMap contributors, ODbL: https://www.openstreetmap.org/copyright

교과목명을 입력하면 서울시립대학교 WISE Open API를 조회해 분반별 건물 번호와 강의실을 보여주는 간단한 데스크톱 GUI입니다.

## 실행

Python 3.10 이상이 필요하며 외부 패키지는 사용하지 않습니다.

1. `project/.env`에 발급받은 키를 넣습니다.

   ```text
   apiKey=발급받은_API_키
   ```

2. `run_gui.cmd`를 더블 클릭하거나 터미널에서 GUI를 실행합니다.

   ```powershell
   .\run_gui.cmd
   ```

기본값은 현재 학년도·학기와 `창의공학기초설계`입니다. 학기는 WISE 규격에 따라 1학기 `10`, 2학기 `20`을 사용합니다. 2026년 2학기는 정식 과목명뿐 아니라 `창공기설` 같은 자동 생성 줄임말과 `ㅊㅇㄱㅎㄱㅊㅅㄱ` 같은 초성으로도 검색할 수 있습니다.

## 구성

- `app.py`: Tkinter GUI
- `run_gui.cmd`: 설치된 Python 또는 Codex 번들 Python으로 GUI 실행
- `uos_api.py`: 교과목, 시간표, 건물·강의실 API 호출 및 결과 결합
- `course_catalog.py`: 교과목 줄임말 생성과 로컬 검색
- `data/courses_2026_20.json`: 2026년 2학기 전체 교과목명·줄임말 목록
- `build_course_catalog.py`: 시간표 API에서 목록을 다시 생성하는 스크립트
- `verify_live.py`: 실제 API로 테스트 교과목을 검증하는 스크립트
- `test_uos_api.py`: 위치 문자열 파서와 건물 매핑 단위 테스트

API 키는 `.env`에서만 읽으며 `.gitignore`로 제외됩니다.

## 참고한 WISE API

- 교과목 검색: `https://wise.uos.ac.kr/COM/ApiSubject/list.do`
- 시간표 조회: `https://wise.uos.ac.kr/COM/ApiTimeTable/list.do`
- 건물·강의실 조회: `https://wise.uos.ac.kr/COM/ApiBldg/list.do`

교과목 검색 응답에는 위치가 없으므로, 같은 학년도의 시간표 응답에 있는 `CLASS_NM`에서 캠퍼스 건물 번호와 강의실을 추출하고 건물·강의실 API로 건물명과 공간명을 확인합니다.
