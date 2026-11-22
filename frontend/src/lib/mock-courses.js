// 목업 강의 데이터. 실제로는 백엔드가 WISE 시간표에서 만들어 준다.
// 형식은 명세의 CourseSearchItem / CourseSection 과 같다.
import { BUILDING_BY_ID } from './buildings.js';

const ref = (id) => ({ id, name: BUILDING_BY_ID.get(id)?.short ?? '미확인 건물', routable: true });
const meet = (day, periods, buildingId, room) => ({
  schedule: `${day}[${periods.join(',')}]`, day, periods, building: ref(buildingId), room, spaceName: null, roomCode: null
});

// 화면 설계 그림과 같은 예시 (공학수학1). 목업 시각이 수요일 10:32라 02 분반이 '진행 중'으로 보인다.
const HAND = {
  공학수학1: [
    ['01', '김OO', [meet('월', [1], '19', '101'), meet('수', [1], '19', '101')]],
    ['02', '이OO', [meet('수', [2, 3], '19', '102'), meet('금', [5, 6], '15', '208')]],
    ['03', '박OO', [meet('수', [5, 6], '4', '201')]],
    ['04', '최OO', [meet('화', [2, 3], '14', '305'), meet('목', [2, 3], '14', '305')]],
    ['05', '정OO', [meet('화', [7, 8], '3', '110'), meet('목', [7, 8], '3', '110')]],
    ['06', '강OO', [meet('월', [10, 11, 12], '15', '104')]]
  ]
};

// [정식 이름, 줄임말들, 개설 학과, 분반 수]
const CATALOG = [
  ['창의공학기초설계', ['창공기설'], '공과대학', 8],
  ['공학수학1', ['공수1'], '공과대학', 6],
  ['공학수학2', ['공수2'], '공과대학', 4],
  ['대학수학1', ['대수1'], '자연과학대학', 8],
  ['대학수학2', ['대수2'], '자연과학대학', 5],
  ['경제수학', [], '경제학부', 2],
  ['금융수학', [], '경영학부', 1],
  ['이산수학', [], '컴퓨터과학부', 3],
  ['수학의 이해', [], '교양', 2],
  ['일반물리학1', ['일물1'], '자연과학대학', 6],
  ['일반화학1', ['일화1'], '자연과학대학', 5],
  ['컴퓨터과학개론', ['컴과개'], '컴퓨터과학부', 3],
  ['자료구조', [], '컴퓨터과학부', 3],
  ['대학영어', [], '교양', 12],
  ['글쓰기', [], '교양', 10],
  ['도시공학개론', ['도공개'], '도시과학대학', 2],
  ['건축설계1', [], '건축학부', 3],
  ['경영학원론', ['경원'], '경영학부', 4],
  ['법학개론', [], '법학부', 2],
  ['서양음악사', [], '음악학과', 1]
];

const PROFS = ['김', '이', '박', '최', '정', '강', '조', '윤', '장', '임'];
const ROOMS_IN = ['19', '15', '14', '4', '3', '1', '5', '8', '20', '25', '33', '39', '11', '37'];
const PAIRS = [['월', '수'], ['화', '목'], ['수', '금'], ['월'], ['화'], ['목'], ['금'], ['수']];

// 이름으로 정해지는 의사 난수 (매번 같은 결과)
function seeded(text) {
  let h = 2166136261;
  for (const ch of text) h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
  return () => ((h = Math.imul(h ^ (h >>> 15), 2246822507) >>> 0) / 4294967296);
}

function makeSections(name, dept, count) {
  const hand = HAND[name];
  const rnd = seeded(name);
  const rows = hand ?? Array.from({ length: count }, (_, i) => {
    const days = PAIRS[Math.floor(rnd() * PAIRS.length)];
    const start = 1 + Math.floor(rnd() * 8);
    const len = days.length > 1 ? 2 : 3;
    const periods = Array.from({ length: len }, (_, k) => start + k);
    const b = ROOMS_IN[Math.floor(rnd() * ROOMS_IN.length)];
    const room = String(100 * (1 + Math.floor(rnd() * 5)) + 1 + Math.floor(rnd() * 12));
    return [String(i + 1).padStart(2, '0'), PROFS[Math.floor(rnd() * PROFS.length)] + 'OO', days.map((d) => meet(d, periods, b, room))];
  });
  return rows.map(([section, professor, meetings]) => ({
    subjectNo: String(30000 + (Math.abs(name.charCodeAt(0) * 7) % 9000)), section, subjectName: name,
    department: dept, professor, meetings
  }));
}

export const MOCK_COURSES = CATALOG.map(([name, aliases, dept, count]) => ({
  name, aliases, departments: [dept], sections: makeSections(name, dept, count)
}));
