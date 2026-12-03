# 서울시립대학교 지도 키오스크 — 프론트엔드 (Svelte)

캠퍼스 길안내 키오스크 화면입니다. 지금 있는 화면:

- **홈** — 안내도, 현위치, 건물 목록, 공지 한 줄
- **건물로 찾기** — 이름·옛 이름·번호·첫소리로 찾기, 첫 글자 칩, 자주 찾는 곳, 위치 미리 보기
- **강의로 찾기** — 강의 고르기(추천·검색 결과·정렬) → 분반 고르기(지금 진행 중/오늘 순서, 요일 칩, 수업 장소별 길안내)
- **공지사항** — 목록과 내용, 글자 크게, 소리로 듣기, 관련 건물 지도에서 보기
API 계약은 저장소의 [OpenAPI 명세](../aaa/uos-campus-navigator.openapi.v1.yaml)를 참고합니다.

## 개발 실행

Node.js와 npm을 설치한 뒤 저장소 루트에서 실행합니다.

```powershell
cd frontend
npm ci
npm run dev
```

백엔드는 저장소 루트에서 별도로 실행합니다. 같은 PC의 기본 백엔드 주소는
`http://127.0.0.1:8000`입니다. 실행 방법은 [백엔드 문서](../docs/README.md#flask-백엔드)를 참고합니다.

다른 PC의 백엔드를 사용하려면 프론트엔드 폴더에서 `.env.example`을 `.env`로 복사하고
`BACKEND_PROXY_TARGET`을 백엔드 PC의 접속 가능한 주소와 포트로 변경합니다.
개발 서버와 미리보기 서버는 브라우저의 `/v1` 요청을 이 주소로 전달합니다.

## 빌드와 배포

```powershell
npm run build
npm run preview
```

`dist/`는 글꼴과 지도 라이브러리를 포함한 정적 빌드입니다. 웹 서버에서 제공하고,
같은 출처로 API를 서비스할 때는 웹 서버의 `/v1`을 백엔드로 연결합니다.
브라우저에서 다른 출처의 백엔드를 직접 호출한다면, 빌드 전에 `VITE_API_BASE`를
`http://<백엔드 주소>:8000/v1` 형태로 설정하고 백엔드의
[허용 출처 설정](../docs/README.md#프론트엔드-cors-설정)에 프론트엔드 주소를 등록합니다.

## 목업 모드

`src/lib/config.js`에서 `useMock: true`로 설정하면 화면 안의 예시 데이터를 사용합니다.

## 시연용 키오스크 위치 선택

주소에 `?kioskId=kiosk-01`, `?kioskId=kiosk-02`, `?kioskId=kiosk-03`을 붙여 화면을 엽니다.
각각 38번, 111번, 173번 포인트에서 출발하며, 현위치와 키오스크 대상 공지도 해당 ID를 사용합니다.
쿼리가 없거나 지원 범위를 벗어난 ID를 지정하면 `kiosk-01`을 사용합니다.
이 기능이 들어간 프론트엔드와 세 ID가 등록된 백엔드를 준비하면 이후에는 URL만 바꾸면 됩니다.

## 강의 검색과 분반 조회

강의 검색은 캐시를 기본으로 사용합니다. `실시간`을 선택하고 검색을 누르면 학교 WISE API로 조회합니다. 분반 화면은 강의를 고를 때의 조회 방식을 이어받으며, 화면에서 방식을 바꾸면 현재 강의의 분반을 다시 조회합니다. [백엔드 캐시 설정](../docs/README.md#wise-검색-방식과-캐시-갱신)

## 폴더 구조

```
src/
  main.js               시작점. 글꼴·Leaflet 스타일 불러오기
  app.css               색·글꼴 토큰, Leaflet이 만드는 지도 요소 스타일
  App.svelte            화면 배치, 부팅 시 API 호출, 미사용 시 자동 초기화
  components/
    TopBar.svelte       로고, 제목, 공지 한 줄, 시계
    CampusMap.svelte    Leaflet 안내도, 범례, 지도 조작 버튼
    PlaceCard.svelte    건물을 눌렀을 때 뜨는 카드
    Rail.svelte         찾기 버튼 세 개 + 건물 목록
    Footer.svelte       출처 · 학기 · 지도 버전 · 서버 상태
    Stage.svelte        홈 위에 덮는 화면 틀 (1920×1080 기준, 창 크기에 맞춰 비율 유지)
    PageHead.svelte     [처음으로] + 제목 줄
    Stepper.svelte      강의로 찾기 진행 단계 (1 강의 → 2 분반 → 3 길안내)
    SearchBox.svelte    큰 검색창
    Keyboard.svelte     화면 키보드 (한글 두벌식 + 숫자)
    MiniMap.svelte      검색 화면 오른쪽 작은 위치 지도 (SVG)
    Hl.svelte           검색어와 맞는 부분 형광펜 표시
  screens/
    BuildingSearch.svelte  건물로 찾기
    CourseSearch.svelte    강의로 찾기 1단계 (강의 고르기)
    CourseSections.svelte  강의로 찾기 2단계 (분반 고르기)
    Notices.svelte         공지사항
  lib/
    config.js           키오스크 ID, API 주소, 목업 여부, 시간 설정
    api.js              API 호출 (목업 / 실제 서버)
    buildings.js        건물 목록과 색 분류 (주요 시설 목록은 여기서 수정)
    ui.svelte.js        여러 컴포넌트가 같이 쓰는 상태 (지금 화면, 선택한 건물, 안내 문구)
    hangul.js           한글 조합(두벌식), 첫소리, 검색어 일치 범위, '으로/로'
    typing.svelte.js    검색창 입력 상태 (화면 키보드와 공유)
    schedule.js         지금 시각, 교시 → 시각, 분반의 '오늘' 상태
    minimap.js          작은 지도용 좌표 변환
    mock-courses.js     목업 강의·분반 데이터
    campus-data.js      공통 바탕 지도와 보행 그래프 로드
    campus-base.json    건물 외곽선과 안내용 캠퍼스 경계
```

## 학교 로고

상단의 학교 로고는 `public/logo.svg`에 있습니다. 다른 파일명을 사용하려면
`src/components/TopBar.svelte`의 로고 이미지 경로도 함께 변경합니다.

## 화면 크기

홈은 창 크기에 맞춰 배치가 바뀝니다. 검색·공지 화면은 키오스크 화면(1920×1080) 기준으로 그렸고,
다른 크기의 창에서는 비율을 지킨 채 통째로 줄이거나 늘립니다(`Stage.svelte`).

## 정해 둔 가정 (확인 필요)

- **교시 → 시각**: 명세의 `meetings[].periods`는 교시 번호만 줍니다. `config.js`의 `periods`에서
  1교시 09:00 시작, 교시마다 1시간, 수업 50분으로 계산합니다. 학교 시간표 기준이 확인되면 이 값만 고치면 됩니다.
- **목업 시각**: 목업(`useMock: true`)으로 볼 때는 '진행 중' 표시를 확인할 수 있게 `demoNow`(수요일 10:32)를 기준으로
  분반 상태와 '새 공지'를 계산합니다. 홈의 시계는 실제 시각입니다. 실제 시각으로 보려면 `demoNow: null`.
- **'오늘 수업 있는 분반 N개'**: 명세의 강의 검색 결과에는 이 값이 없습니다. 목업만 `xTodayCount`로 주고,
  서버 모드에서는 '분반 N개'만 보이며 정렬 버튼은 '분반 많은 순'이 됩니다. 백엔드가 주면 같은 이름으로 받습니다.
- **새 공지**: 게시 시작(`startsAt`)이 3일 안이면 표시합니다 (`newNoticeDays`).
- **소리로 듣기**: 브라우저 음성 합성을 씁니다. 기기에 한국어 음성이 없으면 버튼이 '소리 지원 안 됨'으로 꺼집니다.
  라즈베리파이 Chromium에는 한국어 음성이 기본으로 없을 수 있어 설치 확인이 필요합니다.

## 지도와 길찾기

서버 모드에서는 키오스크 설정과 지도 버전을 API에서 조회하고, 경로 요청의
`includeGeometry=true` 응답에 포함된 선을 지도에 그립니다.
기본 지도는 `campus-base.json`의 건물·경계 도형과 저장소의 [공통 보행 그래프](../aaa/map_graph.json)를 읽습니다.
Tkinter와 Leaflet 미리보기도 같은 데이터를 사용합니다. 프론트엔드 빌드는 저장소 전체를 받은 상태에서 실행합니다.
