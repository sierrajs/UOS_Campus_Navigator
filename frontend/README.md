# 서울시립대학교 지도 키오스크 — 프론트엔드 (Svelte)

캠퍼스 길안내 키오스크 화면입니다. 지금 있는 화면:

- **홈** — 안내도, 현위치, 건물 목록, 공지 한 줄
- **건물로 찾기** — 이름·옛 이름·번호·첫소리로 찾기, 첫 글자 칩, 자주 찾는 곳, 위치 미리 보기
- **강의로 찾기** — 강의 고르기(추천·검색 결과·정렬) → 분반 고르기(지금 진행 중/오늘 순서, 요일 칩, 수업 장소별 길안내)
- **공지사항** — 목록과 내용, 글자 크게, 소리로 듣기, 관련 건물 지도에서 보기
기준 문서: `docs/frontend-README.md`, `docs/frontend-accessibility.md`, `api/uos-campus-navigator.openapi.yaml`

## 실행

Node.js 18 이상이 필요합니다.

```bash
cd frontend-svelte
npm install          # 처음 한 번
npm run dev          # 개발 서버 → 터미널에 뜨는 주소를 브라우저로 열기
```

키오스크(라즈베리파이)에 올릴 때:

```bash
npm run build        # dist/ 폴더가 만들어짐
npm run preview      # dist/를 띄워서 확인
```

`dist/`는 글꼴과 지도 라이브러리까지 모두 들어 있어서 **인터넷 없이** 동작합니다.
`dist/`는 웹 서버로 띄워야 합니다. 파일을 더블클릭해서 여는 방식(`file://`)으로는 열리지 않습니다.
예: `python3 -m http.server -d dist 8080`, 또는 목업 서버의 정적 파일 기능 사용.

## 목업 서버와 같이 쓰기

`src/lib/config.js`에서 `useMock: true`면 화면 안의 예시 데이터를 씁니다(서버 불필요).
`false`로 바꾸면 명세의 `/v1/...` 경로로 요청합니다. 개발 중에는 `vite.config.js`가 `/v1` 요청을 목업 서버로 넘겨 줍니다.

```bash
python3 tools/mock_server.py api/uos-campus-navigator.openapi.yaml 8000
```

## 폴더 구조

```
src/
  main.js               시작점. 글꼴·Leaflet 스타일 불러오기
  app.css               색·글꼴 토큰, Leaflet이 만드는 지도 요소 스타일
  App.svelte            화면 배치, 부팅 시 API 호출, 미사용 시 자동 초기화
  components/
    TopBar.svelte       로고 자리 · 제목 · 공지 한 줄 · 시계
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
    campus-data.js      건물 외곽선과 보행로 데이터 (mapVersion 2026-10-16.1)
```

## 학교 로고 넣기

1. 공식 로고 파일을 `public/uos-logo.png`(또는 `.svg`)로 넣습니다.
2. `src/components/TopBar.svelte`의 `logo-slot` div를 아래로 바꿉니다.
   ```html
   <img class="logo" src="./uos-logo.png" alt="서울시립대학교">
   ```
   그리고 같은 파일 `<style>`에 `.logo { height: 3.6em; width: auto; display: block; }`를 추가합니다.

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

## 아직 안 된 것

- **경로 그리기(길안내 화면)**: [여기로 길안내]·[○○으로 길안내]를 누르면 지금은 홈 지도에 도착 건물을 노랗게 표시하고
  "경로 안내 화면은 다음 단계에서 연결합니다" 안내를 띄웁니다. `App.svelte`의 `toRoute`에서 길안내 화면을 열면 됩니다.
- 키오스크 위치(38번 포인트)와 예시 공지 4건, 강의·분반 데이터는 목업 값입니다.
