# 서울시립대학교 캠퍼스 길안내

서울시립대학교 캠퍼스에서 건물과 강의실을 찾고, 키오스크가 설치된 위치에서 목적지 건물까지 걸어가는 길을 안내하는 프로젝트입니다. 터치스크린용 웹 화면과 길찾기 API, 캠퍼스 지도 데이터, 데이터 확인용 도구를 함께 제공합니다.

## 주요 기능

| 화면 | 할 수 있는 일 |
| --- | --- |
| **캠퍼스 지도** | 키오스크 현위치, 건물 번호와 이름, 안내 경로, 계단과 통제 구간을 확인합니다. |
| **건물 찾기** | 이름·이전 명칭·번호·초성으로 건물을 검색하고 위치를 확인합니다. 연결된 출입구까지의 최단 경로를 안내하며, 지도와 검색 결과 화면에서 **계단 피하기**를 선택할 수 있습니다. |
| **강의 찾기** | 교과목을 검색하고 분반별 시간과 강의실을 확인합니다. 길찾기는 선택한 강의실이 있는 건물의 출입구까지 안내합니다. |
| **공지사항** | 키오스크별 공지와 관련 건물을 확인합니다. 통제 공지가 발효되면 지도에 해당 보행 구간을 표시하고, 길찾기에서 그 구간을 제외합니다. |

