# 서울시립대 교과목 강의실 찾기

## Svelte 프론트엔드

키오스크 화면은 저장소 루트의 `frontend/`에 있습니다. 의존성 설치, 개발 서버와
빌드는 해당 폴더에서 실행합니다. [프론트엔드 실행 및 API 설정](../frontend/README.md)

## Flask 백엔드

현재 백엔드는 `project/backend`의 Flask 앱입니다. 저장소 최상위에서 실행합니다.
기존 `project/app.py`는 Tkinter 화면이고 `map_server.py`는 지도 미리보기 서버입니다.

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
# project/.env가 이미 있으면 복사하지 말고 기존 키를 사용합니다.
# Copy-Item project/.env.example project/.env
.venv/Scripts/python.exe -m flask --app project.backend run --host 127.0.0.1 --port 8000
```

설치 이후에는 최상위 `run_backend.cmd`로도 실행할 수 있습니다.
주소는 `http://127.0.0.1:8000/v1/health`이며 Flask 개발 서버로 실행합니다.
라즈베리파이 내부망 공개와 운영 WSGI 배포는 별도 설정 단계입니다.

### Swagger UI에서 API 테스트

서버를 실행한 뒤 [Swagger UI](http://127.0.0.1:8000/docs)를 엽니다.
각 API를 펼치고 **Try it out → 입력값 작성 → Execute**를 누르면 응답 코드·본문·소요 시간을 확인할 수 있습니다.
조회 API는 입력 없이 실행할 수 있는 `/health`, `/meta`부터 확인하세요.
검색은 `type=course`, `q=창공기설`로 테스트할 수 있습니다.
`POST /routes`는 예제 선택에서 `nodeToNode`를 고르면 등록된 노드 사이의 경로를 계산합니다.
건물·키오스크 예제는 아래 설명처럼 연결 데이터가 등록되기 전에는 오류를 반환할 수 있습니다.

- `/docs`와 `/docs/`: Swagger UI
- `/openapi.yaml`: `aaa/uos-campus-navigator.openapi.v1.yaml` 원본
- `/openapi.json`: 동일 명세를 JSON으로 제공하며, `servers`만 현재 서버의 `/v1` 상대 주소로 설정
- `/`: `/docs`로 이동

UI의 CSS·JavaScript는 Swagger UI 5.34.1 공식 배포본을 로컬에서 제공하므로 CDN 접속이 필요하지 않습니다.
출처·무결성·라이선스는 `project/backend/static/swagger-ui`에 보관했습니다.
명세를 수정하면 서버 재시작 후 반영됩니다. 문서와 정적 파일 요청은 API 호출 한도에서 제외합니다.
WISE 조회를 실행할 때는 학교 API 접속이 필요하며, API 키는 브라우저로 전달하지 않습니다.

계약 기준은 `aaa/uos-campus-navigator.openapi.v1.yaml`입니다. 14개 경로를 등록했습니다.

| API | 기능 |
| --- | --- |
| `GET /v1/health`, `/v1/meta` | 서버 상태, 마지막 WISE 호출 성공 여부, 설정 학기·카탈로그·지도 버전 |
| `GET /v1/search?type=course&q=창공기설` | 교과목 줄임말·초성, 건물명·별칭·번호, 강의실 검색 (`type=building/room`) |
| `GET /v1/courses/sections?name=창의공학기초설계` | 분반 단위 수업·교수·건물·강의실. 여러 수업 장소를 `meetings`로 묶음 |
| `GET /v1/buildings`, `/v1/buildings/19` | 건물 목록·상세·선택적 외곽선 |
| `GET /v1/buildings/19/entrances`, `/v1/buildings/19/rooms` | 출입구 상태, WISE 강의실·공간 목록 |
| `GET /v1/map/manifest`, `/v1/map/buildings`, `/v1/map/graph` | 같은 버전의 지도·그래프, SHA-256·바이트 수·ETag |
| `POST /v1/routes` | 노드·건물·키오스크 간 거리 최소 다익스트라 경로 |
| `GET /v1/kiosks/kiosk-01`, `/v1/notices` | 등록된 키오스크, 게시 기간·대상별 공지 |

경로 요청 예시:

```powershell
$routeRequest = @{
    mapVersion = "2026-11-27.3"
    origin = @{ kind = "node"; nodeId = 38 }
    destination = @{ kind = "node"; nodeId = 44 }
    preferences = @{ avoidStairs = $true }
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/v1/routes?includeGeometry=true" -ContentType "application/json" -Body $routeRequest
```

실제 지도 버전은 `GET /v1/meta`로 확인합니다.

### 설정과 현재 데이터 범위

`project/.env`의 설정 이름과 기본값은 `.env.example`에 정리했습니다.
Flask는 `apiKey`, `ACTIVE_YEAR`, `ACTIVE_TERM`, `WISE_TIMEOUT_SECONDS`,
`WISE_CACHE_TTL_SECONDS`, `WISE_SEARCH_SOURCE`, `WISE_CACHE_DIR`, `WISE_CACHE_REFRESH_INTERVAL_SECONDS`,
`RATE_LIMIT_PER_MINUTE`, `CORS_ALLOWED_ORIGINS`를 읽고 같은 이름의 시스템 환경변수를 우선합니다.
`/health`의 `wiseApiReachable`은 해당 Flask 프로세스가 가장 최근에 실행한 WISE 요청의 결과입니다.

건물·출입구·키오스크·공지 등록 데이터는 `project/data/backend_config.json`입니다.
정보기술관은 명세의 `19`로 통일했습니다. 기존 출입구 원본의 번호 `20`은 보존하고 API 매핑에서 교정했습니다.
25개 건물을 저장 지도와 연결했습니다. 생활관 `22`는 식별 가능한 Polygon과 중심 좌표가 없어
현재 건물 목록에 포함되지 않습니다. 위치 데이터 보완이 필요합니다.
정보기술관의 서측·중정측·북측 출입구를 보행 그래프에 연결했습니다. 출입구 접근 구간과 개방 상태는 현장 미확인입니다.
`kiosk-01`은 보행 그래프의 38번 포인트에 등록되어 있습니다. 공지 목록의 `[샘플]` 항목은 게시 기간과 대상 필터 확인용입니다.
`GET /v1/notices`로 전체 대상 공지를, `GET /v1/notices?kioskId=kiosk-01`로 전체 대상과 해당 키오스크 공지를 확인합니다.
배봉관·창공관·시대인재관·중앙도서관·음악관의 출입구 10곳을 보행 그래프에 연결했습니다.
출입구까지의 접근 구간은 피난 안내도와 지도에서 추정했으며 위치와 개방 상태는 현장 미확인입니다.
미디어관·인문학관·대강당·자연과학관의 피난 안내도를 바탕으로 14곳을 표기했습니다. 이 중 인접 보행로와 연결할 수 있는 9곳을 길찾기에 사용합니다.
사용자가 제공한 학생회관 출입구 2곳과 창의혁신관 출입구 3곳을 보행 그래프에 연결했습니다.
100주년 기념관 2곳, 미래관 1곳, 조형관 2곳도 사용자 좌표에 맞춰 연결했습니다. 출입구까지의 접근 구간과 개방 상태는 현장 미확인입니다.
과학기술관, 본관(대학본부), 법학관, 21세기관, 자작마루, 박물관, 경농관, 건설공학관의 사용자 제공 출입구 20곳을 연결했습니다. 박물관은 캠퍼스맵 번호 `29`로 검색하고 길을 찾을 수 있습니다.
전농관과 시대융합관은 출입구 3곳씩 연결했습니다. 음악관의 주차장 쪽 출입구는 기존 위치에 표시하고, 지하 1층 주 출입구와 1층 출입구는 같은 외부 접근점을 사용합니다.
연결점이 없는 건물은 422 `NO_ROUTING_NODE`를 반환합니다.

`routingNodeIds`는 건물의 도착점, `entrances[].connectedNodeId`는 실제로 연결된 출입구의 포인트입니다.
보행 연결을 확인한 뒤 등록합니다. `notices`는 OpenAPI의 Notice 스키마를 따릅니다.
건물·출입구·키오스크 설정이나 지도를 변경한 뒤에는 서버를 재시작하세요. `notices` 변경은 저장하면 자동으로 반영됩니다.
그래프 번호나 연결 데이터를 바꿔 배포할 때는 `map_graph.json`과 `backend_config.json`의
`mapVersion`을 함께 올리고 관련 지도를 하나의 묶음으로 배포하세요.

경로는 거리를 최소화하고 소요 시간은 선택한 엣지의 값을 합산합니다.
폐쇄 엣지와 폐쇄 출입구는 사용하지 않습니다. 계단 회피를 요청하면 계단 없음이 확인된 경로를 우선 탐색합니다.
그런 경로가 없으면 계단으로 표시된 구간을 제외한 경로를 찾으며, 미확인 구간이 포함되면
`STAIRS_DATA_INCOMPLETE`를 함께 반환합니다. 계단을 피할 수 없으면 일반 경로와 `NO_STAIR_FREE_ROUTE`를 반환합니다.
실내 경로는 없습니다.
모든 오류는 `application/problem+json`과 `X-Request-Id`에 대응합니다.
기본 IP별 요청 한도는 분당 120회이며 `/v1/health`는 제외합니다.

### WISE 검색 방식과 캐시 갱신

`GET /v1/search?type=course`, `GET /v1/search?type=room`, `GET /v1/courses/sections`,
`GET /v1/buildings/{buildingId}/rooms`의 쿼리에 `source`를 지정할 수 있습니다.

| 요청 옵션 | 동작 |
| --- | --- |
| `source=cache` | 설정 학기의 저장 데이터를 사용합니다. 저장 캐시가 준비되기 전에는 배포된 카탈로그로 교과목명을 검색할 수 있습니다. 분반·강의실 조회에 필요한 데이터가 없으면 `503 CACHE_UNAVAILABLE`을 반환합니다. |
| `source=live` | WISE에서 시간표 또는 강의실 데이터를 새로 받아 검색합니다. 교과목은 받은 시간표에서 정식명·줄임말·초성으로 검색할 수 있습니다. |
| 생략 | `WISE_SEARCH_SOURCE`를 사용합니다. 기본값인 `auto`는 저장 캐시를 우선 사용합니다. 준비 전에는 기존 카탈로그 검색과 필요 시 WISE 조회를 사용합니다. 이때 프로세스 메모리의 WISE 응답 보관 시간은 `WISE_CACHE_TTL_SECONDS`로 정합니다. |

건물명 검색은 캠퍼스 지도 데이터를 사용합니다. `GET /v1/meta`의 `wiseCache`에서 저장 캐시 준비 여부와 마지막 갱신 시각을 확인할 수 있습니다.

저장소 루트에서 캐시를 한 번 생성하거나 별도 터미널에서 주기 갱신을 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m flask --app project.backend refresh-wise-cache
.\.venv\Scripts\python.exe -m flask --app project.backend refresh-wise-cache --watch
```

`--watch`는 시작 즉시 갱신하고 `WISE_CACHE_REFRESH_INTERVAL_SECONDS`마다 다시 실행합니다. 기본 간격은 6시간입니다.
갱신 프로세스는 서버와 같은 학기 및 캐시 디렉터리 설정으로 하나를 실행합니다. 기본 저장 위치는 `tmp/wise-cache/<학년도>_<학기>.json`입니다.
시간표와 강의실을 모두 받아 파일을 교체하면 Flask가 다음 조회부터 새 파일을 사용합니다.
갱신에 실패하면 이전 캐시를 계속 사용하고, 응답의 `cachedAt`에는 그 데이터의 실제 취득 시각이 남습니다.

### 프론트엔드 CORS 설정

프론트엔드와 백엔드의 출처가 다르면 `project/.env`의 `CORS_ALLOWED_ORIGINS`에 프론트엔드 주소를 넣고
백엔드를 재시작합니다. 여러 주소는 쉼표로 구분하며 스킴·호스트·포트를 브라우저 주소와 맞춥니다.

```dotenv
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

목록이 비어 있으면 교차 출처를 허용하지 않습니다. 등록된 출처는 `/v1/` API의 JSON 요청과
`If-None-Match`를 보낼 수 있고, 응답의 `ETag`, `X-Request-Id`, `Retry-After`를 읽을 수 있습니다.
다른 기기에서 백엔드에 접속하는 경우 서버 주소도 해당 기기에서 접근할 수 있어야 합니다.

### 공지로 보행 구간 통제

1. `GET /v1/map/graph`의 `edges`에서 `from`과 `to` 포인트를 확인하고 통제할 구간의 `id`를 찾습니다. 여러 구간을 막으려면 해당 ID를 모두 지정합니다.
2. `project/data/backend_config.json`의 `notices` 배열에 공지를 추가하고 `closedEdgeIds`에 구간 ID를 넣습니다. 아래는 1번과 2번 포인트 사이 `E001`을 통제하는 설정 예시입니다.

```json
{
  "id": "walkway-maintenance",
  "title": "보행로 일부 통제",
  "body": "보행로 보수 공사로 1번과 2번 포인트 사이의 통행을 일시 제한합니다.",
  "startsAt": "2026-12-01T09:00:00+09:00",
  "endsAt": "2026-12-01T18:00:00+09:00",
  "kioskIds": [],
  "closedEdgeIds": ["E001"],
  "updatedAt": "2026-11-23T09:00:00+09:00"
}
```

3. 실행 중인 백엔드가 읽는 설정 파일을 저장합니다. 다음 공지 조회와 경로 계산에 변경이 반영됩니다. 키오스크는 3초 간격으로 공지를 확인하고, 통제가 바뀌면 지도와 표시 중인 경로를 자동으로 갱신합니다. 저장 중 파일을 읽을 수 없거나 공지 설정에 오류가 있으면 마지막으로 유효했던 공지를 사용합니다.

시작 시각부터 종료 시각 직전까지 양방향 검색에서 해당 구간을 제외합니다. 우회로가 없으면 `ROUTE_NOT_FOUND`를 반환합니다. 종료 시각이 지나면 구간이 자동으로 검색에 복귀합니다. `endsAt`이 `null`이면 공지를 내릴 때까지 통제가 계속됩니다.

`kioskIds`는 공지 표시 대상을 지정합니다. 통제는 모든 출발지에 적용됩니다. 건물 목적지 검색은 남은 보행 구간으로 갈 수 있는 출입구 중 최단 경로를 찾습니다. 지도를 갱신할 때 통제 대상 ID도 새 그래프와 대조하세요.

#### 시연용 공지 켜기와 끄기

시연 전에 [notice_presets.json](../project/data/notice_presets.json)에 공지 ID를 키로 두고 제목, 본문과 통제 구간을 준비합니다. 제공된 `demo-it-west-closure`는 정보기술관 서쪽의 220번과 221번 지점 사이인 `E287`을 통제합니다. 일반 공지는 `closedEdgeIds`를 생략하거나 빈 배열로 둡니다.

백엔드를 실행 중인 호스트에서 저장소 루트의 별도 터미널을 열어 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m flask --app project.backend set-notice demo-it-west-closure on
.\.venv\Scripts\python.exe -m flask --app project.backend set-notice demo-it-west-closure off
```

라즈베리파이에서는 배포된 `~/navi`에서 `.venv/bin/python`으로 같은 Flask 명령을 실행합니다. `on`은 즉시 게시 기간을 시작하고, `off`는 공지와 통제를 함께 내립니다. 준비 파일은 다음 시연에 다시 사용할 수 있습니다. `kiosk-01`에서 19번 정보기술관 길안내를 켠 상태로 실행하면 화면 갱신 주기에 맞춰 우회와 복귀를 볼 수 있습니다.

### 키오스크 설치 위치 설정

`GET /v1/map/graph` 응답의 `nodes[].id`에서 설치 위치에 해당하는 보행 포인트 번호를 고릅니다.
아래 예시는 `kiosk-01`을 38번 포인트에 등록합니다. 같은 ID로 다시 실행하면 설치 위치를 변경합니다.

```powershell
.venv/Scripts/python.exe -m flask --app project.backend set-kiosk kiosk-01 38 --name "키오스크 01"
```

명령은 `backend_config.json`의 `kiosks`에 ID, 표시 이름, `nodeId`를 저장합니다. 백엔드를 재시작하면
`GET /v1/kiosks/kiosk-01`에서 해당 포인트 번호와 표시 좌표를 확인할 수 있습니다.
기존 설정에 표시용 `location`이 있으면 읽을 때 그 좌표를 사용하며, 위 명령으로 위치를 지정하면 새 포인트 좌표를 사용합니다.

`POST /v1/routes`에는 현재 `mapVersion`과 `origin = @{ kind = "kiosk"; kioskId = "kiosk-01" }`을 보냅니다.
서버가 등록된 번호를 출발 노드로 사용합니다. 호출자가 번호를 직접 전달할 때는
`origin = @{ kind = "node"; nodeId = 38 }`을 사용합니다.

### 테스트

```powershell
.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
.venv/Scripts/python.exe -X utf8 -m unittest discover -s project -p 'test_*.py'
```

테스트는 실제 API 키나 네트워크를 사용하지 않고 OpenAPI 문서 자체와 응답 스키마,
캐시, 오류, 병렬 엣지, 역방향 좌표, 폐쇄, 계단 회피, 공지의 게시 기간과 대상,
ETag와 배포 파일 해시를 검증합니다.

서버가 실행 중일 때 실제 `.env`의 키로 학교 조회와 캐시 재사용을 확인하려면 다음을 실행합니다.
이 검증은 WISE API를 호출하며 키 값은 읽거나 출력하지 않습니다.

```powershell
.venv/Scripts/python.exe -X utf8 tools/verify_backend_live.py
```

## 다른 환경에서 이어가기

새 환경에서는 이 저장소를 복제한 뒤 루트 README의 실행 절차를 따르세요. 실제 API 키는 `project/.env.example`을 참고해 별도로 설정합니다. [프론트엔드와 백엔드 실행](../README.md#로컬-실행)

## 폴더 구성

Flask API는 최상위의 `run_backend.cmd`로 실행합니다. 기존 교과목 GUI와 지도 도구는 `run_gui.cmd`, `run_map.cmd`, `run_leaflet.cmd`에서 실행합니다.

- `frontend/`의 Svelte 키오스크 화면
- `project/`: Python 소스, HTML, 테스트 및 갱신 스크립트
- `project/data/`: 교과목 목록, 지도, 출입구 및 경로 검증 데이터
- `project/.env`: API 키 (Git 제외)
- `project/.env.example`: 키 설정 예시 (Git 포함)
- `docs/README.md`: 사용 설명
- `docs/references/`: API 명세 PDF와 참고 지도 이미지

이 문서 아래의 소스 파일명과 `data/` 경로는 `project/` 기준입니다. Python 스크립트를 직접 실행할 때에는 먼저 `cd project`로 이동하세요. 실행용 `.cmd` 파일은 프로젝트 최상위에 있습니다.

## Leaflet 경로 테스트

`run_leaflet.cmd`를 실행하면 로컬 지도 서버가 열립니다. 기본 주소는 http://127.0.0.1:8766 이며, 해당 포트가 사용 중이면 `8767`부터 빈 포트를 자동으로 찾아 브라우저를 엽니다. `8765`는 비어 있어도 자동 선택하지 않습니다. `MAP_PORT` 환경 변수로 시작 포트를 바꿀 수 있습니다. 지도에서 출발점과 도착점을 클릭하거나 '동서 경로 예시'를 누릅니다. Leaflet 라이브러리는 CDN에서 로드하므로 첫 접속에는 인터넷이 필요합니다. 지도 데이터와 경로 계산은 로컬에서 처리합니다.

프론트엔드와 같은 [건물·안내 경계](../frontend/src/lib/campus-base.json)와 [보행 그래프](../aaa/map_graph.json)를 표시합니다.

보행로에 출입구를 연결한 건물을 도착지로 클릭하면 백엔드와 같은 그래프로 경로를 계산합니다. 지도에서 고른 출발점을 가까운 보행로에 투영한 뒤, 출입구까지 이어지는 전체 보행 거리가 가장 짧은 경로를 표시합니다. 경로선은 선택된 출입구에서 끝납니다.

지도 좌표 두 곳을 선택하면 각 좌표를 70m 이내의 가장 가까운 보행 그래프 노드에 맞춰 경로를 계산합니다. 클릭한 점에서 노드까지의 거리를 별도로 표시합니다. 계단이 포함될 수 있습니다. [현재 데이터 범위](#설정과-현재-데이터-범위)

## 오프라인 지도 확인

`run_map.cmd`를 더블 클릭하면 오프라인 지도 GUI가 열립니다. 휠로 확대/축소하고 드래그로 이동합니다. 지도를 클릭하면 위도·경도를 복사할 수 있습니다.

- 빨간 선은 프론트엔드와 같은 안내용 캠퍼스 경계입니다.
- 회색 면은 건물, 파란 선은 보행 그래프입니다.
- 초록색 출입구 심볼: 미래문(쪽문), 정문, 하늘문(후문), 이음문. '건물명·출입구명' 옵션으로 건물명과 출입구 이름을 함께 켜고 끕니다. 출입구 심볼은 유지됩니다.
- 주황색 심볼은 건물 출입구입니다. 사용자가 제공한 좌표와 피난도 기반 추정 좌표를 표시합니다.
- `data/campus_entrances.json`: 사용자가 제공한 출입구 좌표. 데스크톱 지도와 Leaflet 지도에서 공통 사용합니다.
- `data/building_entrances.json`에 건물 출입구 좌표를 저장합니다. Leaflet의 `정보기술관 출입구 테스트` 버튼으로 해당 출입구를 확대할 수 있습니다.
- `data/campus_boundary.json`: GeoJSON 형식 학교 경계 (좌표 순서: 경도, 위도)
- `data/campus_map.json`: 학교 경계와 주변 비교용 건물·도로. 주변 요소는 경계로 잘라내지 않았습니다.
- `fetch_campus_map.py`: OSM 데이터 새로 받기

OSM 원본은 `data/campus_map_osm_original.json`에 보관합니다. `campus_routing.py`는 OSM 경계를 재생성하고 연결성 테스트 보고서를 저장합니다.

지도 데이터 © OpenStreetMap contributors, ODbL: https://www.openstreetmap.org/copyright

교과목명을 입력하면 서울시립대학교 WISE Open API를 조회해 분반별 건물 번호와 강의실을 보여주는 간단한 데스크톱 GUI입니다.

## 실행

Python 3.10 이상이 필요합니다. 아래의 기존 Tkinter GUI는 표준 라이브러리만 사용합니다. Flask 백엔드와 전체 테스트에는 위에서 안내한 requirements 설치가 필요합니다.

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

## GUI 없는 학교 API 호출·통합 테스트

`project/api_checks/`는 보고서에서 API별 요청·응답과 결합 과정을 재현하기 위한 콘솔 예제입니다. Python 표준 라이브러리만 사용하며 GUI·브라우저·지도 서버를 실행하지 않습니다. 기존 `uos_api.py`의 HTTP 호출, 키 로딩, 위치 파서를 재사용하지만 과목 검색과 응답 결합 과정은 예제에서 직접 확인할 수 있습니다. 기존 GUI 동작과 저장된 과목 목록은 바꾸지 않습니다.

아래 명령은 **프로젝트 최상위에서 PowerShell로 실행**합니다. `python`이 설치되어 있어야 합니다. `-X utf8`은 Windows 콘솔·리디렉션에서 한글이 깨지는 것을 방지합니다. API 키는 작업 디렉터리와 관계없이 `project/.env`의 `apiKey`에서 읽습니다.

```powershell
cd project

# 1. 교과목 검색: 과목명 → 학수번호·분반
python -X utf8 -m api_checks.subject --year 2026 --term 20 --subject "창의공학기초설계"

# 2. 시간표: 학기 전체 응답 → 입력한 정식 과목명으로 로컬 필터링
python -X utf8 -m api_checks.timetable --year 2026 --term 20 --subject "창의공학기초설계"

# 3. 건물·강의실: 전체 응답 → 건물명·호실로 로컬 필터링
python -X utf8 -m api_checks.buildings --building "전농관" --room "105"

# 4. 최소기능 통합 검색: API 3종을 각각 한 번씩 순서대로 호출·결합
python -X utf8 -m api_checks.search --year 2026 --term 20 --subject "창의공학기초설계"

# 선택: 8개 분반 검증 + 보고서용 JSON 저장
python -X utf8 -m api_checks.search --subject "창의공학기초설계" --expect-sections 8 --output ../tmp/api_checks/search.json

# 실제 API를 호출하지 않는 회귀 테스트
python -X utf8 -m unittest discover -v
```

`api_checks/subject.py`, `timetable.py`, `buildings.py`에는 API별 주소·요청 파라미터·응답 배열 이름이 명시되어 있습니다. 공통 모듈 `common.py`는 HTTP POST 후 JSON 배열과 필드 형식을 검사하고, URL·요청값·응답 필드·건수·호출 소요시간·샘플을 기록합니다. `apiKey`는 항상 마스킹하며, 응답에 키가 포함되는 경우에도 출력·저장 전에 제거합니다. 전체 원본 응답이나 교수명은 결과 파일에 저장하지 않습니다.

통합 예제 `api_checks/search.py`의 결합 순서는 다음과 같습니다.

1. 교과목 API의 `subjectList`에서 정식 과목명, `SUBJECT_NO`(학수번호), `DVCL_NO`(분반)를 확인합니다. 정식 이름 완전 일치를 우선하며, 없으면 학교 API가 반환한 부분 일치 과목을 사용합니다.
2. 시간표 API의 학기 전체 `INFO`에서 과목명과 **학수번호·분반 쌍**이 일치하는 행을 선택합니다. 이 API에는 과목명 검색 파라미터를 보내지 않습니다.
3. `CLASS_NM`의 `금[6,7,8,9]/1-105` 같은 문자열에서 시간, 지도 건물 번호 `1`, 호실 `105`를 추출합니다.
4. 기존 `CAMPUS_BUILDINGS` 매핑으로 지도 번호를 건물명으로 바꾼 뒤, 건물 API의 **건물명·호실**로 공간 정보를 연결합니다. 건물 API의 내부 코드 필드는 실제 응답 기준 `BUILDING`이며 지도 번호와 동일한 번호 체계가 아닙니다.

최소기능 재현에 집중하므로 로컬 줄임말·초성 검색은 포함하지 않습니다. 정식 과목명을 사용하는 것이 가장 명확합니다. 건물명 매핑에 없는 건물은 `미확인 건물`, 공간 상세정보가 연결되지 않은 행은 `room_metadata_found: false`로 구분합니다. 온라인 수업이나 형식이 다른 위치 문자열은 `missing_locations`에 남깁니다. `location_count`는 시간·장소 행 수이며 한 분반의 수업 장소가 여러 곳이면 `section_count`보다 클 수 있습니다.

모든 예제는 `--sample`(기본 3), `--timeout`(기본 60초), `--env-file`, `--output`을 지원합니다. 파일을 저장하려면 `--output`을 지정합니다. 성공 시 종료 코드 `0`, 오류·검색 결과 없음·선택한 분반 수 검증 불일치 시 `1`을 반환합니다. 잘못된 명령행 인자는 `2`를 반환합니다. `--expect-sections`를 생략하면 분반 수를 8개로 고정하지 않습니다. 시간표 API는 현재 단일 호출에 약 18초가 걸리므로, 속도 비교 수치는 실행 환경과 호출 시점에 따른 관측값으로만 사용하세요.

### 실제 호출 검증 결과 (2026-10-16)

기본값인 2026년 2학기(`term=20`), `창의공학기초설계`로 API 3종의 단독 호출과 통합 호출을 모두 검증했습니다. 아래는 당시 관측 기록입니다. 보고서용 출력과 DOCX는 별도 보관 자료이며 이 저장소에는 포함하지 않습니다. 현재 응답은 위의 API 검증 명령으로 다시 확인하세요.

| 검증 항목 | 이번 실제 응답 |
| --- | --- |
| 교과목 검색 | 학수번호 `30000`, 8개 분반 |
| 시간표 조회 | 전체 3,022행 중 해당 과목 8행 |
| 건물·강의실 조회 | 전체 2,204행, 전농관 105호 상세정보 확인 |
| 통합 검색 | 8개 분반·8개 시간/장소 행, 공간 상세정보 8건 연결 |
| 자동 회귀 테스트 | 신규 15개 포함 전체 29개 통과 (실제 API 호출 없음) |

| 분반 | 지도 건물 번호 | 건물명 | 강의실 |
| --- | --- | --- | --- |
| 01, 05, 07 | 1 | 전농관 | 105 |
| 02, 03, 04 | 37 | 100주년 기념관 | 나601 |
| 06, 08 | 25 | 미디어관 | 401 |

이번 시간표 응답 건수는 이전 저장 목록의 3,024행과 다릅니다. 이는 서로 다른 시점의 조회 결과이므로, 이번 결과를 과거 보고서의 수치로 대체하거나 응답 건수를 상수로 단정하지 않습니다. 실제 호출은 데이터 연결의 동작을 검증한 것이며 현장의 강의실 사용 여부를 확인한 것은 아닙니다.
