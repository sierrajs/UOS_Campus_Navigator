# 서울시립대학교 캠퍼스 길안내

키오스크에서 캠퍼스 건물과 강의실을 검색하고 공지사항을 확인할 수 있습니다. 건물을 목적지로 선택하면 연결된 출입구까지의 보행 경로를 비교해 가장 짧은 경로를 안내합니다. 기본 키오스크 `kiosk-01`은 보행 그래프의 38번 지점에 등록되어 있습니다.

| 폴더 | 역할 |
| --- | --- |
| [frontend/](frontend/) | Svelte·Vite 키오스크 화면 |
| [project/backend/](project/backend/) | Flask API와 길찾기 로직 |
| [project/data/](project/data/) | 건물 출입구, 키오스크, 공지 설정 |
| [aaa/](aaa/) | 캠퍼스 지도와 보행 그래프, API 명세 |
| [docs/](docs/) | 백엔드 설정과 API 사용 예시 |

## 로컬 실행

Python과 Node.js·npm을 설치한 뒤, 저장소 루트에서 PowerShell 터미널 두 개를 엽니다.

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

## 프론트엔드와 백엔드를 서로 다른 PC에서 실행

1. 백엔드 PC의 저장소 루트에서 `.\.venv\Scripts\python.exe -m flask --app project.backend run --host 0.0.0.0 --port 8000`으로 실행합니다. 프론트엔드 PC에서 백엔드 PC의 LAN 주소와 TCP 8000 포트에 접속할 수 있어야 합니다.
2. 프론트엔드 PC에서 [프론트엔드 환경변수 예시](frontend/.env.example)를 `frontend/.env`로 복사합니다. `BACKEND_PROXY_TARGET`에 백엔드 주소와 포트를 넣고(예를 들어 `http://192.168.1.20:8000`) Vite를 다시 실행합니다.
3. 브라우저가 백엔드를 직접 호출하는 배포에서는 빌드 전에 `VITE_API_BASE`를 백엔드의 전체 API 주소(예를 들어 `http://192.168.1.20:8000/v1`)로 지정합니다. 백엔드의 `CORS_ALLOWED_ORIGINS`에는 브라우저 주소창에 표시되는 프론트엔드의 스킴, 호스트, 포트를 등록합니다. [CORS 설정](docs/README.md#프론트엔드-cors-설정)

## 테스트 및 빌드

백엔드 테스트는 저장소 루트에서 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s project -p 'test_*.py'
```

프론트엔드 빌드는 `frontend/`에서 `npm run build`로 실행합니다. 결과물은 `frontend/dist/`에 생성됩니다.

[백엔드와 키오스크 설정](docs/README.md#flask-백엔드) · [OpenAPI 명세](aaa/uos-campus-navigator.openapi.v1.yaml)