길찾기 범위는 캠퍼스 실외 보행망입니다. 일부 출입구의 위치와 개방 상태는 현장 확인이 필요하며, 계단 정보가 부족한 구간이 있습니다. [지도 데이터 범위](docs/README.md#설정과-현재-데이터-범위)

## 시스템 구성

```mermaid
flowchart LR
    Kiosk["키오스크 화면<br/>Svelte · Leaflet"] -->|"/v1 검색 · 길찾기 · 공지"| API["Flask API"]
    API --> Router["보행 경로 계산"]
    Router --> Graph["공통 보행 그래프"]
    Kiosk --> Graph
    API --> Config["건물 · 출입구 · 키오스크 · 공지 설정"]
    API --> Cache["학기별 WISE 캐시"]
    API --> WISE["서울시립대 WISE Open API"]
    WISE -->|"캐시 갱신"| Cache
```

프론트엔드는 키오스크 ID를 출발점으로, 선택한 건물 번호를 목적지로 보냅니다. 백엔드는 지도 버전과 통제 구간을 확인하고 선택한 출입구, 거리, 예상 시간, 지도에 그릴 경로 좌표를 반환합니다. 강의·분반 조회는 저장 캐시를 우선 사용하며, API 요청의 `source`로 캐시 또는 실시간 조회를 지정할 수 있습니다. [OpenAPI 명세](aaa/uos-campus-navigator.openapi.v1.yaml) · [WISE 검색과 캐시](docs/README.md#wise-검색-방식과-캐시-갱신)

### 저장소에서 찾을 수 있는 것

| 위치 | 내용 |
| --- | --- |
| [frontend/](frontend/) | Svelte 5·Vite 키오스크와 Leaflet 지도. [프론트엔드 개발 문서](frontend/README.md) |
| [project/backend/](project/backend/) | Flask API, 보행 경로 계산, WISE 캐시와 운영 명령 |
| [project/uos_api.py](project/uos_api.py), [project/api_checks/](project/api_checks/) | WISE 연동과 교과목·시간표·강의실 응답을 확인하는 콘솔 도구 |
| [aaa/map_graph.json](aaa/map_graph.json) | 보행 지점과 지점을 잇는 구간, 거리, 계단·통행 정보 |
| [project/data/backend_config.json](project/data/backend_config.json) | 건물 ID, 출입구와 보행 지점의 연결, 키오스크 등록 정보, 공지 |
| [project/data/](project/data/), [campus-base.json](frontend/src/lib/campus-base.json) | 서버에서 사용하는 지도와 교과목 카탈로그, 화면에서 사용하는 건물 외곽선과 안내 경계 |
| [docs/README.md](docs/README.md), [docs/references/](docs/references/) | 백엔드 운영 절차, API 사용 예시, WISE 명세와 참고 지도 |

## 로컬 실행

Python 3.10 이상과 Node.js·npm을 설치한 뒤, 저장소 루트에서 PowerShell 터미널 두 개를 엽니다.

### 1. 백엔드

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\run_backend.cmd
```

실행 후 [헬스 체크](http://127.0.0.1:8000/v1/health)와 [Swagger UI](http://127.0.0.1:8000/docs)를 열 수 있습니다. 학교 WISE에서 분반과 강의실 정보를 조회하려면 [백엔드 환경변수 예시](project/.env.example)를 `project/.env`로 복사하고 발급받은 키를 `apiKey`에 설정한 후 서버를 실행합니다.

### 2. 프론트엔드

```powershell
cd frontend
npm ci
npm run dev
```

[키오스크 화면](http://localhost:5173)을 엽니다. Vite는 기본 설정에서 화면의 `/v1` 요청을 `http://127.0.0.1:8000`으로 전달합니다. [프론트엔드 실행 및 배포](frontend/README.md)

### 프론트엔드와 백엔드를 서로 다른 PC에서 실행

1. 백엔드 PC의 저장소 루트에서 `.\.venv\Scripts\python.exe -m flask --app project.backend run --host 0.0.0.0 --port 8000`으로 실행합니다. 프론트엔드 PC에서 백엔드 PC의 LAN 주소와 TCP 8000 포트에 접속할 수 있어야 합니다.
2. 프론트엔드 PC에서 [프론트엔드 환경변수 예시](frontend/.env.example)를 `frontend/.env`로 복사합니다. `BACKEND_PROXY_TARGET`에 백엔드 주소와 포트를 넣고(예를 들어 `http://192.168.1.20:8000`) Vite를 다시 실행합니다.
3. 브라우저가 백엔드를 직접 호출하는 배포에서는 빌드 전에 `VITE_API_BASE`를 백엔드의 전체 API 주소(예를 들어 `http://192.168.1.20:8000/v1`)로 지정합니다. 백엔드의 `CORS_ALLOWED_ORIGINS`에는 브라우저 주소창에 표시되는 프론트엔드의 스킴, 호스트, 포트를 등록합니다. [CORS 설정](docs/README.md#프론트엔드-cors-설정)

## 운영과 데이터 변경

| 작업 | 방법 |
| --- | --- |
| **시연 중 키오스크 변경** | 화면 URL에 `?kioskId=kiosk-01`, `?kioskId=kiosk-02`, `?kioskId=kiosk-03`을 붙여 각각 38번, 111번, 173번 지점에서 출발합니다. 생략하면 `kiosk-01`을 사용합니다. URL 선택은 빌드나 서버 재시작 없이 적용됩니다. |
| **설치 위치·출입구 갱신** | 키오스크 위치는 `set-kiosk` 명령으로, 출입구 연결은 `backend_config.json`에서 설정한 뒤 백엔드를 재시작합니다. 보행 그래프가 바뀌면 설정의 `mapVersion`을 맞추고 화면의 지도 데이터도 함께 배포합니다. [키오스크 설치 위치](docs/README.md#키오스크-설치-위치-설정) · [지도와 출입구 설정](docs/README.md#설정과-현재-데이터-범위) |
| **공지 작성과 보행로 통제** | 서버의 `backend_config.json`에서 `notices`를 편집하거나, `notice_presets.json`에 미리 준비한 공지를 `set-notice <ID> on\|off`로 제어합니다. 백엔드는 다음 경로 요청에 적용하고, 화면은 3초마다 확인해 지도와 안내 중인 경로를 갱신합니다. [공지로 보행 구간 통제](docs/README.md#공지로-보행-구간-통제) |
| **학기별 WISE 캐시 갱신** | `project/.env`에 학년도·학기와 API 키를 설정하고 `refresh-wise-cache`로 캐시를 생성합니다. 별도 프로세스에서 `--watch` 옵션을 쓰면 설정 주기마다 갱신하며, `GET /v1/meta`에서 상태를 확인할 수 있습니다. [캐시 생성과 주기 설정](docs/README.md#wise-검색-방식과-캐시-갱신) |
| **라즈베리파이 배포** | [setup_pi.sh](setup_pi.sh)는 빌드된 화면을 포함한 `navi.tgz`를 받아 Gunicorn을 systemd 서비스로 등록합니다. nginx가 화면을 제공하고 `/v1` 요청을 백엔드로 전달하며, 데스크톱 로그인 시 Chromium이 키오스크 모드로 열립니다. |

## 지도와 학교 API 확인 도구

| 실행 | 용도 |
| --- | --- |
| [run_leaflet.cmd](run_leaflet.cmd) | 브라우저에서 보행 지점 두 곳을 선택하거나 건물 출입구를 도착점으로 정해 경로를 확인합니다. [Leaflet 경로 테스트](docs/README.md#leaflet-경로-테스트) |
| [run_map.cmd](run_map.cmd) | 오프라인 지도에서 건물, 보행로, 출입구를 확인하고 클릭한 지점의 좌표를 복사합니다. [오프라인 지도 확인](docs/README.md#오프라인-지도-확인) |
| [run_gui.cmd](run_gui.cmd) | Tkinter 창에서 WISE로 교과목을 검색하고 분반별 건물과 강의실을 확인합니다. [데스크톱 실행](docs/README.md#실행) |
| [project/api_checks/](project/api_checks/) | 콘솔에서 WISE API의 개별 응답과 교과목·분반·강의실 데이터의 결합 결과를 확인합니다. [API 호출 예시](docs/README.md#gui-없는-학교-api-호출통합-테스트) |

## 테스트 및 빌드

백엔드 테스트는 저장소 루트에서 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s project -p 'test_*.py'
```

프론트엔드 빌드는 `frontend/`에서 `npm run build`로 실행합니다. 결과물은 `frontend/dist/`에 생성됩니다.

백엔드 테스트는 실제 WISE 호출 없이 API 명세, 검색과 캐시, 길찾기, 출입구 연결, 공지 통제 동작을 검증합니다. [실제 WISE 연동 검증](docs/README.md#테스트)

지도 데이터 © OpenStreetMap contributors. [ODbL 라이선스](https://www.openstreetmap.org/copyright)
