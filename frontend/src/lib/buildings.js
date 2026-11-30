// 건물 목록과 안내도 색 분류
import { CAMPUS } from './campus-data.js';

// 주요 시설만 따로 표시하고 나머지 번호 건물은 강의·연구동.
const FACILITY = new Set(['7', '12', '21', '27', '29']); // 본관, 학생회관, 중앙도서관, 대강당, 박물관

export const CATEGORIES = {
  fac: { cls: 'fac', label: '주요 시설' },
  aca: { cls: 'aca', label: '강의·연구동' }
};

export const catOf = (id) => (FACILITY.has(id) ? CATEGORIES.fac : CATEGORIES.aca);

const shortName = (name) => name.replace(/\s*\(.*\)\s*/, '');
// 괄호 안에 '舊'가 있을 때만 옛 이름 (음악관(신관)의 '신관'은 옛 이름이 아님)
const oldName = (name) => {
  const m = name.match(/\(\s*舊\s*(.*)\)/);
  return m ? m[1].trim() : null;
};

/** 번호가 있는 건물 (WISE 건물 번호와 연결된 것) */
export const BUILDINGS = CAMPUS.buildings
  .filter(([id]) => id)
  .map(([id, name, ring]) => ({ id, name, short: shortName(name), oldName: oldName(name), cat: catOf(id), ring }));

export const BUILDING_BY_ID = new Map(BUILDINGS.map((b) => [b.id, b]));

/** 오른쪽 건물 목록: 번호순 */
export const DIRECTORY = [...BUILDINGS].sort((a, b) => Number(a.id) - Number(b.id));
