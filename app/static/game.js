'use strict';
/* Kingdom Survivors — frontend tĩnh, API cùng origin /api */
const $ = (id) => document.getElementById(id);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const rand = (a, b) => a + Math.random() * (b - a);
const dist2 = (ax, ay, bx, by) => { const dx = ax - bx, dy = ay - by; return dx * dx + dy * dy; };
function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function fmtNum(n) { return Number(n || 0).toLocaleString('vi-VN'); }
function fmtTime(sec) {
  sec = Math.max(0, Math.floor(sec || 0));
  return String(Math.floor(sec / 60)).padStart(2, '0') + ':' + String(sec % 60).padStart(2, '0');
}
function fmtDate(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  return isNaN(d) ? '' : d.toLocaleString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}
function toast(msg, kind) {
  const t = document.createElement('div');
  t.className = 'toast' + (kind ? ' ' + kind : '');
  t.textContent = msg;
  $('toastWrap').appendChild(t);
  setTimeout(() => t.remove(), kind === 'error' ? 6000 : 3800);
}

/* ---------------- API ---------------- */
const TOKEN_KEY = 'ks_token';
let token = localStorage.getItem(TOKEN_KEY) || null;
let currentUser = null;
const DEFAULT_CONFIG = { difficulty: 'normal', monster_hp: 1, monster_damage: 1, gold_reward: 1, xp_reward: 1, tower_cost: 50, boss_every: 5 };
let gameConfig = { ...DEFAULT_CONFIG };

/* ---- Catalog mở rộng (fallback khi chưa tải /api/maps; server là nguồn chính) ---- */
const FALLBACK_DIFFICULTIES = [
  { id: 'easy', name: 'Dễ', monster_hp: 0.75, monster_damage: 0.7, reward_multiplier: 0.8 },
  { id: 'normal', name: 'Thường', monster_hp: 1, monster_damage: 1, reward_multiplier: 1 },
  { id: 'hard', name: 'Khó', monster_hp: 1.45, monster_damage: 1.35, reward_multiplier: 1.5 },
  { id: 'nightmare', name: 'Ác mộng', monster_hp: 2.1, monster_damage: 1.8, reward_multiplier: 2.2 },
  { id: 'hell', name: 'Địa ngục', monster_hp: 3, monster_damage: 2.4, reward_multiplier: 3.2 },
];
const FALLBACK_MAPS = [
  { id: 'royal_meadow', name: 'Đồng Cỏ Hoàng Gia', boss_name: 'Chúa Tể Goblin', recommended_level: 1, unlock_level: 1, unlock_best_wave: 0, unlocked: true,
    theme: { bg: '#38592a', bg2: '#27431f', accent: '#8fce6a', path: 'rgba(190,160,105,.20)', decor: '#2e5a26', monster_tint: null },
    monsters: { goblin: 'Goblin đồng cỏ', orc: 'Orc lực lưỡng', spitter: 'Pháp sư độc' },
    zones: ['Bãi cỏ phía tây', 'Rừng thưa giữa đồng', 'Đồi vua Goblin'] },
  { id: 'poison_forest', name: 'Rừng Độc', boss_name: 'Nữ Hoàng Nhện Độc', recommended_level: 3, unlock_level: 2, unlock_best_wave: 5, unlocked: false,
    theme: { bg: '#1f4034', bg2: '#122a22', accent: '#58b368', path: 'rgba(120,160,110,.16)', decor: '#173327', monster_tint: '#58b368' },
    monsters: { goblin: 'Goblin đầm lầy', orc: 'Orc rêu độc', spitter: 'Mụ phù thủy độc' },
    zones: ['Lối mòn sương độc', 'Đầm lầy tử khí', 'Hang nhện chúa'] },
  { id: 'golden_desert', name: 'Sa Mạc Cát Vàng', boss_name: 'Vua Bọ Cạp Cát Vàng', recommended_level: 5, unlock_level: 4, unlock_best_wave: 8, unlocked: false,
    theme: { bg: '#8a6a35', bg2: '#5f4722', accent: '#e8b93e', path: 'rgba(240,210,140,.22)', decor: '#6e5527', monster_tint: '#d9a441' },
    monsters: { goblin: 'Cướp cát', orc: 'Orc sa mạc', spitter: 'Thầy cúng cát' },
    zones: ['Cồn cát đầu tiên', 'Ốc đảo ma', 'Kim tự tháp đổ nát'] },
  { id: 'eternal_frost', name: 'Băng Giá Vĩnh Cửu', boss_name: 'Cự Nhân Băng Vĩnh Cửu', recommended_level: 7, unlock_level: 6, unlock_best_wave: 10, unlocked: false,
    theme: { bg: '#33566b', bg2: '#1e3647', accent: '#4fc3e8', path: 'rgba(190,225,245,.20)', decor: '#27495e', monster_tint: '#7fc7e8' },
    monsters: { goblin: 'Goblin tuyết', orc: 'Orc băng giá', spitter: 'Pháp sư băng' },
    zones: ['Cánh đồng tuyết', 'Hồ băng nứt', 'Ngai băng của cự nhân'] },
  { id: 'hell_volcano', name: 'Núi Lửa Địa Ngục', boss_name: 'Rồng Lửa Địa Ngục', recommended_level: 10, unlock_level: 8, unlock_best_wave: 12, unlocked: false,
    theme: { bg: '#4a2320', bg2: '#2b1210', accent: '#e8762d', path: 'rgba(232,118,45,.18)', decor: '#381a16', monster_tint: '#e8762d' },
    monsters: { goblin: 'Quỷ lửa nhỏ', orc: 'Orc dung nham', spitter: 'Pháp sư lửa' },
    zones: ['Sườn núi tro tàn', 'Sông dung nham', 'Miệng núi lửa'] },
];
let mapsCatalog = FALLBACK_MAPS;
let difficultiesCatalog = FALLBACK_DIFFICULTIES;
const WEAPON_INFO = {
  sword: { name: 'Kiếm', desc: 'chém vòng cung cận chiến, trúng nhiều quái, +máu' },
  bow: { name: 'Cung', desc: 'bắn xa, tốc độ nhanh, chí mạng cao' },
  staff: { name: 'Gậy phép', desc: 'cầu phép chậm, sát thương lớn, nổ lan' },
};
/* Lớp nhân vật: Đấu sĩ=Kiếm, Cung thủ=Cung, Pháp sư=Gậy phép.
   Server là nguồn chính (profile.character), đây là fallback cho khách. */
const CLASS_INFO = {
  fighter: { id: 'fighter', name: 'Đấu sĩ', weapon_type: 'sword', icon: '⚔',
    description: 'Cận chiến trâu bò: máu và giáp cao nhất, kiếm chém vòng cung trúng nhiều quái.',
    playstyle: 'Lao vào giữa bầy quái, chém vòng cung, dùng khiên và địa chấn mở đường.',
    base_stats: { damage: 30, armor: 14, range: 108, magic: 5, hp: 225, speed: 205, crit: 5 } },
  archer: { id: 'archer', name: 'Cung thủ', weapon_type: 'bow', icon: '🏹',
    description: 'Bắn xa nhất, chạy nhanh nhất, chí mạng cao; máu và giáp thấp.',
    playstyle: 'Giữ khoảng cách, thả diều quái, mưa tên và tên xuyên tâm dọn đội hình.',
    base_stats: { damage: 20, armor: 6, range: 385, magic: 8, hp: 148, speed: 246, crit: 13 } },
  mage: { id: 'mage', name: 'Pháp sư', weapon_type: 'staff', icon: '🔮',
    description: 'Sức mạnh phép thuật cao nhất, cầu phép nổ lan; máu thấp nhất, chạy chậm.',
    playstyle: 'Đứng tuyến sau ném phép diện rộng, đóng băng và dịch chuyển thoát vây.',
    base_stats: { damage: 12, armor: 5, range: 345, magic: 34, hp: 128, speed: 196, crit: 6 } },
};
const CLASS_SKILL_FALLBACK = {
  fighter: [
    ['fighter_spin','Xoáy Kiếm',5,'active',8,'🌀'],['fighter_iron','Thân Thể Thép',10,'passive',0,'🛡'],
    ['fighter_dash','Khiên Xung Phong',15,'active',10,'💨'],['fighter_lifesteal','Huyết Kiếm',20,'passive',0,'🩸'],
    ['fighter_quake','Địa Chấn',25,'active',14,'🌋'],['fighter_rage','Cuồng Nộ',30,'passive',0,'🔥'],
    ['fighter_warcry','Tiếng Gầm Chiến Trận',35,'active',18,'📣'],['fighter_thorns','Giáp Gai',40,'passive',0,'🌵'],
    ['fighter_skyblade','Thiên Kiếm Giáng Thế',45,'active',16,'☄'],['fighter_undying','Bất Tử Chiến Binh',50,'passive',0,'♾'],
    ['fighter_execute','Trảm Quyết',55,'active',12,'🗡'],['fighter_godform','Hóa Thần Chiến Binh',60,'ultimate',45,'👑'],
  ],
  archer: [
    ['archer_rain','Mưa Tên',5,'active',10,'🌧'],['archer_eagle','Mắt Ưng',10,'passive',0,'🦅'],
    ['archer_dash','Lướt Gió',15,'active',7,'🍃'],['archer_swift','Thân Pháp Nhẹ Nhàng',20,'passive',0,'🪶'],
    ['archer_pierce','Tên Xuyên Tâm',25,'active',9,'🎯'],['archer_trap','Bẫy Băng Giá',30,'active',13,'❄'],
    ['archer_deadly','Sát Thủ Thầm Lặng',35,'passive',0,'🌑'],['archer_clone','Ảnh Phân Thân',40,'active',18,'👥'],
    ['archer_hunter','Thợ Săn Boss',45,'passive',0,'🐉'],['archer_explosive','Tên Bộc Phá',50,'active',12,'💥'],
    ['archer_phoenix','Phượng Hoàng Tái Sinh',55,'passive',0,'🔥'],['archer_storm','Bão Tên Hoàng Gia',60,'ultimate',40,'👑'],
  ],
  mage: [
    ['mage_meteor','Thiên Thạch',5,'active',11,'☄'],['mage_mind','Trí Tuệ Ma Thuật',10,'passive',0,'📖'],
    ['mage_freeze','Băng Phong',15,'active',13,'🧊'],['mage_shield','Khiên Phép',20,'passive',0,'🔷'],
    ['mage_teleport','Dịch Chuyển',25,'active',8,'✨'],['mage_mastery','Bậc Thầy Nguyên Tố',30,'passive',0,'🌈'],
    ['mage_blackhole','Hố Đen',35,'active',18,'🕳'],['mage_cooldown','Dòng Chảy Ma Lực',40,'passive',0,'⏳'],
    ['mage_storm','Bão Ma Thuật',45,'active',16,'🌪'],['mage_archmage','Đại Pháp Sư',50,'passive',0,'🧙'],
    ['mage_timestop','Ngưng Đọng Thời Gian',55,'active',24,'⌛'],['mage_apocalypse','Tận Thế Ma Thuật',60,'ultimate',45,'🌌'],
  ],
};
const STAT_LABELS = { damage: 'Sát thương', armor: 'Giáp', range: 'Tầm đánh', magic: 'Phép thuật', hp: 'Máu', speed: 'Tốc độ' };
function characterData() {
  return (currentUser && currentUser.profile && currentUser.profile.character) || null;
}
function currentClassId() {
  const ch = characterData();
  if (currentUser) return (ch && ch.class) || null;
  return selection.guestClass || 'archer';
}
function currentFinalStats() {
  const ch = characterData();
  if (currentUser && ch && ch.final_stats) return ch.final_stats;
  const cls = CLASS_INFO[currentClassId()] || CLASS_INFO.archer;
  const b = cls.base_stats;
  return { ...b, aoe_pct: 0, gold_pct: 0,
    armor_reduction_pct: Math.round(b.armor / (b.armor + 100) * 1000) / 10 };
}
function classSkills() {
  const ch = characterData();
  if (currentUser && ch && Array.isArray(ch.skills) && ch.skills.length) return ch.skills;
  const cid = currentClassId() || 'archer';
  return (CLASS_SKILL_FALLBACK[cid] || []).map(([id, name, unlock_level, type, cooldown, icon]) =>
    ({ id, name, unlock_level, type, cooldown, icon, description: '', unlocked: false }));
}
function skillLoadout() {
  const ch = characterData();
  if (!currentUser || !ch) return [];
  return Array.isArray(ch.skill_loadout) ? ch.skill_loadout.slice(0, 4) : [];
}
const SKIN_VISUALS = {
  skin_default: { body: '#3b78d6', cape: '#2c5aa0', accent: '#e8b93e', ornament: 'plume', effect: null },
  skin_royal: { body: '#7c3aed', cape: '#5b21b6', accent: '#ffd94d', ornament: 'crown', effect: 'effect_rainbow' },
  skin_shadow: { body: '#3b3f4a', cape: '#171a21', accent: '#a78bfa', ornament: 'horns', effect: 'effect_void' },
  skin_frost: { body: '#4fc3e8', cape: '#2b7ea8', accent: '#dff6ff', ornament: 'halo', effect: 'effect_ice' },
  skin_ember: { body: '#e8762d', cape: '#9a3b12', accent: '#ffd94d', ornament: 'wings', effect: 'effect_fire' },
  skin_sakura: { body: '#ec7fb0', cape: '#c24d84', accent: '#ffe3f0', ornament: 'halo', effect: 'effect_rainbow' },
  skin_void: { body: '#5b21b6', cape: '#1e1033', accent: '#c084fc', ornament: 'aura', effect: 'effect_void' },
  skin_dragon: { body: '#b91c1c', cape: '#450a0a', accent: '#fbbf24', ornament: 'dragon', effect: 'effect_fire' },
};
const EFFECT_VISUALS = {
  effect_fire: { name: 'Lửa', color: '#e8762d', trail: '#fbbf24', shape: 'flame' },
  effect_ice: { name: 'Băng', color: '#4fc3e8', trail: '#dff6ff', shape: 'shard' },
  effect_lightning: { name: 'Sét', color: '#facc15', trail: '#a5d8ff', shape: 'bolt' },
  effect_poison: { name: 'Độc', color: '#58b368', trail: '#7ee08a', shape: 'bubble' },
  effect_void: { name: 'Hư không', color: '#a855f7', trail: '#e9d5ff', shape: 'orb' },
  effect_rainbow: { name: 'Cầu vồng', color: '#ec4899', trail: '#facc15', shape: 'rainbow' },
};
const RARITY_LABELS = { common: 'Xanh lá', rare: 'Xanh lam', epic: 'Tím', legendary: 'Vàng' };
const RARITY_COLORS = { common: '#4ade80', rare: '#38bdf8', epic: '#c084fc', legendary: '#fbbf24' };

/* Lựa chọn trước ván, nhớ trong localStorage */
const selection = (() => {
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem('ks_selection') || '{}'); } catch (e) { saved = {}; }
  return {
    mode: ['hunt', 'tower'].includes(saved.mode) ? saved.mode : 'defense',
    mapId: saved.mapId || 'royal_meadow',
    difficulty: saved.difficulty || 'normal',
    guestClass: ['fighter', 'archer', 'mage'].includes(saved.guestClass) ? saved.guestClass
      : ({ sword: 'fighter', bow: 'archer', staff: 'mage' }[saved.guestWeapon] || 'archer'),
  };
})();
function saveSelection() { localStorage.setItem('ks_selection', JSON.stringify(selection)); }
function selectedMap() { return mapsCatalog.find((m) => m.id === selection.mapId) || mapsCatalog[0]; }
function selectedDifficulty() {
  return difficultiesCatalog.find((d) => d.id === selection.difficulty) || difficultiesCatalog[1];
}
function currentWeaponType() {
  const save = (currentUser && currentUser.profile && currentUser.profile.save_data) || {};
  if (currentUser && save.weapon_type) return save.weapon_type;
  const cls = CLASS_INFO[currentClassId()];
  return cls ? cls.weapon_type : 'bow';
}
async function loadMaps() {
  try {
    const data = await api('/api/maps');
    if (data && Array.isArray(data.maps) && data.maps.length) mapsCatalog = data.maps;
    if (data && Array.isArray(data.difficulties) && data.difficulties.length) difficultiesCatalog = data.difficulties;
  } catch (e) { /* giữ fallback, khách vẫn chơi được */ }
  if (!mapsCatalog.some((m) => m.id === selection.mapId)) selection.mapId = mapsCatalog[0].id;
  renderSelection();
}
function renderSelection() {
  const modeTabs = $('modeTabs');
  if (!modeTabs) return;
  modeTabs.querySelectorAll('[data-mode]').forEach((b) =>
    b.classList.toggle('active', b.dataset.mode === selection.mode));
  $('difficultyTabs').innerHTML = difficultiesCatalog.map((d) =>
    '<button class="seg-btn' + (d.id === selection.difficulty ? ' active' : '') + '" data-difficulty="' +
    esc(d.id) + '" title="Thưởng x' + d.reward_multiplier + '">' + esc(d.name) + ' x' + d.reward_multiplier + '</button>').join('');
  $('difficultyTabs').querySelectorAll('[data-difficulty]').forEach((b) => {
    b.onclick = () => { selection.difficulty = b.dataset.difficulty; saveSelection(); renderSelection(); };
  });
  $('guestClassGroup').classList.toggle('hidden', !!currentUser);
  $('guestClassTabs').querySelectorAll('[data-class]').forEach((b) =>
    b.classList.toggle('active', b.dataset.class === selection.guestClass));
  const wt = currentWeaponType();
  const cid = currentClassId();
  const cls = cid ? CLASS_INFO[cid] : null;
  const ch = characterData();
  const fs = currentFinalStats();
  $('weaponInfo').textContent = cls
    ? cls.icon + ' ' + cls.name + (currentUser && ch ? ' cấp ' + ch.level + (ch.is_max_level ? ' MAX' : '') : '') +
      ' — ' + WEAPON_INFO[wt].name + ' · Dame ' + Math.round(fs.damage) + ' · Giáp ' + Math.round(fs.armor) +
      ' · Tầm ' + Math.round(fs.range) + ' · Phép ' + Math.round(fs.magic) +
      ' · Máu ' + Math.round(fs.hp) + ' · Tốc ' + Math.round(fs.speed)
    : 'Chưa chọn lớp nhân vật — bấm Bắt đầu để chọn Đấu sĩ / Cung thủ / Pháp sư';
  $('mapCards').innerHTML = mapsCatalog.map((m) => {
    const locked = currentUser && !m.unlocked;
    const progress = m.progress || {};
    const theme = m.theme || {};
    return '<button class="map-card' + (m.id === selection.mapId ? ' selected' : '') + '" data-map="' + esc(m.id) + '"' +
      (locked ? ' disabled' : '') + ' style="background:linear-gradient(160deg,' + esc(theme.bg || '#38592a') + ',' +
      esc(theme.bg2 || '#27431f') + ')">' +
      '<span class="map-name">' + esc(m.name) + '</span>' +
      '<span class="map-boss">Boss: ' + esc(m.boss_name) + '</span>' +
      (locked
        ? '<span class="map-lock">Khóa — cần cấp ' + m.unlock_level + ' hoặc wave kỷ lục ' + m.unlock_best_wave + '</span>'
        : '<span class="map-meta">Khuyến nghị cấp ' + m.recommended_level +
          (progress.cleared ? ' · Đã phá đảo ✓' : '') +
          (progress.hunt_best_zone ? ' · Săn boss: khu ' + progress.hunt_best_zone + '/3' : '') +
          (progress.defense_best_wave ? ' · Thủ thành: wave ' + progress.defense_best_wave : '') + '</span>') +
      '</button>';
  }).join('');
  $('mapCards').querySelectorAll('[data-map]').forEach((b) => {
    b.onclick = () => { selection.mapId = b.dataset.map; saveSelection(); renderSelection(); };
  });
  const map = selectedMap(), diff = selectedDifficulty();
  $('selectionNote').textContent = currentUser
    ? (selection.mode === 'hunt'
        ? 'Săn Boss tại ' + map.name + ' (' + diff.name + '): qua 3 khu vực — ' + (map.zones || []).join(' → ') +
          '. Hạ boss từng khu để nhặt đồ rơi và mở cổng; boss cuối là ' + map.boss_name + '.'
        : selection.mode === 'tower'
          ? 'Tháp vô tận tại ' + map.name + ': leo tầng càng cao quái càng mạnh, mỗi 5 tầng có boss. ' +
            'Chết hoặc bấm Rút lui để nộp kết quả nhận thưởng theo tầng.'
          : 'Thủ thành tại ' + map.name + ' (' + diff.name + ', thưởng x' + diff.reward_multiplier +
            '): bảo vệ lâu đài qua 10 wave, boss ' + map.boss_name + ' xuất hiện định kỳ.')
    : 'Khách chọn được cả 3 lớp nhân vật và chơi thử mọi bản đồ, nhưng điểm/đồ rơi không được lưu và chưa có kỹ năng lớp. Đăng nhập để lên cấp (tối đa 60), cộng điểm chỉ số, mở kỹ năng mỗi 5 cấp và trang bị/đập đồ thật.';
  $('startTitle').textContent = selection.mode === 'hunt'
    ? 'Săn boss tại ' + map.name + '?'
    : selection.mode === 'tower' ? 'Leo Tháp vô tận?' : 'Sẵn sàng bảo vệ vương quốc?';
  $('startDesc').textContent = selection.mode === 'hunt'
    ? 'Tiến qua 3 khu vực của ' + map.name + ': diệt quái để gọi boss khu vực, hạ boss nhặt đồ rơi, qua cổng tới khu tiếp theo và tiêu diệt ' + map.boss_name + ' ở khu cuối.'
    : selection.mode === 'tower'
      ? 'Leo từng tầng tháp tại ' + map.name + ': quái mạnh dần theo tầng, boss ở tầng 5/10/15… Nhặt XP lên cấp chọn kỹ năng, pet đi theo hỗ trợ. Rút lui bất cứ lúc nào để nhận thưởng.'
      : 'Điều khiển hiệp sĩ quanh lâu đài tại ' + map.name + ', vũ khí tự tấn công quái gần nhất. Nhặt XP lên cấp chọn kỹ năng, dùng vàng xây tháp, sống sót tới wave 10.';
  if (typeof G !== 'undefined' && G.state === 'menu' && typeof resetRun === 'function') resetRun();
}

function apiErrorMessage(data, status) {
  const d = data && data.detail;
  if (typeof d === 'string' && d) return d;
  if (Array.isArray(d) && d.length) {
    return d.map((e) => (e && (e.msg || e.message)) || JSON.stringify(e)).join('; ');
  }
  if (d && typeof d === 'object') return d.message || d.msg || JSON.stringify(d);
  if (data && typeof data.message === 'string') return data.message;
  return 'Lỗi máy chủ (HTTP ' + status + '). Vui lòng thử lại.';
}
async function api(path, opts = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = 'Bearer ' + token;
  let res;
  try {
    res = await fetch(path, {
      method: opts.method || 'GET',
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    });
  } catch (e) {
    throw new Error('Không kết nối được tới máy chủ. Kiểm tra mạng rồi thử lại.');
  }
  let data = null;
  const text = await res.text();
  if (text) { try { data = JSON.parse(text); } catch (e) { data = null; } }
  if (!res.ok) {
    if (res.status === 401 && token && !opts.keepSession) {
      token = null; localStorage.removeItem(TOKEN_KEY); currentUser = null; renderAuthArea();
    }
    throw new Error(apiErrorMessage(data, res.status));
  }
  return data;
}
async function loadConfig() {
  try {
    const data = await api('/api/config');
    if (data && data.config) gameConfig = { ...DEFAULT_CONFIG, ...data.config };
  } catch (e) { /* giữ mặc định, game vẫn chơi được */ }
  $('bossEveryHint').textContent = gameConfig.boss_every || 5;
  $('startMeta').textContent = 'Giá tháp: ' + fmtNum(gameConfig.tower_cost) + ' vàng · Boss thủ thành mỗi ' +
    (gameConfig.boss_every || 5) + ' wave. Chọn chế độ/bản đồ/độ khó ở khung phía trên. Đăng nhập để lưu điểm, đồ rơi và nhận thưởng.';
  return gameConfig;
}
function difficultyLabel(d) {
  return { easy: 'dễ', normal: 'thường', hard: 'khó', nightmare: 'ác mộng', hell: 'địa ngục' }[String(d || 'normal').toLowerCase()] || String(d);
}
async function loadAnnouncements() {
  try {
    const data = await api('/api/announcements');
    const list = (data && data.announcements) || [];
    const box = $('announcements');
    if (!list.length) { box.classList.add('hidden'); box.innerHTML = ''; return; }
    box.innerHTML = list.map((a) =>
      '<div class="announcement"><span class="ann-date">' + esc(fmtDate(a.created_at)) + '</span>' +
      '<strong>' + esc(a.title) + '</strong><div>' + esc(a.body) + '</div></div>').join('');
    box.classList.remove('hidden');
  } catch (e) { /* thông báo không chặn game */ }
}

/* ---------------- Auth ---------------- */
let authMode = 'login';
function setAuthMode(mode) {
  authMode = mode;
  $('tabLogin').classList.toggle('active', mode === 'login');
  $('tabRegister').classList.toggle('active', mode === 'register');
  $('fieldUsername').classList.toggle('hidden', mode === 'login');
  $('fieldDisplayName').classList.toggle('hidden', mode === 'login');
  $('authTitle').textContent = mode === 'login' ? 'Đăng nhập' : 'Đăng ký tài khoản';
  $('authSubmit').textContent = mode === 'login' ? 'Đăng nhập' : 'Đăng ký';
  $('authPassword').autocomplete = mode === 'login' ? 'current-password' : 'new-password';
  $('authError').classList.add('hidden');
}
function openAuth(mode) { setAuthMode(mode || 'login'); $('authModal').classList.remove('hidden'); $('authEmail').focus(); }
function closeAuth() { $('authModal').classList.add('hidden'); }

function avatarInitial(user) {
  const name = (user && (user.display_name || user.username)) || '?';
  return esc(name.trim().charAt(0).toUpperCase() || '?');
}
function renderAuthArea() {
  const area = $('authArea');
  $('navAdmin').classList.toggle('hidden', !(currentUser && currentUser.role === 'admin'));
  if (!currentUser) {
    area.innerHTML = '<button class="btn btn-ghost btn-sm" id="btnOpenLogin">Đăng nhập</button>' +
      '<button class="btn btn-primary btn-sm" id="btnOpenRegister">Đăng ký</button>';
    $('btnOpenLogin').onclick = () => openAuth('login');
    $('btnOpenRegister').onclick = () => openAuth('register');
    $('accountSummary').textContent = 'Bạn đang chơi với tư cách khách — điểm sẽ không được lưu.';
    renderSelection();
    return;
  }
  const p = currentUser.profile || {};
  area.innerHTML =
    '<span class="user-chip"><span class="avatar-dot" style="background:' + esc(currentUser.avatar_color || '#e8b93e') + '">' +
    avatarInitial(currentUser) + '</span><span>' + esc(currentUser.display_name || currentUser.username) + '</span>' +
     '<span class="gem-text" title="Kim cương">◆ ' + fmtNum(p.gems || 0) + '</span>' +
    '<span class="stone-text" title="Đá cường hóa">⛏ ' + fmtNum(p.enhancement_stones || 0) + '</span>' +
    (currentUser.role === 'admin' ? '<span class="role-badge">Admin</span>' : '') +
    (currentUser.is_demo ? '<span class="role-badge demo">Demo</span>' : '') + '</span>' +
    '<button class="btn btn-ghost btn-sm" id="btnLogout">Đăng xuất</button>';
  $('btnLogout').onclick = () => {
    token = null; currentUser = null; localStorage.removeItem(TOKEN_KEY);
    renderAuthArea(); toast('Đã đăng xuất.'); switchView('play');
  };
  const ch = p.character || {};
  const cls = ch.class ? CLASS_INFO[ch.class] : null;
  $('accountSummary').innerHTML =
    (cls ? cls.icon + ' <strong>' + cls.name + '</strong> · ' : '<strong>Chưa chọn lớp</strong> · ') +
    'Cấp <strong>' + fmtNum(p.level || 1) + (ch.is_max_level ? ' MAX' : '/60') + '</strong>' +
    (ch.stat_points_available ? ' · <span class="xp-text">Còn ' + fmtNum(ch.stat_points_available) + ' điểm chỉ số</span>' : '') +
    ' · Vàng <span class="gold-text">' +
    fmtNum(p.bank_gold || 0) + '</span> · Kim cương <span class="gem-text">◆ ' + fmtNum(p.gems || 0) +
    '</span> · Đá <span class="stone-text">⛏ ' + fmtNum(p.enhancement_stones || 0) + '</span>' +
    ' · Kỷ lục <strong>' + fmtNum(p.best_score || 0) + '</strong> điểm (wave ' +
    fmtNum(p.best_wave || 0) + ').';
  renderSelection();
  maybeShowClassModal();
}
async function refreshMe() {
  if (!token) { currentUser = null; renderAuthArea(); return null; }
  try {
    currentUser = await api('/api/auth/me');
  } catch (e) {
    currentUser = null;
  }
  renderAuthArea();
  return currentUser;
}
async function handleAuthSubmit(ev) {
  ev.preventDefault();
  const email = $('authEmail').value.trim();
  const password = $('authPassword').value;
  const errBox = $('authError');
  errBox.classList.add('hidden');
  if (!email || !password) {
    errBox.textContent = 'Vui lòng nhập email và mật khẩu.'; errBox.classList.remove('hidden'); return;
  }
  const btn = $('authSubmit');
  btn.disabled = true; btn.textContent = 'Đang xử lý…';
  try {
    let data;
    if (authMode === 'register') {
      const username = $('authUsername').value.trim();
      const displayName = $('authDisplayName').value.trim() || username;
      if (!username) throw new Error('Vui lòng nhập tên đăng nhập.');
      data = await api('/api/auth/register', { method: 'POST', body: { email, username, display_name: displayName, password } });
      if (!data || !data.access_token) {
        data = await api('/api/auth/login', { method: 'POST', body: { email, password } });
      }
    } else {
      data = await api('/api/auth/login', { method: 'POST', body: { email, password } });
    }
    token = data.access_token;
    localStorage.setItem(TOKEN_KEY, token);
    currentUser = data.user || null;
    if (!currentUser) await refreshMe(); else renderAuthArea();
    closeAuth();
    toast('Xin chào, ' + ((currentUser && (currentUser.display_name || currentUser.username)) || 'hiệp sĩ') + '!', 'success');
    if (currentUser && currentUser.role === 'admin') toast('Tài khoản của bạn có quyền admin.');
  } catch (e) {
    errBox.textContent = e.message; errBox.classList.remove('hidden');
  } finally {
    btn.disabled = false;
    btn.textContent = authMode === 'login' ? 'Đăng nhập' : 'Đăng ký';
  }
}

/* ---------------- Điều hướng tab ---------------- */
let currentView = 'play';
function switchView(view) {
  currentView = view;
  document.querySelectorAll('.nav-btn').forEach((b) => b.classList.toggle('active', b.dataset.view === view));
  document.querySelectorAll('.view').forEach((s) => s.classList.toggle('active', s.id === 'view-' + view));
  if (view !== 'guild') stopGuildChatPolling();
  if (view !== 'events') stopEventsPolling();
  if (view === 'profile') loadProfileView();
  else if (view === 'character') loadCharacterView();
  else if (view === 'companions') loadCompanionsView();
  else if (view === 'arena') loadArenaView();
  else if (view === 'guild') loadGuildView();
  else if (view === 'events') loadEventsView();
  else if (view === 'leaderboard') loadLeaderboard();
  else if (view === 'shop') loadShopView();
  else if (view === 'market') loadMarketView();
  else if (view === 'wallet') loadWalletView();
  else if (view === 'quests') loadQuestsView();
  else if (view === 'admin') loadAdminView();
}
function loginPromptHtml(text) {
  return '<div class="panel login-prompt"><h2>Cần đăng nhập</h2><p class="muted">' + esc(text) + '</p>' +
    '<div class="btn-row center" style="margin-top:1rem"><button class="btn btn-primary" data-open-auth="login">Đăng nhập</button>' +
    '<button class="btn" data-open-auth="register">Đăng ký</button></div></div>';
}
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-open-auth]');
  if (b) openAuth(b.dataset.openAuth);
});

/* ---------------- Hồ sơ ---------------- */
function achievementLabel(a) {
  if (typeof a === 'string') return a;
  if (a && typeof a === 'object') return a.name || a.title || a.id || 'Thành tựu';
  return 'Thành tựu';
}
async function loadProfileView() {
  const box = $('profileContent');
  if (!currentUser) { box.innerHTML = loginPromptHtml('Đăng nhập để xem hồ sơ, thành tựu và lịch sử các ván đấu.'); return; }
  box.innerHTML = '<p class="muted">Đang tải hồ sơ…</p>';
  let history = [];
  try {
    const data = await api('/api/profile/history?limit=20');
    history = (data && data.runs) || [];
  } catch (e) { toast(e.message, 'error'); }
  const u = currentUser, p = u.profile || {}, save = p.save_data || {};
  const upgrades = save.upgrades || {};
  const achievements = save.achievements || [];
  const stat = (num, name) => '<div class="stat-box"><span class="stat-num">' + esc(num) + '</span><span class="stat-name">' + esc(name) + '</span></div>';
  box.innerHTML =
    '<div class="panel"><div class="profile-head">' +
    '<span class="avatar-dot" style="background:' + esc(u.avatar_color || '#e8b93e') + '">' + avatarInitial(u) + '</span>' +
    '<div><h2>' + esc(u.display_name || u.username) + '</h2>' +
    '<p class="muted small">@' + esc(u.username) + ' · ' + esc(u.email) + ' · Tham gia ' + esc(fmtDate(u.created_at)) +
    (u.role === 'admin' ? ' · <span class="badge gold">Admin</span>' : '') +
    (u.is_banned ? ' · <span class="badge bad">Đã khóa</span>' : '') + '</p></div></div>' +
    '<div class="stat-grid">' +
    stat(fmtNum(p.level || 1), 'Cấp tài khoản') + stat(fmtNum(p.xp || 0), 'XP tài khoản') +
    stat(fmtNum(p.bank_gold || 0), 'Vàng ngân hàng') + stat('◆ ' + fmtNum(p.gems || 0), 'Kim cương') +
    stat('⛏ ' + fmtNum(p.enhancement_stones || 0), 'Đá cường hóa') +
    stat(fmtNum(p.best_score || 0), 'Điểm kỷ lục') +
    stat(fmtNum(p.best_wave || 0), 'Wave kỷ lục') + stat(fmtNum(p.total_runs || 0), 'Tổng ván') +
    stat(fmtNum(p.total_kills || 0), 'Tổng quái hạ') + stat(fmtNum(p.wins || 0), 'Số lần thắng') +
    stat(fmtTime(p.total_play_seconds || 0), 'Thời gian chơi') +
    '</div></div>' +

    '<div class="grid-2"><div class="panel"><h3>Chỉnh sửa hồ sơ</h3>' +
    '<form id="profileForm"><label class="field">Tên hiển thị' +
    '<input type="text" id="profileDisplayName" maxlength="60" value="' + esc(u.display_name || '') + '"></label>' +
    '<label class="field">Màu avatar<span class="btn-row"><input type="color" id="profileAvatarColor" value="' +
    esc(/^#[0-9a-fA-F]{6}$/.test(u.avatar_color || '') ? u.avatar_color : '#e8b93e') + '">' +
    '<span class="muted small">Màu này hiện trên bảng xếp hạng.</span></span></label>' +
    '<button class="btn btn-primary" type="submit" id="btnSaveProfile">Lưu thay đổi</button></form></div>' +

    '<div class="panel"><h3>Nâng cấp vĩnh viễn &amp; skin</h3>' +
    '<p class="small">Sinh lực (vitality): cấp <strong>' + fmtNum(upgrades.vitality || 0) + '</strong> · Sức mạnh (power): cấp <strong>' +
    fmtNum(upgrades.power || 0) + '</strong><br>May mắn (fortune): cấp <strong>' + fmtNum(upgrades.fortune || 0) +
    '</strong> · Nhanh nhẹn (swiftness): cấp <strong>' + fmtNum(upgrades.swiftness || 0) + '</strong></p>' +
    '<p class="small muted">Skin đang dùng: <strong>' + esc(save.selected_skin || 'mặc định') + '</strong> · Đã sở hữu: ' +
    esc((save.owned_skins || []).join(', ') || 'chưa có') + '. Mua thêm ở tab Cửa hàng, áp dụng từ ván sau.</p>' +
     '<p class="small">Lớp nhân vật: <strong>' +
    esc(p.character && p.character.class ? CLASS_INFO[p.character.class].icon + ' ' + CLASS_INFO[p.character.class].name : 'Chưa chọn') +
    '</strong> · Cấp ' + fmtNum(p.level || 1) + '/60' +
    (p.character && p.character.stat_points_available ? ' · <span class="xp-text">Còn ' + fmtNum(p.character.stat_points_available) + ' điểm chỉ số</span>' : '') +
    ' — <a href="#" id="profileGoCharacter">Mở tab Nhân vật</a></p>' +
    '<p class="small">Vũ khí đang dùng: <strong>' + esc(WEAPON_INFO[save.weapon_type || 'bow'].name) + '</strong> (' +
    esc(WEAPON_INFO[save.weapon_type || 'bow'].desc) + ')' +
    (save.selected_effect ? ' · Hiệu ứng bắn: <strong>' + esc((EFFECT_VISUALS[save.selected_effect] || {}).name || save.selected_effect) + '</strong>' : ' · Hiệu ứng bắn: theo skin') +
    '<br>Trang bị: ' + esc(Object.entries(save.equipment || {}).map(([slot, id]) => slot + ': ' + (id || 'trống')).join(' · ')) +
    '<br>Túi đồ: ' + esc(Object.entries(save.inventory || {}).map(([id, n]) => id + ' x' + n).join(', ') || 'trống') + '</p>' +
    '<p class="small muted">Tiến trình bản đồ: ' +
    esc(Object.entries(save.map_progress || {}).map(([id, pr]) =>
      id + (pr.cleared ? ' ✓phá đảo' : '') + ' (săn boss khu ' + (pr.hunt_best_zone || 0) + '/3, thủ thành wave ' +
      (pr.defense_best_wave || 0) + ')').join(' · ') || 'chưa có') + '</p>' +
    '<h3 style="margin-top:1rem">Thành tựu</h3>' +
    (achievements.length
      ? '<div class="ach-list">' + achievements.map((a) => '<span class="ach-item">' + esc(achievementLabel(a)) + '</span>').join('') + '</div>'
      : '<p class="muted small">Chưa mở khóa thành tựu nào. Chơi một ván để bắt đầu!</p>') +
    '</div></div>' +

    '<div class="panel"><h3>Lịch sử ván đấu gần đây</h3>' +
    (history.length
      ? '<div class="table-wrap"><table><thead><tr><th>Thời gian</th><th>Điểm</th><th>Wave</th><th>Hạ quái</th><th>Boss</th><th>Vàng kiếm</th><th>Tháp</th><th>Thời lượng</th><th>Kết quả</th></tr></thead><tbody>' +
        history.map((r) => '<tr><td>' + esc(fmtDate(r.created_at)) + '</td><td><strong>' + fmtNum(r.score) + '</strong></td><td>' +
          fmtNum(r.wave) + '</td><td>' + fmtNum(r.kills) + '</td><td>' + fmtNum(r.boss_kills) + '</td><td class="gold-text">' +
          fmtNum(r.gold_earned) + '</td><td>' + fmtNum(r.towers_built) + '</td><td>' + fmtTime(r.duration_seconds) + '</td><td>' +
          (r.won ? '<span class="badge ok">Thắng</span>' : '<span class="badge">Thua</span>') + '</td></tr>').join('') +
        '</tbody></table></div>'
      : '<p class="empty-note">Chưa có ván đấu nào được lưu.</p>') +
    '</div>';
  const goChar = $('profileGoCharacter');
  if (goChar) goChar.onclick = (ev) => { ev.preventDefault(); switchView('character'); };
  $('profileForm').onsubmit = async (ev) => {
    ev.preventDefault();
    const btn = $('btnSaveProfile'); btn.disabled = true; btn.textContent = 'Đang lưu…';
    try {
      currentUser = await api('/api/profile', {
        method: 'PATCH',
        body: { display_name: $('profileDisplayName').value.trim(), avatar_color: $('profileAvatarColor').value },
      });
      renderAuthArea(); toast('Đã cập nhật hồ sơ.', 'success'); loadProfileView();
    } catch (e) { toast(e.message, 'error'); btn.disabled = false; btn.textContent = 'Lưu thay đổi'; }
  };
}

/* ---------------- Lớp nhân vật / chỉ số / kỹ năng ---------------- */
let classModalForced = false;
function classCardsHtml(selectedId, costGems) {
  const ch = characterData();
  const classes = (ch && Array.isArray(ch.classes) && ch.classes.length)
    ? ch.classes : Object.values(CLASS_INFO);
  return classes.map((cls) => {
    const b = cls.base_stats || {};
    const isCurrent = selectedId === cls.id;
    return '<button class="class-card' + (isCurrent ? ' selected' : '') + '" data-choose-class="' + esc(cls.id) + '"' +
      (isCurrent ? ' disabled' : '') + '>' +
      '<span class="class-icon">' + esc(cls.icon || '⚔') + '</span>' +
      '<h3>' + esc(cls.name) + ' · ' + esc(WEAPON_INFO[cls.weapon_type].name) + '</h3>' +
      '<p>' + esc(cls.description) + '</p><p><em>' + esc(cls.playstyle) + '</em></p>' +
      '<span class="class-stats">' +
      '<span>Sát thương <b>' + fmtNum(b.damage) + '</b></span><span>Giáp <b>' + fmtNum(b.armor) + '</b></span>' +
      '<span>Tầm đánh <b>' + fmtNum(b.range) + '</b></span><span>Phép thuật <b>' + fmtNum(b.magic) + '</b></span>' +
      '<span>Máu <b>' + fmtNum(b.hp) + '</b></span><span>Tốc độ <b>' + fmtNum(b.speed) + '</b></span>' +
      '<span>Chí mạng <b>' + fmtNum(b.crit) + '%</b></span><span>Vũ khí <b>' + esc(WEAPON_INFO[cls.weapon_type].name) + '</b></span>' +
      '</span>' +
      '<span class="badge ' + (isCurrent ? 'gold' : '') + '">' +
      (isCurrent ? 'Lớp hiện tại' : costGems ? 'Đổi lớp · ◆ ' + costGems + ' kim cương' : 'Chọn lớp này (miễn phí)') +
      '</span></button>';
  }).join('');
}
function bindClassCards(root, after) {
  root.querySelectorAll('[data-choose-class]').forEach((b) => {
    b.onclick = async () => {
      if (!currentUser) {
        selection.guestClass = b.dataset.chooseClass;
        saveSelection(); renderSelection();
        $('classModal').classList.add('hidden');
        toast('Đã chọn lớp ' + CLASS_INFO[selection.guestClass].name + ' (khách chơi thử).', 'success');
        if (after) after();
        return;
      }
      const ch = characterData();
      const cost = ch && ch.class && ch.class !== b.dataset.chooseClass
        ? (ch.class_change_cost_gems || 50) : 0;
      if (cost && !window.confirm('Đổi lớp tốn ◆ ' + cost + ' kim cương. Vũ khí không hợp lớp mới sẽ được tháo ra. Tiếp tục?')) return;
      b.disabled = true;
      try {
        const data = await api('/api/character/class', {
          method: 'POST', body: { character_class: b.dataset.chooseClass },
        });
        if (data.profile) currentUser.profile = data.profile;
        $('classModal').classList.add('hidden');
        renderAuthArea();
        toast('Đã chọn lớp ' + CLASS_INFO[b.dataset.chooseClass].name + '!', 'success');
        if (currentView === 'character') loadCharacterView();
        if (currentView === 'shop') loadShopView();
        if (after) after();
      } catch (e) { toast(e.message, 'error'); b.disabled = false; }
    };
  });
}
function openClassModal(force) {
  classModalForced = !!force;
  const ch = characterData();
  const current = currentUser ? (ch && ch.class) : selection.guestClass;
  const cost = currentUser && ch && ch.class ? (ch.class_change_cost_gems || 50) : 0;
  $('classTitle').textContent = currentUser && ch && ch.class ? 'Đổi lớp nhân vật' : 'Chọn lớp nhân vật';
  $('classModalNote').textContent = currentUser
    ? (ch && ch.class
        ? 'Đổi lớp tốn ◆ ' + cost + ' kim cương. Vũ khí không hợp lớp mới sẽ tháo ra, loadout kỹ năng đặt lại mặc định. Điểm chỉ số giữ nguyên.'
        : 'Mỗi lớp gắn với một loại vũ khí và bộ chỉ số riêng. Lần chọn đầu tiên miễn phí; đổi lớp sau này tốn 50 kim cương. Cấp tối đa 60, mỗi cấp +5 điểm chỉ số, mỗi 5 cấp mở 1 kỹ năng.')
    : 'Khách chơi thử chọn lớp miễn phí, dùng chỉ số cơ bản cấp 1 và chưa có kỹ năng lớp. Đăng nhập để lên cấp, cộng điểm và mở kỹ năng.';
  $('classCards').innerHTML = classCardsHtml(current, cost);
  $('classClose').classList.toggle('hidden', !!force && !!currentUser && !(ch && ch.class));
  $('classModal').classList.remove('hidden');
  bindClassCards($('classCards'));
}
function maybeShowClassModal() {
  if (!currentUser) return;
  const ch = characterData();
  if (ch && !ch.class) openClassModal(true);
}
async function loadCharacterView() {
  const box = $('characterContent');
  if (!currentUser) {
    const cls = CLASS_INFO[selection.guestClass] || CLASS_INFO.archer;
    box.innerHTML = '<div class="panel"><h2>' + cls.icon + ' ' + esc(cls.name) + ' (khách chơi thử)</h2>' +
      '<p class="muted">' + esc(cls.description) + ' Khách dùng chỉ số cơ bản cấp 1, chưa có kỹ năng lớp, điểm chỉ số hay đập đồ. Đăng nhập để lên cấp tối đa 60, mỗi cấp +5 điểm, mỗi 5 cấp mở 1 kỹ năng.</p>' +
      '<div class="class-cards">' + classCardsHtml(selection.guestClass, 0) + '</div>' +
      '<div class="btn-row" style="margin-top:1rem"><button class="btn btn-primary" data-open-auth="login">Đăng nhập</button>' +
      '<button class="btn" data-open-auth="register">Đăng ký</button></div></div>';
    bindClassCards(box, loadCharacterView);
    return;
  }
  box.innerHTML = '<p class="muted">Đang tải nhân vật…</p>';
  try {
    const data = await api('/api/character');
    if (data.profile) { currentUser.profile = data.profile; }
    renderCharacterView(data.character);
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
function renderCharacterView(ch) {
  const box = $('characterContent');
  if (!ch.class) {
    box.innerHTML = '<div class="panel"><h2>Chọn lớp nhân vật</h2>' +
      '<p class="muted">Bạn chưa chọn lớp. Lần đầu miễn phí.</p>' +
      '<div class="class-cards">' + classCardsHtml(null, 0) + '</div></div>';
    bindClassCards(box, loadCharacterView);
    return;
  }
  const cls = CLASS_INFO[ch.class] || ch.class_info || {};
  const fs = ch.final_stats || {};
  const alloc = ch.allocation || {};
  const values = ch.stat_point_values || {};
  const xpPct = ch.is_max_level ? 100
    : clamp(Math.round((ch.xp_progress || 0) / Math.max(1, ch.xp_needed || 1) * 100), 0, 100);
  const statRows = Object.keys(STAT_LABELS).map((key) =>
    '<tr><td><strong>' + STAT_LABELS[key] + '</strong></td>' +
    '<td>' + fmtNum(Math.round(fs[key] || 0)) +
    (key === 'armor' ? ' <span class="muted small">(giảm ' + (fs.armor_reduction_pct || 0) + '% sát thương nhận)</span>' : '') + '</td>' +
    '<td>+' + fmtNum(alloc[key] || 0) + ' điểm <span class="muted small">(+' + values[key] + '/điểm)</span></td>' +
    '<td><span class="alloc-btns">' +
    '<button class="btn btn-sm" data-allocate="' + key + '" data-points="1"' +
    (ch.stat_points_available < 1 ? ' disabled' : '') + '>+1</button>' +
    '<button class="btn btn-sm" data-allocate="' + key + '" data-points="5"' +
    (ch.stat_points_available < 5 ? ' disabled' : '') + '>+5</button>' +
    '<button class="btn btn-sm" data-allocate-all="' + key + '"' +
    (ch.stat_points_available < 1 ? ' disabled' : '') + '>Tất cả</button>' +
    '</span></td></tr>').join('');
  const loadout = ch.skill_loadout || [];
  const skillCards = (ch.skills || []).map((sk) => {
    const slot = loadout.indexOf(sk.id);
    const typeLabel = sk.type === 'ultimate' ? 'Chiêu cuối' : sk.type === 'passive' ? 'Bị động' : 'Chủ động';
    return '<div class="skill-node' + (sk.unlocked ? '' : ' locked') + (sk.type === 'ultimate' ? ' ultimate' : '') + '">' +
      '<span class="badge ' + (sk.unlocked ? 'ok' : '') + '">Cấp ' + sk.unlock_level + (sk.unlocked ? ' · Đã mở' : ' · Chưa mở') + '</span> ' +
      '<span class="badge gold">' + typeLabel + '</span>' +
      (sk.cooldown ? ' <span class="badge">Hồi chiêu ' + sk.cooldown + 's</span>' : '') +
      '<h4>' + esc(sk.icon || '✦') + ' ' + esc(sk.name) + '</h4>' +
      '<p>' + esc(sk.description) + '</p>' +
      (sk.type === 'passive'
        ? '<p class="small" style="margin-top:.45rem">' + (sk.unlocked ? '<span class="xp-text">Đang áp dụng tự động</span>' : 'Mở ở cấp ' + sk.unlock_level) + '</p>'
        : '<div class="btn-row" style="margin-top:.55rem">' +
          (slot >= 0
            ? '<span class="badge gold">Đang gắn phím ' + (slot + 1) + '</span>' +
              '<button class="btn btn-sm btn-ghost" data-loadout-remove="' + esc(sk.id) + '">Gỡ</button>'
            : '<button class="btn btn-sm btn-primary" data-loadout-add="' + esc(sk.id) + '"' +
              (!sk.unlocked || loadout.length >= 4 ? ' disabled' : '') + '>Gắn vào ô kỹ năng</button>') +
          '</div>') +
      '</div>';
  }).join('');
  box.innerHTML =
    '<div class="panel"><div class="char-head"><span class="char-icon">' + esc(cls.icon || '⚔') + '</span>' +
    '<div style="flex:1;min-width:240px"><h2>' + esc(cls.name) + ' · Cấp ' + ch.level + (ch.is_max_level ? ' MAX' : ' / ' + ch.max_level) + '</h2>' +
    '<p class="muted small">' + esc(cls.description || '') + ' Vũ khí: <strong>' + esc(WEAPON_INFO[cls.weapon_type].name) + '</strong> · ' +
    'Đá cường hóa: <span class="stone-text">⛏ ' + fmtNum(ch.enhancement_stones || 0) + '</span></p>' +
    '<div class="btn-row"><div class="xp-progress"><div style="width:' + xpPct + '%"></div></div>' +
    '<span class="small muted">' + (ch.is_max_level ? 'Đã đạt cấp tối đa 60' :
      fmtNum(ch.xp_progress) + ' / ' + fmtNum(ch.xp_needed) + ' XP tới cấp ' + (ch.level + 1)) + '</span></div></div>' +
    '<button class="btn" id="btnChangeClass">Đổi lớp (◆ ' + fmtNum(ch.class_change_cost_gems || 50) + ')</button></div>' +
    (ch.stat_points_available
      ? '<div class="points-banner">Bạn có ' + fmtNum(ch.stat_points_available) + ' điểm chỉ số chưa cộng! Mỗi cấp tài khoản được 5 điểm.</div>'
      : '<p class="muted small" style="margin-top:.7rem">Điểm chỉ số: đã cộng ' + fmtNum(ch.stat_points_spent) + ' / ' + fmtNum(ch.stat_points_total) + ' điểm.</p>') +
    '<div class="table-wrap"><table class="stat-table"><thead><tr><th>Chỉ số</th><th>Tổng hiện tại</th><th>Đã cộng</th><th>Cộng điểm</th></tr></thead>' +
    '<tbody>' + statRows +
    '<tr><td><strong>Chí mạng</strong></td><td>' + fmtNum(Math.round(fs.crit || 0)) + '%</td><td colspan="2" class="muted small">Từ lớp + trang bị + bị động</td></tr>' +
    '</tbody></table></div>' +
    '<div class="btn-row" style="margin-top:.8rem"><button class="btn" id="btnResetStats">Tẩy điểm (hoàn toàn bộ, ' +
    fmtNum(ch.reset_stats_cost_gold || 500) + ' vàng)</button>' +
    '<span class="muted small">Chỉ số tổng đã gồm lớp + cấp + điểm cộng + trang bị (kể cả đập đồ) + nâng cấp vĩnh viễn + bị động.</span></div></div>' +
    '<div class="panel"><h3>Cây kỹ năng ' + esc(cls.name) + ' — 12 mốc, mỗi 5 cấp mở 1 kỹ năng</h3>' +
    '<p class="muted small">Chọn tối đa 4 kỹ năng chủ động/chiêu cuối gắn phím 1–4 (đang gắn ' + loadout.length + '/4). Kỹ năng bị động tự áp dụng.</p>' +
    '<div class="skill-tree">' + skillCards + '</div></div>';

  $('btnChangeClass').onclick = () => openClassModal(false);
  box.querySelectorAll('[data-allocate]').forEach((b) => {
    b.onclick = () => allocatePoints(b.dataset.allocate, Number(b.dataset.points));
  });
  box.querySelectorAll('[data-allocate-all]').forEach((b) => {
    b.onclick = () => allocatePoints(b.dataset.allocateAll, ch.stat_points_available);
  });
  $('btnResetStats').onclick = async () => {
    if (!window.confirm('Tẩy toàn bộ điểm chỉ số với ' + fmtNum(ch.reset_stats_cost_gold || 500) + ' vàng?')) return;
    try {
      const data = await api('/api/character/reset-stats', { method: 'POST' });
      if (data.profile) currentUser.profile = data.profile;
      renderAuthArea(); renderCharacterView(data.character);
      toast('Đã tẩy điểm, cộng lại tùy ý!', 'success');
    } catch (e) { toast(e.message, 'error'); }
  };
  const saveLoadout = async (ids) => {
    try {
      const data = await api('/api/character/skill-loadout', {
        method: 'POST', body: { skill_ids: ids },
      });
      if (data.profile) currentUser.profile = data.profile;
      renderAuthArea(); renderCharacterView(data.character); renderSkillBar();
      toast('Đã cập nhật ô kỹ năng.', 'success');
    } catch (e) { toast(e.message, 'error'); }
  };
  box.querySelectorAll('[data-loadout-add]').forEach((b) => {
    b.onclick = () => saveLoadout([...loadout, b.dataset.loadoutAdd].slice(0, 4));
  });
  box.querySelectorAll('[data-loadout-remove]').forEach((b) => {
    b.onclick = () => saveLoadout(loadout.filter((id) => id !== b.dataset.loadoutRemove));
  });
}
async function allocatePoints(stat, points) {
  if (!points || points < 1) return;
  try {
    const data = await api('/api/character/allocate', {
      method: 'POST', body: { stat, points },
    });
    if (data.profile) currentUser.profile = data.profile;
    renderAuthArea(); renderCharacterView(data.character);
    toast('Đã cộng ' + points + ' điểm vào ' + STAT_LABELS[stat] + '!', 'success');
  } catch (e) { toast(e.message, 'error'); }
}

/* ---------------- Bảng xếp hạng ---------------- */
let lbMetric = 'score';
let lbTimer = null;
async function loadLeaderboard() {
  const q = $('lbSearch').value.trim();
  $('lbContent').innerHTML = '<p class="muted">Đang tải bảng xếp hạng…</p>';
  try {
    const data = await api('/api/leaderboard?metric=' + encodeURIComponent(lbMetric) +
      '&q=' + encodeURIComponent(q) + '&limit=50');
    const entries = (data && data.entries) || [];
    const me = data && data.me;
    $('lbMe').innerHTML = me
      ? '<p class="small" style="margin:.4rem 0 .8rem">Hạng của bạn: <span class="rank-medal">#' + fmtNum(me.rank) +
        '</span> · Điểm kỷ lục <strong>' + fmtNum(me.best_score) + '</strong> · Wave kỷ lục <strong>' +
        fmtNum(me.best_wave) + '</strong> · Tổng hạ quái <strong>' + fmtNum(me.total_kills) + '</strong></p>'
      : (currentUser ? '<p class="muted small">Bạn chưa có hạng — chơi một ván để ghi danh.</p>'
                     : '<p class="muted small">Đăng nhập và chơi một ván để xuất hiện trên bảng xếp hạng.</p>');
    if (!entries.length) {
      $('lbContent').innerHTML = '<p class="empty-note">Chưa có người chơi nào' + (q ? ' khớp với “' + esc(q) + '”' : '') + '.</p>';
      return;
    }
    $('lbContent').innerHTML = '<div class="table-wrap"><table><thead><tr><th>Hạng</th><th>Người chơi</th>' +
      '<th>Điểm kỷ lục</th><th>Wave kỷ lục</th><th>Tổng hạ quái</th><th>Tổng ván</th></tr></thead><tbody>' +
      entries.map((e) => {
        const isMe = currentUser && e.user_id === currentUser.id;
        return '<tr' + (isMe ? ' class="me-row"' : '') + '><td class="rank-medal">#' + fmtNum(e.rank) + '</td>' +
          '<td><span class="user-chip"><span class="avatar-dot" style="background:' + esc(e.avatar_color || '#e8b93e') +
          ';width:26px;height:26px;font-size:.8rem">' + esc((e.display_name || e.username || '?').charAt(0).toUpperCase()) +
          '</span><span><strong>' + esc(e.display_name || e.username) + '</strong> <span class="muted small">@' + esc(e.username) + '</span>' +
          (e.is_demo ? ' <span class="badge">Demo</span>' : '') + (isMe ? ' <span class="badge gold">Bạn</span>' : '') +
          '</span></span></td><td><strong>' + fmtNum(e.best_score) + '</strong></td><td>' + fmtNum(e.best_wave) +
          '</td><td>' + fmtNum(e.total_kills) + '</td><td>' + fmtNum(e.total_runs) + '</td></tr>';
      }).join('') + '</tbody></table></div>';
  } catch (e) {
    $('lbContent').innerHTML = '<p class="form-error">' + esc(e.message) + '</p>';
  }
}

/* ---------------- Cửa hàng ---------------- */
const SKIN_COLORS = [
  [/crimson|red|ruby|huyet|do/i, '#d63b34'], [/emerald|green|jade|luc/i, '#3fae5a'],
  [/gold|royal|vang|hoang/i, '#e8b93e'], [/violet|purple|amethyst|tim/i, '#8b5cf6'],
  [/shadow|dark|black|den/i, '#3b3f4a'], [/frost|ice|cyan|bang/i, '#4fc3e8'],
  [/rose|pink|hong/i, '#ec7fb0'], [/azure|blue|sapphire|xanh/i, '#3b78d6'],
  [/ember|fire|orange|lau|hoa/i, '#e8762d'], [/silver|white|bac|trang/i, '#cfd6dd'],
];
function skinColor(skinId) {
  const id = String(skinId || '');
  for (const [re, color] of SKIN_COLORS) if (re.test(id)) return color;
  let h = 0; for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) % 360;
  return id ? 'hsl(' + h + ',65%,55%)' : '#3b78d6';
}
let shopTab = 'upgrades';
let lastShop = null;
async function loadShopView() {
  const box = $('shopContent');
  if (!currentUser) { box.innerHTML = loginPromptHtml('Đăng nhập để dùng vàng/kim cương mua nâng cấp, skin, hiệu ứng bắn và trang bị.'); return; }
  box.innerHTML = '<p class="muted">Đang tải cửa hàng…</p>';
  try {
    lastShop = await api('/api/shop');
    renderShop(lastShop);
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
function priceLabel(item, price) {
  return item.currency === 'gems'
    ? '<span class="gem-text">◆ ' + fmtNum(price) + ' kim cương</span>'
    : '<span class="gold-text">' + fmtNum(price) + ' vàng</span>';
}
function statsLabel(stats) {
  if (!stats) return '';
  const names = { damage_pct: 'sát thương', max_hp: 'máu tối đa', crit_pct: 'chí mạng',
    speed_pct: 'tốc chạy', gold_pct: 'vàng nhặt', aoe_pct: 'nổ lan',
    armor: 'giáp', magic: 'phép thuật', range: 'tầm đánh', damage: 'sát thương', speed: 'tốc độ',
    lifesteal_pct: 'hút máu', revive: 'hồi sinh/ván' };
  const flat = ['max_hp', 'armor', 'magic', 'range', 'damage', 'speed', 'revive'];
  return Object.entries(stats).map(([k, v]) =>
    '+' + (Math.round(v * 10) / 10) + (flat.includes(k) ? ' ' : '% ') + (names[k] || k)).join(' · ');
}
function renderShop(shop) {
  lastShop = shop;
  const upgrades = shop.upgrades || {};
  const ownedSkins = shop.owned_skins || [];
  const ownedEffects = shop.owned_effects || [];
  const inventory = shop.inventory || {};
  const equipment = shop.equipment || {};
  const catalog = shop.catalog || [];
  const byId = {};
  catalog.forEach((i) => { byId[i.id] = i; });

  const buyBtn = (item, price, label) => {
    const afford = item.currency === 'gems' ? shop.gems >= price : shop.bank_gold >= price;
    return '<button class="btn btn-primary" data-buy="' + esc(item.id) + '"' +
      (afford ? '' : ' disabled title="Không đủ ' + (item.currency === 'gems' ? 'kim cương' : 'vàng') + '"') +
      '>' + label + ' · ' + priceLabel(item, price) + '</button>';
  };
  const rarityBadge = (item) => item.rarity
    ? '<span class="badge rarity-' + esc(item.rarity) + '">' + esc(RARITY_LABELS[item.rarity] || item.rarity) + '</span>' : '';

  const upgradeCard = (item) => {
    const level = upgrades[item.id] || 0;
    const maxed = level >= item.max_level;
    return '<div class="shop-card"><div class="pips">' +
      Array.from({ length: item.max_level }, (_, i) => '<span class="pip' + (i < level ? ' on' : '') + '"></span>').join('') +
      '</div><h4>' + esc(item.name) + '</h4><p>' + esc(item.description) + '</p>' +
      '<span class="badge">Cấp ' + level + '/' + item.max_level + '</span>' +
      (maxed ? '<button class="btn" disabled>Đã tối đa</button>' : buyBtn(item, item.prices[level], 'Nâng cấp')) + '</div>';
  };
  const skinCard = (item) => {
    const owned = ownedSkins.includes(item.id);
    const selected = shop.selected_skin === item.id;
    const visual = item.visual || SKIN_VISUALS[item.id] || {};
    const sig = item.signature_effect && EFFECT_VISUALS[item.signature_effect];
    return '<div class="shop-card"><div class="skin-swatch" style="background:linear-gradient(140deg,' +
      esc(visual.body || skinColor(item.id)) + ' 55%,' + esc(visual.cape || '#333') + ')"></div>' +
      '<h4>' + esc(item.name) + '</h4><p>' + esc(item.description) +
      (sig ? '<br>Hiệu ứng bắn riêng: <strong style="color:' + esc(sig.color) + '">' + esc(sig.name) + '</strong>' : '') + '</p>' +
      '<span class="badge ' + (selected ? 'gold' : '') + '">' + (selected ? 'Đang sử dụng' : owned ? 'Đã sở hữu' : 'Skin') + '</span>' +
      (selected ? '<button class="btn" disabled>Đang sử dụng</button>'
        : owned ? '<button class="btn btn-primary" data-buy="' + esc(item.id) + '">Chọn skin này</button>'
        : buyBtn(item, item.prices[0], 'Mua skin')) + '</div>';
  };
  const effectCard = (item) => {
    const owned = ownedEffects.includes(item.id);
    const selected = shop.selected_effect === item.id;
    const visual = item.visual || EFFECT_VISUALS[item.id] || {};
    const icons = { flame: '▲', shard: '◆', bolt: 'ϟ', bubble: '●', orb: '◉', rainbow: '≈' };
    return '<div class="shop-card"><div class="effect-swatch" style="background:radial-gradient(circle at 35% 35%,' +
      esc(visual.trail || '#fff') + ',' + esc(visual.color || '#888') + ')">' + (icons[visual.shape] || '✦') + '</div>' +
      '<h4>' + esc(item.name) + '</h4><p>' + esc(item.description) + '</p>' +
      '<span class="badge ' + (selected ? 'gold' : '') + '">' + (selected ? 'Đang dùng' : owned ? 'Đã sở hữu' : 'Hiệu ứng bắn') + '</span>' +
      (owned
        ? '<button class="btn ' + (selected ? '' : 'btn-primary') + '" data-buy="' + esc(item.id) + '">' +
          (selected ? 'Tắt (dùng hiệu ứng của skin)' : 'Dùng hiệu ứng này') + '</button>'
        : buyBtn(item, item.prices[0], 'Mua hiệu ứng')) + '</div>';
  };
  const gearCard = (item) => {
    const count = inventory[item.id] || 0;
    const equipped = item.slot && equipment[item.slot] === item.id;
    const enhLevel = (shop.enhancements || {})[item.id] || 0;
    const typeLabel = item.weapon_type ? WEAPON_INFO[item.weapon_type].name
      : item.slot === 'armor' ? 'Giáp' : item.slot === 'charm' ? 'Bùa'
      : item.kind === 'material' ? 'Đá cường hóa' : 'Tiêu hao';
    const cid = currentClassId();
    const classMismatch = item.weapon_type && cid && CLASS_INFO[cid].weapon_type !== item.weapon_type;
    const displayStats = item.stats && enhLevel
      ? Object.fromEntries(Object.entries(item.stats).map(([k, v]) =>
          [k, Math.round(v * (1 + 0.08 * enhLevel) * 10) / 10]))
      : item.stats;
    return '<div class="shop-card rarity-border-' + esc(item.rarity || 'common') + '">' +
      '<div class="btn-row">' + rarityBadge(item) + '<span class="badge gold">' + esc(typeLabel) + '</span>' +
      (count ? '<span class="badge ok">Đang có x' + count + '</span>' : '') +
      (enhLevel ? '<span class="badge gold">+' + enhLevel + '</span>' : '') +
      (equipped ? '<span class="badge gold">Đang trang bị</span>' : '') +
      (classMismatch ? '<span class="badge bad">Không hợp lớp ' + esc(CLASS_INFO[cid].name) + '</span>' : '') + '</div>' +
      '<h4 class="rarity-' + esc(item.rarity || 'common') + '">' + esc(item.name) + (enhLevel ? ' +' + enhLevel : '') + '</h4>' +
      '<p>' + esc(item.description) + '</p>' +
      (displayStats ? '<div class="item-stats">' + esc(statsLabel(displayStats)) + '</div>' : '') +
      (item.heal_pct ? '<div class="item-stats">Hồi ' + item.heal_pct + '% máu (phím Q trong ván)</div>' : '') +
      (item.stone_amount ? '<div class="item-stats">Nhận ⛏ ' + item.stone_amount + ' đá cường hóa</div>' : '') +
      buyBtn(item, item.prices[0], 'Mua') +
      (item.kind === 'equipment' && count && !equipped && !classMismatch
        ? '<button class="btn" data-equip="' + esc(item.id) + '">Trang bị ngay</button>' : '') +
      (classMismatch && count ? '<span class="muted small">Mua/nhặt được nhưng ' + esc(CLASS_INFO[cid].name) +
        ' không trang bị được vũ khí này.</span>' : '') +
      '</div>';
  };
  const tabs = [
    ['upgrades', 'Nâng cấp'], ['skins', 'Skin'], ['effects', 'Hiệu ứng bắn'],
    ['gear', 'Trang bị & vật phẩm'], ['inventory', 'Túi đồ'],
  ];
  let body = '';
  if (shopTab === 'upgrades') {
    body = '<div class="cards-grid">' + catalog.filter((i) => i.kind === 'upgrade').map(upgradeCard).join('') + '</div>';
  } else if (shopTab === 'skins') {
    body = '<p class="muted small">Mỗi skin có ngoại hình và hiệu ứng bắn riêng. Nếu bạn chọn hiệu ứng độc lập ở tab Hiệu ứng bắn, hiệu ứng đó sẽ ghi đè hiệu ứng của skin.</p>' +
      '<div class="cards-grid">' + catalog.filter((i) => i.kind === 'skin').map(skinCard).join('') + '</div>';
  } else if (shopTab === 'effects') {
    body = '<p class="muted small">Hiệu ứng đang chọn áp dụng cho kiếm (vệt chém), cung (mũi tên) và gậy phép (cầu phép). Bấm lại hiệu ứng đang dùng để tắt và quay về hiệu ứng riêng của skin.</p>' +
      '<div class="cards-grid">' + catalog.filter((i) => i.kind === 'effect').map(effectCard).join('') + '</div>';
  } else if (shopTab === 'gear') {
    const gear = catalog.filter((i) => ['equipment', 'consumable', 'material'].includes(i.kind));
    const group = (title, items) => items.length
      ? '<h3 style="margin:1rem 0 .6rem">' + title + '</h3><div class="cards-grid">' + items.map(gearCard).join('') + '</div>' : '';
    body = '<p class="muted small">Phẩm chất theo màu: <span class="rarity-common"><strong>Xanh lá</strong></span> · ' +
      '<span class="rarity-rare"><strong>Xanh lam</strong></span> · <span class="rarity-epic"><strong>Tím</strong></span> · ' +
      '<span class="rarity-legendary"><strong>Vàng</strong></span>. ' +
      '<strong>Đấu sĩ</strong> dùng Kiếm · <strong>Cung thủ</strong> dùng Cung · <strong>Pháp sư</strong> dùng Gậy phép — ' +
      'vũ khí khác lớp mua/nhặt được nhưng không trang bị được. Boss phó bản săn boss rơi trang bị và đá cường hóa để đập đồ +N.</p>' +
      group('Kiếm — cận chiến', gear.filter((i) => i.weapon_type === 'sword')) +
      group('Cung — bắn xa', gear.filter((i) => i.weapon_type === 'bow')) +
      group('Gậy phép — nổ lan', gear.filter((i) => i.weapon_type === 'staff')) +
      group('Giáp & bùa', gear.filter((i) => i.slot === 'armor' || i.slot === 'charm')) +
      group('Vật phẩm tiêu hao & đá cường hóa', gear.filter((i) => i.kind === 'consumable' || i.kind === 'material'));
  } else {
    body = inventoryHtml(shop, byId);
  }

  $('shopContent').innerHTML =
    '<div class="panel"><div class="panel-head"><h2>Cửa hàng vương quốc</h2>' +
    '<span>Vàng: <span class="gold-text" style="font-size:1.15rem">' + fmtNum(shop.bank_gold) + '</span>' +
    ' · Kim cương: <span class="gem-text" style="font-size:1.15rem">◆ ' + fmtNum(shop.gems) + '</span>' +
    ' · Đá: <span class="stone-text" style="font-size:1.15rem">⛏ ' + fmtNum(shop.enhancement_stones || 0) + '</span> ' +
    '<button class="btn btn-sm" id="btnGoWallet">Nạp kim cương</button></span></div>' +
    '<div class="shop-tabs">' + tabs.map(([id, label]) =>
      '<button class="shop-tab' + (shopTab === id ? ' active' : '') + '" data-shop-tab="' + id + '">' + label + '</button>').join('') +
    '</div>' + body + '</div>';

  $('btnGoWallet').onclick = () => switchView('wallet');
  $('shopContent').querySelectorAll('[data-shop-tab]').forEach((b) => {
    b.onclick = () => { shopTab = b.dataset.shopTab; renderShop(lastShop); };
  });
  $('shopContent').querySelectorAll('[data-buy]').forEach((b) => {
    b.onclick = async () => {
      b.disabled = true; const old = b.innerHTML; b.textContent = 'Đang xử lý…';
      try {
        const data = await api('/api/shop/purchase', { method: 'POST', body: { item_id: b.dataset.buy } });
        if (data.profile && currentUser) { currentUser.profile = data.profile; renderAuthArea(); }
        toast('Thành công!', 'success');
        if (data.shop) renderShop(data.shop); else loadShopView();
      } catch (e) { toast(e.message, 'error'); b.disabled = false; b.innerHTML = old; }
    };
  });
  bindInventoryButtons($('shopContent'));
}
function inventoryHtml(shop, byId) {
  const inventory = shop.inventory || {};
  const equipment = shop.equipment || {};
  const stats = shop.equipment_stats || {};
  const slotNames = { weapon: 'Vũ khí', armor: 'Giáp', charm: 'Bùa' };
  const equippedSummary = Object.keys(slotNames).map((slot) => {
    const item = equipment[slot] ? byId[equipment[slot]] : null;
    return '<div class="stat-box"><span class="stat-num" style="font-size:1rem">' +
      esc(item ? item.name + (((shop.enhancements || {})[item.id] || 0) ? ' +' + shop.enhancements[item.id] : '')
        : (slot === 'weapon' ? WEAPON_INFO[currentWeaponType()].name + ' mặc định theo lớp' : '— trống —')) + '</span>' +
      '<span class="stat-name">' + slotNames[slot] +
      (item && item.weapon_type ? ' · ' + WEAPON_INFO[item.weapon_type].name : '') + '</span>' +
      (item ? '<div><button class="btn btn-sm btn-ghost" data-unequip="' + slot + '">Tháo</button></div>' : '') +
      '</div>';
  }).join('');
  const rows = Object.keys(inventory).sort().map((itemId) => {
    const item = byId[itemId];
    if (!item) return '';
    const equipped = item.slot && equipment[item.slot] === itemId;
    return '<div class="inv-row"><div class="inv-main">' +
       '<strong class="rarity-' + esc(item.rarity || 'common') + '">' + esc(item.name) +
      (((shop.enhancements || {})[itemId] || 0) ? ' +' + shop.enhancements[itemId] : '') + '</strong> ' +
      '<span class="badge">' + esc(RARITY_LABELS[item.rarity] || 'Xanh lá') + '</span> ' +
      (item.weapon_type ? '<span class="badge gold">' + WEAPON_INFO[item.weapon_type].name + '</span> ' : '') +
      '<span class="badge ok">x' + inventory[itemId] + '</span>' +
      (((shop.bound_inventory || {})[itemId] || 0)
        ? ' <span class="badge bad" title="Đồ khóa: mua shop/quà — không bán được">🔒 Khóa x' +
          (shop.bound_inventory || {})[itemId] + '</span>' : '') +
      ((inventory[itemId] - ((shop.bound_inventory || {})[itemId] || 0)) > 0
        ? ' <span class="badge ok" title="Đồ không khóa: rao bán được trên chợ">Không khóa x' +
          (inventory[itemId] - ((shop.bound_inventory || {})[itemId] || 0)) + '</span>' : '') +
      (equipped ? ' <span class="badge gold">Đang trang bị</span>' : '') +
      '<div class="muted small">' + esc(item.description) + '</div>' +
      (item.stats ? '<div class="item-stats">' + esc(statsLabel(
        ((shop.enhancements || {})[itemId] || 0)
          ? Object.fromEntries(Object.entries(item.stats).map(([k, v]) =>
              [k, Math.round(v * (1 + 0.08 * shop.enhancements[itemId]) * 10) / 10]))
          : item.stats)) + '</div>' : '') +
      (item.heal_pct ? '<div class="item-stats">Hồi ' + item.heal_pct + '% máu — dùng phím Q trong ván</div>' : '') +
      '</div>' +
      (item.kind === 'equipment' && !equipped
        ? (item.weapon_type && currentClassId() && CLASS_INFO[currentClassId()].weapon_type !== item.weapon_type
            ? '<span class="badge bad">Không hợp lớp</span>'
            : '<button class="btn btn-primary btn-sm" data-equip="' + esc(itemId) + '">Trang bị</button>') : '') +
      sellButtonHtml(itemId, item.name + (((shop.enhancements || {})[itemId] || 0)
          ? ' +' + shop.enhancements[itemId] : ''),
        inventory[itemId] - ((shop.bound_inventory || {})[itemId] || 0),
        (shop.enhancements || {})[itemId] || 0,
        equipped && !((shop.bound_inventory || {})[itemId] || 0)
          && inventory[itemId] - ((shop.bound_inventory || {})[itemId] || 0) <= 1
          ? 'Đang trang bị món duy nhất — tháo trước khi bán' : '') +
      '</div>';
  }).join('');
  return '<h3>Đang trang bị</h3><div class="stat-grid">' + equippedSummary + '</div>' + enhancePanelHtml(shop, byId) +
    '<p class="small">Tổng chỉ số trang bị: <span class="item-stats">' +
    esc(statsLabel(Object.fromEntries(Object.entries(stats).filter(([, v]) => v))) || 'chưa có') + '</span></p>' +
    '<h3 style="margin-top:1rem">Túi đồ</h3>' +
    '<p class="muted small">Đồ <strong>KHÔNG KHÓA</strong> (rơi từ boss/tháp/PvP, mua từ chợ) rao bán được ở <strong>Chợ thế giới</strong>. ' +
    'Đồ <strong>🔒 KHÓA</strong> (mua shop, quà điểm danh/sự kiện) không bán được. Dùng bình máu/đập đồ/ấp trứng sẽ tiêu đồ khóa trước.</p>' +
    ((rows + marketMaterialRowsHtml(shop)) ||
      '<p class="empty-note">Túi đồ trống. Mua trang bị ở tab Trang bị & vật phẩm hoặc săn boss để nhặt đồ rơi.</p>');
}


function sellButtonHtml(itemId, displayName, unboundCount, enhancementLevel, blockReason) {
  if (!unboundCount || unboundCount <= 0) {
    return '<span class="muted small" title="Đồ khóa không rao bán được">🔒 Đồ khóa — không bán được</span>';
  }
  if (blockReason) {
    return '<span class="muted small">' + esc(blockReason) + '</span>';
  }
  return '<button class="btn btn-sm" data-sell-item="' + esc(itemId) +
    '" data-sell-name="' + esc(displayName) + '" data-sell-max="' + unboundCount +
    '" data-sell-enh="' + (enhancementLevel || 0) + '">🏪 Rao bán</button>';
}
function marketMaterialRowsHtml(shop) {
  const comp = shop.companions || {};
  const rows = [];
  const eggs = comp.pet_eggs || 0;
  const boundEggs = comp.bound_pet_eggs || 0;
  if (eggs > 0) {
    rows.push('<div class="inv-row"><div class="inv-main">' +
      '<strong class="rarity-epic">🥚 Trứng pet bí ẩn</strong> ' +
      '<span class="badge">Tím</span> <span class="badge ok">x' + eggs + '</span>' +
      (boundEggs ? ' <span class="badge bad">🔒 Khóa x' + boundEggs + '</span>' : '') +
      (eggs - boundEggs > 0 ? ' <span class="badge ok">Không khóa x' + (eggs - boundEggs) + '</span>' : '') +
      '<div class="muted small">Ấp trứng nhận pet ngẫu nhiên. Trứng rơi từ boss là đồ không khóa; trứng mua shop/quà điểm danh là đồ khóa.</div></div>' +
      sellButtonHtml('pet_egg', 'Trứng pet bí ẩn', eggs - boundEggs, 0, '') + '</div>');
  }
  const stones = shop.enhancement_stones || 0;
  const boundStones = shop.bound_enhancement_stones || 0;
  if (stones > 0) {
    rows.push('<div class="inv-row"><div class="inv-main">' +
      '<strong class="rarity-rare">⛏ Đá cường hóa</strong> ' +
      '<span class="badge">Xanh lam</span> <span class="badge ok">x' + fmtNum(stones) + '</span>' +
      (boundStones ? ' <span class="badge bad">🔒 Khóa x' + fmtNum(boundStones) + '</span>' : '') +
      (stones - boundStones > 0 ? ' <span class="badge ok">Không khóa x' + fmtNum(stones - boundStones) + '</span>' : '') +
      '<div class="muted small">Đập trang bị/cánh lên +N. Đá rơi từ boss là đồ không khóa; đá mua shop/quà là đồ khóa. Khi đập đồ, hệ thống tiêu đá khóa trước.</div></div>' +
      sellButtonHtml('enhancement_stone', 'Đá cường hóa', stones - boundStones, 0, '') + '</div>');
  }
  (comp.wings || []).filter((w) => w.owned).forEach((w) => {
    rows.push('<div class="inv-row"><div class="inv-main">' +
      '<strong class="rarity-' + esc(w.rarity || 'common') + '">🪽 ' + esc(w.display_name) + '</strong> ' +
      '<span class="badge">' + esc(RARITY_LABELS[w.rarity] || '') + '</span>' +
      (w.bound ? ' <span class="badge bad">🔒 Khóa</span>' : '') +
      (w.unbound ? ' <span class="badge ok">Không khóa</span>' : '') +
      (w.selected ? ' <span class="badge gold">Đang đeo</span>' : '') +
      '<div class="muted small">' + esc(w.description || '') + '</div>' +
      (w.stats ? '<div class="item-stats">' + esc(statsLabel(w.stats)) + '</div>' : '') +
      '</div>' +
      sellButtonHtml(w.id, w.display_name, w.unbound ? 1 : 0, w.enhancement_level || 0,
        w.selected && !w.bound ? 'Đang đeo cánh này — tháo trước khi bán' : '') +
      '</div>');
  });
  return rows.join('');
}
let enhanceSelection = { itemId: null, stones: 5 };
let lastEnhanceResult = null;
function enhanceChanceRange(currentLevel, stones) {
  const penalty = Math.max(0, currentLevel - 4) * 4;
  return {
    penalty,
    min: Math.max(1, Math.min(95, stones - penalty)),
    max: Math.max(1, Math.min(95, stones * 10 - penalty)),
    expected: Math.max(1, Math.min(95, stones * 5.5 - penalty)),
  };
}
function enhancePanelHtml(shop, byId) {
  const inventory = shop.inventory || {};
  const ownedGear = Object.keys(inventory).filter((id) => byId[id] && byId[id].kind === 'equipment');
  const stones = shop.enhancement_stones || 0;
  if (!ownedGear.length) {
    return '<div class="enhance-box"><h3>🔨 Đập đồ cường hóa</h3>' +
      '<p class="muted small">Chưa có trang bị để đập. Mua trang bị hoặc đi phó bản Săn Boss nhặt đồ và đá cường hóa (đang có ⛏ ' +
      fmtNum(stones) + ' đá).</p></div>';
  }
  if (!ownedGear.includes(enhanceSelection.itemId)) enhanceSelection.itemId = ownedGear[0];
  const item = byId[enhanceSelection.itemId];
  const level = (shop.enhancements || {})[item.id] || 0;
  const useStones = clamp(enhanceSelection.stones || 5, 1, 10);
  const range = enhanceChanceRange(level, useStones);
  const scaled = (lv) => Object.fromEntries(Object.entries(item.stats || {}).map(([k, v]) =>
    [k, Math.round(v * (1 + 0.08 * lv) * 10) / 10]));
  return '<div class="enhance-box"><h3>🔨 Đập đồ cường hóa — đá ⛏ ' + fmtNum(stones) + '</h3>' +
    '<p class="small">Mỗi +1 tăng <strong>8% chỉ số món đồ</strong>, tối đa <strong>+15</strong>. ' +
    'Mỗi đá quay ngẫu nhiên <strong>1–10%</strong> cộng dồn thành tỉ lệ thành công (tối đa 95%); ' +
    'từ +5 trở đi mỗi cấp trừ thêm 4% và thất bại sẽ <strong>tụt 1 cấp</strong> (dưới +5 giữ nguyên). Đá bị tiêu dù thành công hay thất bại. ' +
    'Đá kiếm từ phó bản Săn Boss hoặc mua gói đá bằng kim cương.</p>' +
    '<div class="enhance-controls">' +
    '<select id="enhanceItem" aria-label="Chọn trang bị đập">' + ownedGear.map((id) => {
      const it = byId[id]; const lv = (shop.enhancements || {})[id] || 0;
      return '<option value="' + esc(id) + '"' + (id === item.id ? ' selected' : '') + '>' +
        esc(it.name) + (lv ? ' +' + lv : '') + ' (' + esc(RARITY_LABELS[it.rarity] || '') + ')</option>';
    }).join('') + '</select>' +
    '<label class="small">Số đá: <strong id="enhanceStoneCount">' + useStones + '</strong></label>' +
    '<input type="range" id="enhanceStones" min="1" max="10" step="1" value="' + useStones + '">' +
    '<button class="btn btn-primary" id="btnEnhance"' +
    (level >= 15 || stones < useStones ? ' disabled' : '') + '>Đập lên +' + (level + 1) + '</button></div>' +
    '<p class="small" id="enhancePreview">' +
    (level >= 15 ? '<strong class="rarity-legendary">' + esc(item.name) + ' đã đạt +15 tối đa!</strong>'
      : 'Hiện tại: <strong class="rarity-' + esc(item.rarity || 'common') + '">' + esc(item.name) +
        (level ? ' +' + level : '') + '</strong> · ' + esc(statsLabel(scaled(level))) +
        '<br>Nếu lên +' + (level + 1) + ': ' + esc(statsLabel(scaled(level + 1))) +
        '<br>Tỉ lệ dự kiến với ' + useStones + ' đá: <strong>' + range.min + '–' + range.max + '%</strong>' +
        ' (trung bình ~' + Math.round(range.expected) + '%' +
        (range.penalty ? ', đã trừ ' + range.penalty + '% do cấp cao' : '') + ')' +
        (stones < useStones ? ' · <span class="form-error">Không đủ đá — đi Săn Boss kiếm thêm!</span>' : '')) +
    '</p>' +
    (lastEnhanceResult
      ? '<p class="enhance-result ' + (lastEnhanceResult.success ? 'success' : 'fail') + '">' +
        esc(lastEnhanceResult.text) + '</p>' : '') +
    '</div>';
}
function bindEnhancePanel(root) {
  const select = root.querySelector('#enhanceItem');
  const slider = root.querySelector('#enhanceStones');
  const btn = root.querySelector('#btnEnhance');
  if (!select) return;
  select.onchange = () => { enhanceSelection.itemId = select.value; lastEnhanceResult = null; renderShop(lastShop); };
  if (slider) slider.oninput = () => {
    enhanceSelection.stones = Number(slider.value);
    renderShop(lastShop);
    const fresh = $('enhanceStones');
    if (fresh) fresh.focus();
  };
  if (btn) btn.onclick = async () => {
    btn.disabled = true; btn.textContent = 'Đang đập… 🔨';
    try {
      const data = await api('/api/inventory/enhance', {
        method: 'POST',
        body: { item_id: enhanceSelection.itemId, stones: clamp(enhanceSelection.stones || 5, 1, 10) },
      });
      const r = data.enhancement || {};
      lastEnhanceResult = {
        success: !!r.success,
        text: (r.success ? '🎉 ĐẬP THÀNH CÔNG! ' : '💥 Đập thất bại. ') +
          r.display_name + ' · Đá quay: ' + (r.rolls || []).map((x) => x + '%').join(' + ') +
          ' = tỉ lệ ' + r.chance + '%, quay ra ' + r.success_roll +
          (r.success ? '' : (r.new_level < r.previous_level ? ' · Tụt xuống +' + r.new_level : ' · Giữ nguyên cấp')) +
          ' · Còn ⛏ ' + r.stones_remaining + ' đá',
      };
      if (data.profile && currentUser) { currentUser.profile = data.profile; renderAuthArea(); }
      toast(lastEnhanceResult.text, r.success ? 'success' : 'error');
      loadShopView();
    } catch (e) { toast(e.message, 'error'); btn.disabled = false; }
  };
}
function bindInventoryButtons(root) {
  bindEnhancePanel(root);
  bindSellButtons(root);
  root.querySelectorAll('[data-equip]').forEach((b) => {
    b.onclick = async () => {
      b.disabled = true;
      try {
        const data = await api('/api/inventory/equip', { method: 'POST', body: { item_id: b.dataset.equip } });
        if (data.profile && currentUser) { currentUser.profile = data.profile; renderAuthArea(); }
        toast('Đã trang bị!', 'success');
        loadShopView();
      } catch (e) { toast(e.message, 'error'); b.disabled = false; }
    };
  });
  root.querySelectorAll('[data-unequip]').forEach((b) => {
    b.onclick = async () => {
      b.disabled = true;
      try {
        const data = await api('/api/inventory/unequip', { method: 'POST', body: { slot: b.dataset.unequip } });
        if (data.profile && currentUser) { currentUser.profile = data.profile; renderAuthArea(); }
        toast('Đã tháo trang bị.');
        loadShopView();
      } catch (e) { toast(e.message, 'error'); b.disabled = false; }
    };
  });
}

/* ---------------- Ví / nạp kim cương giả lập ---------------- */
async function loadWalletView() {
  const box = $('walletContent');
  if (!currentUser) { box.innerHTML = loginPromptHtml('Đăng nhập để xem ví kim cương và nạp giả lập.'); return; }
  box.innerHTML = '<p class="muted">Đang tải ví…</p>';
  try {
    renderWallet(await api('/api/wallet'));
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
function renderWallet(wallet) {
  const packages = wallet.packages || [];
  const txs = wallet.transactions || [];
  $('walletContent').innerHTML =
    '<div class="panel"><div class="panel-head"><h2>Ví kim cương</h2>' +
    '<span>Kim cương: <span class="gem-text" style="font-size:1.3rem">◆ ' + fmtNum(wallet.gems) + '</span>' +
    ' · Vàng: <span class="gold-text">' + fmtNum(wallet.bank_gold) + '</span></span></div>' +
    '<div class="demo-banner">Nạp giả lập (demo) — không thu tiền thật, không có cổng thanh toán. ' +
    'Bấm nạp là kim cương vào ví ngay để mua skin/hiệu ứng/trang bị.</div>' +
    '<div class="wallet-packages">' + packages.map((pkg) =>
      '<div class="shop-card wallet-card"><h4>' + esc(pkg.name) + '</h4>' +
      '<div class="pkg-gems">◆ ' + fmtNum(pkg.gems + pkg.bonus_gems) + '</div>' +
      '<p>' + fmtNum(pkg.gems) + ' kim cương' +
      (pkg.bonus_gems ? ' + <strong>tặng ' + fmtNum(pkg.bonus_gems) + '</strong>' : '') + '</p>' +
      '<div class="pkg-price">' + fmtNum(pkg.price_vnd) + 'đ <span class="muted small">(giả lập)</span></div>' +
      '<button class="btn btn-primary" data-topup="' + esc(pkg.id) + '">Nạp giả lập</button></div>').join('') +
    '</div></div>' +
    '<div class="panel"><h3>Lịch sử nạp giả lập</h3>' +
    (txs.length
      ? '<div class="table-wrap"><table><thead><tr><th>Thời gian</th><th>Gói</th><th>Giá hiển thị</th><th>Kim cương nhận</th><th>Loại</th></tr></thead><tbody>' +
        txs.map((tx) => '<tr><td>' + esc(fmtDate(tx.created_at)) + '</td><td>' + esc(tx.package_name || tx.package_id) +
          '</td><td>' + fmtNum(tx.price_vnd) + 'đ</td><td class="gem-text">◆ +' + fmtNum(tx.gems) +
          '</td><td><span class="badge">Giả lập</span></td></tr>').join('') + '</tbody></table></div>'
      : '<p class="empty-note">Chưa có giao dịch nạp giả lập nào.</p>') +
    '</div>';
  $('walletContent').querySelectorAll('[data-topup]').forEach((b) => {
    b.onclick = async () => {
      const pkg = packages.find((x) => x.id === b.dataset.topup);
      if (!pkg) return;
      if (!window.confirm('Nạp giả lập gói "' + pkg.name + '" (' + fmtNum(pkg.price_vnd) +
          'đ hiển thị)? Đây là demo — KHÔNG thu tiền thật. Bạn sẽ nhận ◆ ' +
          fmtNum(pkg.gems + pkg.bonus_gems) + ' kim cương.')) return;
      b.disabled = true; b.textContent = 'Đang nạp…';
      try {
        const data = await api('/api/wallet/topup', {
          method: 'POST',
          body: {
            package_id: pkg.id,
            idempotency_key: (typeof crypto !== 'undefined' && crypto.randomUUID)
              ? crypto.randomUUID() : 'topup-' + Date.now() + '-' + Math.random().toString(16).slice(2),
          },
        });
        if (data.profile && currentUser) { currentUser.profile = data.profile; renderAuthArea(); }
        toast('Nạp giả lập thành công: +◆ ' + fmtNum(pkg.gems + pkg.bonus_gems) + ' kim cương!', 'success');
        if (data.wallet) renderWallet(data.wallet); else loadWalletView();
      } catch (e) { toast(e.message, 'error'); b.disabled = false; b.textContent = 'Nạp giả lập'; }
    };
  });
}

/* ---------------- Nhiệm vụ ---------------- */
async function loadQuestsView() {
  const box = $('questsContent');
  if (!currentUser) { box.innerHTML = loginPromptHtml('Đăng nhập để nhận thưởng hằng ngày và hoàn thành nhiệm vụ.'); return; }
  box.innerHTML = '<p class="muted">Đang tải nhiệm vụ…</p>';
  try {
    renderQuests(await api('/api/daily'));
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
function renderQuests(daily) {
  const quests = daily.quests || [];
  $('questsContent').innerHTML =
    '<div class="panel"><div class="panel-head"><div><h2>Thưởng hằng ngày</h2>' +
    '<p class="muted small">Chuỗi đăng nhập: <strong>' + fmtNum(daily.streak || 0) + ' ngày</strong></p></div>' +
    '<button class="btn btn-primary" id="btnClaimDaily"' + (daily.can_claim ? '' : ' disabled') + '>' +
    (daily.can_claim ? 'Nhận thưởng hôm nay' : 'Đã nhận hôm nay') + '</button></div></div>' +
    '<div class="panel"><h3>Nhiệm vụ</h3>' +
    (quests.length ? quests.map((q) => {
      const pct = q.target > 0 ? clamp(Math.round((q.progress / q.target) * 100), 0, 100) : 0;
      let action;
      if (q.claimed) action = '<span class="badge ok">Đã nhận</span>';
      else if (q.completed) action = '<button class="btn btn-primary btn-sm" data-claim-quest="' + esc(q.id) + '">Nhận ' + fmtNum(q.reward_gold) + ' vàng</button>';
      else action = '<span class="badge">Đang làm</span>';
      return '<div class="quest-row"><div class="quest-main"><strong>' + esc(q.title) + '</strong>' +
        '<div class="progress" style="margin:.45rem 0"><div style="width:' + pct + '%"></div></div>' +
        '<span class="muted small">Tiến độ ' + fmtNum(q.progress) + '/' + fmtNum(q.target) +
        ' · Thưởng <span class="gold-text">' + fmtNum(q.reward_gold) + ' vàng</span></span></div>' + action + '</div>';
    }).join('') : '<p class="empty-note">Hôm nay chưa có nhiệm vụ nào.</p>') + '</div>';
  const claimBtn = $('btnClaimDaily');
  if (claimBtn) claimBtn.onclick = async () => {
    claimBtn.disabled = true; claimBtn.textContent = 'Đang nhận…';
    try {
      const data = await api('/api/daily/claim', { method: 'POST' });
      if (data.profile && currentUser) { currentUser.profile = data.profile; renderAuthArea(); }
      toast('Đã nhận ' + fmtNum(data.reward_gold) + ' vàng thưởng hằng ngày!', 'success');
      if (data.daily) renderQuests(data.daily); else loadQuestsView();
    } catch (e) { toast(e.message, 'error'); loadQuestsView(); }
  };
  $('questsContent').querySelectorAll('[data-claim-quest]').forEach((b) => {
    b.onclick = async () => {
      b.disabled = true; b.textContent = 'Đang nhận…';
      try {
        const data = await api('/api/quests/' + encodeURIComponent(b.dataset.claimQuest) + '/claim', { method: 'POST' });
        if (data.profile && currentUser) { currentUser.profile = data.profile; renderAuthArea(); }
        toast('Đã nhận ' + fmtNum(data.reward_gold) + ' vàng từ nhiệm vụ!', 'success');
        if (data.daily) renderQuests(data.daily); else loadQuestsView();
      } catch (e) { toast(e.message, 'error'); loadQuestsView(); }
    };
  });
}

/* ---------------- Chợ thế giới ---------------- */
let marketState = { q: '', category: '', rarity: '', currency: '', sort: 'newest', page: 1 };
let marketData = null;
let marketMine = null;
let marketSellTarget = null;

function marketCurrencyLabel(currency, amount) {
  return currency === 'gems'
    ? '<span class="gem-text">◆ ' + fmtNum(amount) + ' kim cương</span>'
    : '<span class="gold-text">' + fmtNum(amount) + ' vàng</span>';
}
function marketTimeLeft(seconds) {
  if (seconds == null) return '';
  if (seconds <= 0) return 'đã hết hạn';
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  if (days > 0) return 'còn ' + days + ' ngày ' + hours + ' giờ';
  if (hours > 0) return 'còn ' + hours + ' giờ ' + mins + ' phút';
  return 'còn ' + Math.max(1, mins) + ' phút';
}
async function loadMarketView() {
  const box = $('marketContent');
  box.innerHTML = '<p class="muted">Đang tải chợ thế giới…</p>';
  const params = new URLSearchParams({
    q: marketState.q, category: marketState.category, rarity: marketState.rarity,
    currency: marketState.currency, sort: marketState.sort,
    page: String(marketState.page), page_size: '24',
  });
  try {
    marketData = await api('/api/market?' + params.toString());
    marketMine = null;
    if (currentUser) {
      try { marketMine = await api('/api/market/mine'); } catch (e) { marketMine = null; }
    }
    renderMarket();
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
function marketListingCard(listing) {
  const item = listing.item || {};
  const rarity = item.rarity || 'common';
  const mine = listing.is_mine;
  const qtyInput = listing.quantity > 1 && !mine
    ? '<label class="muted small">Số lượng mua <input class="mini-input" type="number" min="1" max="' +
      listing.quantity + '" value="' + listing.quantity + '" id="marketQty-' + listing.id + '"></label>'
    : '';
  let action;
  if (mine) {
    action = '<span class="badge gold">Tin của bạn</span>' +
      '<button class="btn btn-sm btn-danger" data-market-cancel="' + listing.id + '">Hủy rao (trả đồ về túi)</button>';
  } else if (!currentUser) {
    action = '<button class="btn btn-primary" data-open-auth="login">Đăng nhập để mua</button>';
  } else {
    action = qtyInput + '<button class="btn btn-primary" data-market-buy="' + listing.id + '">Mua · ' +
      marketCurrencyLabel(listing.currency, listing.total_price) + '</button>';
  }
  return '<div class="shop-card rarity-border-' + esc(rarity) + '">' +
    '<div class="btn-row"><span class="badge rarity-' + esc(rarity) + '">' +
    esc(item.rarity_label || rarity) + '</span>' +
    '<span class="badge gold">' + esc(listing.category_label || '') + '</span>' +
    '<span class="badge ok">Không khóa</span>' +
    (listing.enhancement_level ? '<span class="badge gold">+' + listing.enhancement_level + '</span>' : '') +
    '<span class="badge">x' + fmtNum(listing.quantity) + '</span></div>' +
    '<h4 class="rarity-' + esc(rarity) + '">' + esc(item.icon || '📦') + ' ' + esc(listing.display_name) + '</h4>' +
    '<p>' + esc(item.description || '') + '</p>' +
    (item.stats && Object.keys(item.stats).length
      ? '<div class="item-stats">' + esc(statsLabel(item.stats)) + '</div>' : '') +
    (item.heal_pct ? '<div class="item-stats">Hồi ' + item.heal_pct + '% máu (phím Q trong ván)</div>' : '') +
    '<div class="small">Đơn giá: <strong>' + marketCurrencyLabel(listing.currency, listing.unit_price) +
    '</strong>/món · Cả lô: <strong>' + marketCurrencyLabel(listing.currency, listing.total_price) + '</strong></div>' +
    '<div class="muted small">Người bán: <strong>' + esc(listing.seller.display_name || listing.seller.username) +
    '</strong> @' + esc(listing.seller.username) + (listing.seller.is_demo ? ' (demo)' : '') +
    ' · ' + esc(marketTimeLeft(listing.seconds_remaining)) + '</div>' +
    action + '</div>';
}
function renderMarket() {
  const data = marketData;
  if (!data) return;
  const meta = data.meta || {};
  const balances = data.balances;
  const categories = meta.categories || [];
  const filterHtml =
    '<div class="inline-form market-filters">' +
    '<label class="field">Tìm theo tên<input type="search" id="marketQ" placeholder="vd: Kiếm của Vua…" value="' + esc(marketState.q) + '"></label>' +
    '<label class="field">Loại đồ<select id="marketCategory"><option value="">Tất cả</option>' +
    categories.map((c) => '<option value="' + esc(c.id) + '"' +
      (marketState.category === c.id ? ' selected' : '') + '>' + esc(c.label) + '</option>').join('') + '</select></label>' +
    '<label class="field">Phẩm chất<select id="marketRarity"><option value="">Tất cả</option>' +
    [['common', 'Xanh lá'], ['rare', 'Xanh lam'], ['epic', 'Tím'], ['legendary', 'Vàng']]
      .map(([id, label]) => '<option value="' + id + '"' +
        (marketState.rarity === id ? ' selected' : '') + '>' + label + '</option>').join('') + '</select></label>' +
    '<label class="field">Tiền tệ<select id="marketCurrency"><option value="">Tất cả</option>' +
    '<option value="gold"' + (marketState.currency === 'gold' ? ' selected' : '') + '>Vàng</option>' +
    '<option value="gems"' + (marketState.currency === 'gems' ? ' selected' : '') + '>Kim cương ◆</option></select></label>' +
    '<label class="field">Sắp xếp<select id="marketSort">' +
    [['newest', 'Mới nhất'], ['price_asc', 'Đơn giá tăng dần'], ['price_desc', 'Đơn giá giảm dần']]
      .map(([id, label]) => '<option value="' + id + '"' +
        (marketState.sort === id ? ' selected' : '') + '>' + label + '</option>').join('') + '</select></label>' +
    '<button class="btn btn-primary" id="btnMarketFilter">Lọc</button>' +
    '<button class="btn" id="btnMarketRefresh">Làm mới</button></div>';

  let mineHtml = '';
  if (currentUser && marketMine) {
    const myListings = marketMine.listings || [];
    const history = marketMine.history || [];
    mineHtml = '<div class="panel" style="margin-top:1rem"><h3>Tin rao của tôi (' +
      myListings.length + '/' + (meta.max_active_listings || 20) + ')</h3>' +
      (myListings.length
        ? '<div class="cards-grid">' + myListings.map(marketListingCard).join('') + '</div>'
        : '<p class="muted small">Chưa có tin rao nào. Vào Cửa hàng → Túi đồ, bấm "Rao bán" ở món đồ không khóa muốn bán.</p>') +
      '<h3 style="margin-top:1rem">Lịch sử mua/bán của tôi</h3>' +
      (history.length
        ? '<div class="table-wrap"><table><thead><tr><th>Thời gian</th><th>Loại</th><th>Đồ</th>' +
          '<th>Đối tác</th><th>Tổng giá</th><th>Phí chợ</th><th>Người bán nhận</th></tr></thead><tbody>' +
          history.map((tx) => '<tr><td>' + esc(fmtDate(tx.created_at)) + '</td>' +
            '<td>' + (tx.role === 'bought' ? '<span class="badge ok">Đã mua</span>' : '<span class="badge gold">Đã bán</span>') + '</td>' +
            '<td><strong>' + esc(tx.display_name) + '</strong> x' + fmtNum(tx.quantity) + '</td>' +
            '<td>' + esc(tx.role === 'bought'
              ? (tx.seller.display_name || tx.seller.username)
              : (tx.buyer.display_name || tx.buyer.username)) + '</td>' +
            '<td>' + marketCurrencyLabel(tx.currency, tx.total_price) + '</td>' +
            '<td>' + marketCurrencyLabel(tx.currency, tx.fee) + '</td>' +
            '<td>' + marketCurrencyLabel(tx.currency, tx.seller_received) + '</td></tr>').join('') +
          '</tbody></table></div>'
        : '<p class="muted small">Chưa có giao dịch nào.</p>') + '</div>';
  }

  $('marketContent').innerHTML =
    '<div class="panel"><div class="panel-head"><h2>🏪 Chợ thế giới</h2>' +
    (balances
      ? '<span>Vàng: <span class="gold-text" style="font-size:1.15rem">' + fmtNum(balances.bank_gold) + '</span>' +
        ' · Kim cương: <span class="gem-text" style="font-size:1.15rem">◆ ' + fmtNum(balances.gems) + '</span></span>'
      : '<span class="muted small">Khách xem chợ được — đăng nhập để mua/bán.</span>') +
    '</div>' +
    '<p class="muted small">Chỉ đồ <strong>KHÔNG KHÓA</strong> mới rao bán được: đồ rơi từ săn boss/tháp/PvP/boss bang/boss thế giới và đồ mua từ chợ (mua xong vẫn không khóa, bán lại được). ' +
    'Đồ <strong>KHÓA</strong> mua trong shop, quà điểm danh/sự kiện và đồ seed không bán được. ' +
    'Giá hiển thị là <strong>đơn giá mỗi món</strong>; mua một phần số lượng được. Phí chợ <strong>' + (meta.fee_pct || 5) +
    '%</strong> trừ vào tiền người bán. Tin hết hạn sau <strong>' + (meta.listing_days || 7) +
    ' ngày</strong>, đồ tự trả về túi người bán. Cấp đập +N đi kèm tin: người mua nhận cấp cao hơn giữa cấp của tin và cấp đã có.</p>' +
    filterHtml +
    '<p class="muted small" style="margin:.6rem 0">Có <strong>' + fmtNum(data.total) + '</strong> tin rao · Trang ' +
    data.page + '/' + data.pages + '</p>' +
    ((data.listings || []).length
      ? '<div class="cards-grid">' + data.listings.map(marketListingCard).join('') + '</div>'
      : '<p class="empty-note">Không có tin rao nào khớp bộ lọc.</p>') +
    '<div class="btn-row center" style="margin-top:1rem">' +
    '<button class="btn" id="btnMarketPrev"' + (data.page <= 1 ? ' disabled' : '') + '>← Trang trước</button>' +
    '<button class="btn" id="btnMarketNext"' + (data.page >= data.pages ? ' disabled' : '') + '>Trang sau →</button></div>' +
    '</div>' + mineHtml;

  const applyFilters = () => {
    marketState = {
      q: $('marketQ').value.trim(), category: $('marketCategory').value,
      rarity: $('marketRarity').value, currency: $('marketCurrency').value,
      sort: $('marketSort').value, page: 1,
    };
    loadMarketView();
  };
  $('btnMarketFilter').onclick = applyFilters;
  $('marketQ').addEventListener('keydown', (e) => { if (e.key === 'Enter') applyFilters(); });
  ['marketCategory', 'marketRarity', 'marketCurrency', 'marketSort'].forEach((id) => {
    $(id).onchange = applyFilters;
  });
  $('btnMarketRefresh').onclick = loadMarketView;
  const prev = $('btnMarketPrev'), next = $('btnMarketNext');
  if (prev) prev.onclick = () => { marketState.page = Math.max(1, marketState.page - 1); loadMarketView(); };
  if (next) next.onclick = () => { marketState.page += 1; loadMarketView(); };

  const root = $('marketContent');
  root.querySelectorAll('[data-market-buy]').forEach((b) => {
    b.onclick = async () => {
      const listing = (marketData.listings || []).find((l) => String(l.id) === String(b.dataset.marketBuy));
      if (!listing) return;
      const qtyInput = $('marketQty-' + listing.id);
      const qty = qtyInput ? clamp(Number(qtyInput.value) || listing.quantity, 1, listing.quantity)
        : listing.quantity;
      const total = listing.unit_price * qty;
      const balance = listing.currency === 'gems'
        ? ((currentUser.profile || {}).gems || 0)
        : ((currentUser.profile || {}).bank_gold || 0);
      const currencyName = listing.currency === 'gems' ? 'kim cương' : 'vàng';
      if (!window.confirm('Mua ' + listing.display_name + ' x' + qty + ' với giá ' +
        fmtNum(total) + ' ' + currencyName + '?\nSố dư sau khi mua: ' +
        fmtNum(balance - total) + ' ' + currencyName +
        '.\nĐồ nhận được là đồ KHÔNG KHÓA (bán lại được).')) return;
      b.disabled = true; const old = b.innerHTML; b.textContent = 'Đang giao dịch…';
      try {
        const res = await api('/api/market/listings/' + listing.id + '/buy',
          { method: 'POST', body: { quantity: qty } });
        if (res.profile && currentUser) { currentUser.profile = res.profile; renderAuthArea(); }
        toast('Mua thành công ' + listing.display_name + ' x' + qty + '!', 'success');
        loadMarketView();
      } catch (e) { toast(e.message, 'error'); b.disabled = false; b.innerHTML = old; }
    };
  });
  root.querySelectorAll('[data-market-cancel]').forEach((b) => {
    b.onclick = async () => {
      if (!window.confirm('Hủy tin rao này? Đồ ký gửi sẽ trả về túi của bạn.')) return;
      b.disabled = true;
      try {
        const res = await api('/api/market/listings/' + b.dataset.marketCancel, { method: 'DELETE' });
        if (res.profile && currentUser) { currentUser.profile = res.profile; renderAuthArea(); }
        toast('Đã hủy tin rao, đồ đã trả về túi.', 'success');
        loadMarketView();
      } catch (e) { toast(e.message, 'error'); b.disabled = false; }
    };
  });
}

/* ---- Form rao bán (mở từ Túi đồ / tab Pet·Cưỡi·Cánh) ---- */
function openSellForm(itemId, displayName, maxQty, enhancementLevel) {
  if (!currentUser) { openAuth('login'); return; }
  marketSellTarget = { itemId, displayName, maxQty: Math.max(0, Number(maxQty) || 0),
    enhancementLevel: Number(enhancementLevel) || 0 };
  $('marketSellItem').innerHTML = 'Đồ rao bán: <strong>' + esc(displayName) + '</strong>' +
    ' · Có <strong>' + fmtNum(marketSellTarget.maxQty) + '</strong> món KHÔNG KHÓA bán được' +
    (marketSellTarget.enhancementLevel
      ? ' · Cấp đập +' + marketSellTarget.enhancementLevel + ' đi kèm tin' : '');
  const qtyInput = $('marketSellQty');
  qtyInput.max = String(Math.max(1, marketSellTarget.maxQty));
  qtyInput.value = '1';
  $('marketSellError').classList.add('hidden');
  updateSellPreview();
  $('marketSellModal').classList.remove('hidden');
  $('marketSellPrice').focus();
}
function closeSellForm() { $('marketSellModal').classList.add('hidden'); }
function updateSellPreview() {
  const qty = Math.max(0, Number($('marketSellQty').value) || 0);
  const price = Math.max(0, Number($('marketSellPrice').value) || 0);
  const currency = $('marketSellCurrency').value;
  const total = qty * price;
  const fee = Math.floor(total * 5 / 100);
  $('marketSellPreview').innerHTML = 'Tổng giá cả lô: <strong>' +
    marketCurrencyLabel(currency, total) + '</strong> · Phí chợ 5%: ' +
    marketCurrencyLabel(currency, fee) + ' · Bạn nhận khi bán hết: <strong>' +
    marketCurrencyLabel(currency, total - fee) + '</strong>';
}
function bindSellButtons(root) {
  root.querySelectorAll('[data-sell-item]').forEach((b) => {
    b.onclick = () => openSellForm(b.dataset.sellItem, b.dataset.sellName,
      Number(b.dataset.sellMax) || 0, Number(b.dataset.sellEnh) || 0);
  });
}
(function initSellForm() {
  const modal = $('marketSellModal');
  if (!modal) return;
  $('marketSellClose').onclick = closeSellForm;
  modal.addEventListener('click', (e) => { if (e.target === modal) closeSellForm(); });
  ['marketSellQty', 'marketSellPrice', 'marketSellCurrency'].forEach((id) => {
    $(id).addEventListener('input', updateSellPreview);
    $(id).addEventListener('change', updateSellPreview);
  });
  $('marketSellForm').onsubmit = async (ev) => {
    ev.preventDefault();
    if (!marketSellTarget) return;
    const qty = Number($('marketSellQty').value) || 0;
    const price = Number($('marketSellPrice').value) || 0;
    const currency = $('marketSellCurrency').value;
    const errBox = $('marketSellError');
    errBox.classList.add('hidden');
    if (qty < 1 || qty > marketSellTarget.maxQty) {
      errBox.textContent = 'Số lượng phải từ 1 đến ' + marketSellTarget.maxQty + ' (phần không khóa).';
      errBox.classList.remove('hidden'); return;
    }
    if (price < 1) {
      errBox.textContent = 'Đơn giá phải lớn hơn 0.';
      errBox.classList.remove('hidden'); return;
    }
    const btn = $('marketSellSubmit');
    btn.disabled = true; btn.textContent = 'Đang đăng rao…';
    try {
      const res = await api('/api/market/listings', {
        method: 'POST',
        body: { item_id: marketSellTarget.itemId, quantity: qty,
          currency, unit_price: price },
      });
      if (res.profile && currentUser) { currentUser.profile = res.profile; renderAuthArea(); }
      closeSellForm();
      toast('Đã đăng rao bán ' + marketSellTarget.displayName + ' x' + qty +
        ' lên chợ thế giới!', 'success');
      if (currentView === 'shop') loadShopView();
      else if (currentView === 'companions') loadCompanionsView();
      else if (currentView === 'market') loadMarketView();
    } catch (e) {
      errBox.textContent = e.message; errBox.classList.remove('hidden');
    } finally {
      btn.disabled = false; btn.textContent = 'Đăng rao bán';
    }
  };
})();

/* ---------------- Admin ---------------- */
async function loadAdminView() {
  const box = $('adminContent');
  if (!currentUser || currentUser.role !== 'admin') {
    box.innerHTML = '<div class="panel login-prompt"><h2>Khu vực admin</h2>' +
      '<p class="muted">Chỉ tài khoản admin mới truy cập được trang này.</p></div>';
    return;
  }
  box.innerHTML =
    '<div class="panel"><div class="panel-head"><h2>Bảng điều khiển admin</h2>' +
    '<button class="btn" id="btnAdminRefresh">Làm mới tất cả</button></div>' +
    '<div id="adminDashboard"><p class="muted">Đang tải thống kê…</p></div></div>' +

    '<div class="panel"><h3>Người dùng</h3>' +
    '<div class="inline-form" style="margin-bottom:.8rem">' +
    '<label class="field">Tìm kiếm<input type="search" id="adminUserQ" placeholder="Tên, username, email…"></label>' +
    '<label class="field">Vai trò<select id="adminUserRole"><option value="">Tất cả</option>' +
    '<option value="player">player</option><option value="admin">admin</option></select></label>' +
    '<label class="field">Trạng thái<select id="adminUserStatus"><option value="">Tất cả</option>' +
    '<option value="active">Đang hoạt động</option><option value="banned">Đã khóa</option></select></label>' +
    '<button class="btn btn-primary" id="btnAdminUserSearch">Lọc</button></div>' +
    '<div id="adminUsers"><p class="muted">Đang tải người dùng…</p></div></div>' +

    '<div class="grid-2"><div class="panel"><h3>Cấu hình game</h3><div id="adminConfig"><p class="muted">Đang tải…</p></div></div>' +
    '<div class="panel"><h3>Thông báo hệ thống</h3>' +
    '<form id="annForm"><label class="field">Tiêu đề<input type="text" id="annTitle" maxlength="120" required></label>' +
    '<label class="field">Nội dung<textarea id="annBody" rows="3" maxlength="1000" required></textarea></label>' +
    '<label class="field" style="flex-direction:row;align-items:center;gap:.5rem;font-weight:400">' +
    '<input type="checkbox" id="annActive" checked> Hiển thị ngay</label>' +
    '<button class="btn btn-primary" type="submit" id="btnAnnCreate">Đăng thông báo</button></form>' +
    '<div id="adminAnnouncements" style="margin-top:1rem"><p class="muted">Đang tải…</p></div></div></div>' +

    '<div class="panel"><h3>Chợ thế giới — tin rao đang active</h3><div id="adminMarket"><p class="muted">Đang tải…</p></div></div>' +
    '<div class="panel"><h3>Ván đấu gần đây</h3><div id="adminRuns"><p class="muted">Đang tải…</p></div></div>' +
    '<div class="panel"><h3>Nhật ký kiểm toán (audit)</h3><div id="adminAudit"><p class="muted">Đang tải…</p></div></div>';

  $('btnAdminRefresh').onclick = loadAdminView;
  $('btnAdminUserSearch').onclick = loadAdminUsers;
  $('adminUserQ').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadAdminUsers(); });
  $('annForm').onsubmit = async (ev) => {
    ev.preventDefault();
    const btn = $('btnAnnCreate'); btn.disabled = true;
    try {
      await api('/api/admin/announcements', {
        method: 'POST',
        body: { title: $('annTitle').value.trim(), body: $('annBody').value.trim(), active: $('annActive').checked },
      });
      toast('Đã đăng thông báo.', 'success');
      $('annTitle').value = ''; $('annBody').value = '';
      loadAdminAnnouncements(); loadAnnouncements();
    } catch (e) { toast(e.message, 'error'); }
    btn.disabled = false;
  };
  loadAdminDashboard(); loadAdminUsers(); loadAdminConfig();
  loadAdminAnnouncements(); loadAdminRuns(); loadAdminAudit(); loadAdminMarket();
}
async function loadAdminDashboard() {
  const box = $('adminDashboard'); if (!box) return;
  try {
    const data = await api('/api/admin/dashboard');
    const s = data.stats || {};
    const stat = (num, name) => '<div class="stat-box"><span class="stat-num">' + esc(num) + '</span><span class="stat-name">' + esc(name) + '</span></div>';
    box.innerHTML = '<div class="admin-grid">' +
      stat(fmtNum(s.total_users), 'Tổng người dùng') + stat(fmtNum(s.active_users), 'Đang hoạt động') +
      stat(fmtNum(s.banned_users), 'Đã khóa') + stat(fmtNum(s.total_runs), 'Tổng ván') +
      stat(fmtNum(Math.round(s.avg_score || 0)), 'Điểm trung bình') +
      stat(Number(s.avg_wave || 0).toFixed(1), 'Wave trung bình') +
      stat(fmtNum(s.total_bank_gold), 'Vàng ngân hàng') + '</div>' +
      '<div class="grid-2" style="margin-top:1rem"><div><h3>Người dùng mới</h3>' +
      ((data.recent_users || []).length
        ? '<ul class="guide-list">' + data.recent_users.map((u) => '<li><strong>' + esc(u.display_name || u.username) +
          '</strong> <span class="muted small">@' + esc(u.username) + ' · ' + esc(fmtDate(u.created_at)) + '</span></li>').join('') + '</ul>'
        : '<p class="muted small">Chưa có người dùng.</p>') + '</div>' +
      '<div><h3>Ván mới nhất</h3>' +
      ((data.recent_runs || []).length
        ? '<ul class="guide-list">' + data.recent_runs.map((r) => '<li><strong>' + fmtNum(r.score) + ' điểm</strong> ' +
          '<span class="muted small">wave ' + fmtNum(r.wave) + ' · ' + esc(r.username || '') + ' · ' + esc(fmtDate(r.created_at)) + '</span></li>').join('') + '</ul>'
        : '<p class="muted small">Chưa có ván đấu.</p>') + '</div></div>';
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
async function loadAdminUsers() {
  const box = $('adminUsers'); if (!box) return;
  box.innerHTML = '<p class="muted">Đang tải người dùng…</p>';
  const q = $('adminUserQ') ? $('adminUserQ').value.trim() : '';
  const role = $('adminUserRole') ? $('adminUserRole').value : '';
  const status = $('adminUserStatus') ? $('adminUserStatus').value : '';
  try {
    const data = await api('/api/admin/users?q=' + encodeURIComponent(q) +
      '&role=' + encodeURIComponent(role) + '&status=' + encodeURIComponent(status));
    const users = data.users || [];
    if (!users.length) { box.innerHTML = '<p class="empty-note">Không tìm thấy người dùng nào.</p>'; return; }
    box.innerHTML = '<div class="table-wrap"><table><thead><tr><th>Người chơi</th><th>Vàng NH</th><th>Cấp</th>' +
      '<th>Vai trò</th><th>Trạng thái</th><th>Thao tác</th></tr></thead><tbody>' +
      users.map((u) => {
        const p = u.profile || {};
        return '<tr data-user-row="' + esc(u.id) + '">' +
          '<td><span class="user-chip"><span class="avatar-dot" style="background:' + esc(u.avatar_color || '#e8b93e') +
          ';width:26px;height:26px;font-size:.8rem">' + avatarInitial(u) + '</span><span><strong>' +
          esc(u.display_name || u.username) + '</strong><br><span class="muted small">@' + esc(u.username) + ' · ' + esc(u.email) + '</span></span></span></td>' +
          '<td><input class="mini-input" type="number" min="0" data-f="bank_gold" value="' + esc(p.bank_gold || 0) + '"></td>' +
          '<td><input class="mini-input" type="number" min="1" data-f="level" value="' + esc(p.level || 1) + '"></td>' +
          '<td><select class="mini-input" data-f="role">' +
          '<option value="player"' + (u.role !== 'admin' ? ' selected' : '') + '>player</option>' +
          '<option value="admin"' + (u.role === 'admin' ? ' selected' : '') + '>admin</option></select></td>' +
          '<td>' + (u.is_banned ? '<span class="badge bad">Đã khóa</span>' : '<span class="badge ok">Hoạt động</span>') +
          (u.is_demo ? ' <span class="badge">Demo</span>' : '') + '</td>' +
          '<td><div class="btn-row">' +
          '<button class="btn btn-sm" data-act="save">Lưu</button>' +
          '<button class="btn btn-sm" data-act="ban">' + (u.is_banned ? 'Mở khóa' : 'Khóa') + '</button>' +
          '<button class="btn btn-sm" data-act="reset">Reset</button>' +
          '<button class="btn btn-sm btn-danger" data-act="delete">Xóa</button>' +
          '</div></td></tr>';
      }).join('') + '</tbody></table></div>';
    box.querySelectorAll('[data-user-row]').forEach((row) => {
      const id = row.dataset.userRow;
      const user = users.find((u) => String(u.id) === String(id));
      row.querySelectorAll('[data-act]').forEach((btn) => {
        btn.onclick = async () => {
          const act = btn.dataset.act;
          const name = user ? (user.display_name || user.username) : id;
          if (act === 'delete' && !confirm('Xóa vĩnh viễn người dùng "' + name + '"? Hành động này không hoàn tác được.')) return;
          if (act === 'reset' && !confirm('Reset tiến trình của "' + name + '" về ban đầu?')) return;
          if (act === 'ban' && !confirm((user.is_banned ? 'Mở khóa' : 'Khóa') + ' tài khoản "' + name + '"?')) return;
          btn.disabled = true;
          try {
            if (act === 'save') {
              await api('/api/admin/users/' + encodeURIComponent(id), {
                method: 'PATCH',
                body: {
                  bank_gold: Number(row.querySelector('[data-f="bank_gold"]').value) || 0,
                  level: Number(row.querySelector('[data-f="level"]').value) || 1,
                  role: row.querySelector('[data-f="role"]').value,
                },
              });
              toast('Đã cập nhật ' + name + '.', 'success');
            } else if (act === 'ban') {
              await api('/api/admin/users/' + encodeURIComponent(id) + '/ban', { method: 'POST', body: { banned: !user.is_banned } });
              toast(user.is_banned ? 'Đã mở khóa ' + name + '.' : 'Đã khóa ' + name + '.', 'success');
            } else if (act === 'reset') {
              await api('/api/admin/users/' + encodeURIComponent(id) + '/reset', { method: 'POST' });
              toast('Đã reset tiến trình của ' + name + '.', 'success');
            } else if (act === 'delete') {
              await api('/api/admin/users/' + encodeURIComponent(id), { method: 'DELETE' });
              toast('Đã xóa người dùng ' + name + '.', 'success');
            }
            loadAdminUsers(); loadAdminDashboard(); loadAdminAudit();
            if (currentUser && String(currentUser.id) === String(id)) refreshMe();
          } catch (e) { toast(e.message, 'error'); btn.disabled = false; }
        };
      });
    });
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}

async function loadAdminMarket() {
  const box = $('adminMarket'); if (!box) return;
  try {
    const data = await api('/api/admin/market');
    const listings = data.listings || [];
    const txs = data.transactions || [];
    box.innerHTML =
      (listings.length
        ? '<div class="table-wrap"><table><thead><tr><th>Đồ</th><th>Người bán</th><th>Số lượng</th>' +
          '<th>Đơn giá</th><th>Còn lại</th><th></th></tr></thead><tbody>' +
          listings.map((l) => '<tr><td><strong class="rarity-' + esc((l.item || {}).rarity || 'common') + '">' +
            esc((l.item || {}).icon || '📦') + ' ' + esc(l.display_name) + '</strong>' +
            '<br><span class="muted small">' + esc(l.category_label || '') + ' · ' +
            esc((l.item || {}).rarity_label || '') + '</span></td>' +
            '<td>' + esc(l.seller.display_name || l.seller.username) +
            '<br><span class="muted small">@' + esc(l.seller.username) + '</span></td>' +
            '<td>x' + fmtNum(l.quantity) + '</td>' +
            '<td>' + marketCurrencyLabel(l.currency, l.unit_price) + '</td>' +
            '<td>' + esc(marketTimeLeft(l.seconds_remaining)) + '</td>' +
            '<td><button class="btn btn-sm btn-danger" data-admin-market-del="' + l.id +
            '">Gỡ tin (trả đồ)</button></td></tr>').join('') +
          '</tbody></table></div>'
        : '<p class="empty-note">Không có tin rao nào đang active.</p>') +
      '<h4 style="margin:.8rem 0 .4rem">Giao dịch gần đây</h4>' +
      (txs.length
        ? '<div class="table-wrap"><table><thead><tr><th>Thời gian</th><th>Đồ</th><th>Người bán → Người mua</th>' +
          '<th>Tổng giá</th><th>Phí</th></tr></thead><tbody>' +
          txs.map((tx) => '<tr><td>' + esc(fmtDate(tx.created_at)) + '</td>' +
            '<td><strong>' + esc(tx.display_name) + '</strong> x' + fmtNum(tx.quantity) + '</td>' +
            '<td>' + esc(tx.seller.display_name || tx.seller.username) + ' → ' +
            esc(tx.buyer.display_name || tx.buyer.username) + '</td>' +
            '<td>' + marketCurrencyLabel(tx.currency, tx.total_price) + '</td>' +
            '<td>' + marketCurrencyLabel(tx.currency, tx.fee) + '</td></tr>').join('') +
          '</tbody></table></div>'
        : '<p class="muted small">Chưa có giao dịch nào.</p>');
    box.querySelectorAll('[data-admin-market-del]').forEach((b) => {
      b.onclick = async () => {
        if (!window.confirm('Gỡ tin rao #' + b.dataset.adminMarketDel +
          '? Đồ ký gửi sẽ trả về túi người bán.')) return;
        b.disabled = true;
        try {
          await api('/api/admin/market/listings/' + b.dataset.adminMarketDel, { method: 'DELETE' });
          toast('Đã gỡ tin rao, đồ đã trả người bán.', 'success');
          loadAdminMarket(); loadAdminAudit();
        } catch (e) { toast(e.message, 'error'); b.disabled = false; }
      };
    });
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
async function loadAdminRuns() {
  const box = $('adminRuns'); if (!box) return;
  try {
    const data = await api('/api/admin/runs?limit=50');
    const runs = data.runs || [];
    if (!runs.length) { box.innerHTML = '<p class="empty-note">Chưa có ván đấu nào.</p>'; return; }
    box.innerHTML = '<div class="table-wrap"><table><thead><tr><th>Thời gian</th><th>Người chơi</th><th>Điểm</th>' +
      '<th>Wave</th><th>Hạ quái</th><th>Boss</th><th>Kết quả</th><th></th></tr></thead><tbody>' +
      runs.map((r) => '<tr><td>' + esc(fmtDate(r.created_at)) + '</td><td>' + esc(r.username || '—') + '</td>' +
        '<td><strong>' + fmtNum(r.score) + '</strong></td><td>' + fmtNum(r.wave) + '</td><td>' + fmtNum(r.kills) +
        '</td><td>' + fmtNum(r.boss_kills) + '</td><td>' + (r.won ? '<span class="badge ok">Thắng</span>' : '<span class="badge">Thua</span>') +
        '</td><td><button class="btn btn-sm btn-danger" data-del-run="' + esc(r.id) + '">Xóa</button></td></tr>').join('') +
      '</tbody></table></div>';
    box.querySelectorAll('[data-del-run]').forEach((b) => {
      b.onclick = async () => {
        if (!confirm('Xóa ván đấu #' + b.dataset.delRun + '?')) return;
        b.disabled = true;
        try {
          await api('/api/admin/runs/' + encodeURIComponent(b.dataset.delRun), { method: 'DELETE' });
          toast('Đã xóa ván đấu.', 'success'); loadAdminRuns(); loadAdminDashboard();
        } catch (e) { toast(e.message, 'error'); b.disabled = false; }
      };
    });
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
const CONFIG_FIELDS = [
  ['difficulty', 'Độ khó (easy/normal/hard)', 'text'],
  ['monster_hp', 'Hệ số máu quái', 'number'],
  ['monster_damage', 'Hệ số sát thương quái', 'number'],
  ['gold_reward', 'Hệ số vàng thưởng', 'number'],
  ['xp_reward', 'Hệ số XP thưởng', 'number'],
  ['tower_cost', 'Giá xây tháp (vàng)', 'number'],
  ['boss_every', 'Boss mỗi N wave', 'number'],
];
async function loadAdminConfig() {
  const box = $('adminConfig'); if (!box) return;
  try {
    const data = await api('/api/admin/config');
    const cfg = { ...DEFAULT_CONFIG, ...((data && data.config) || {}) };
    box.innerHTML = '<form id="configForm">' + CONFIG_FIELDS.map(([key, label, type]) =>
      '<label class="field">' + esc(label) + '<input type="' + type + '" step="any" min="0" data-cfg="' + key +
      '" value="' + esc(cfg[key]) + '"></label>').join('') +
      '<button class="btn btn-primary" type="submit" id="btnSaveConfig">Lưu cấu hình</button>' +
      '<p class="muted tiny">Cấu hình mới áp dụng khi người chơi bắt đầu ván tiếp theo.</p></form>';
    $('configForm').onsubmit = async (ev) => {
      ev.preventDefault();
      const btn = $('btnSaveConfig'); btn.disabled = true; btn.textContent = 'Đang lưu…';
      const config = {};
      box.querySelectorAll('[data-cfg]').forEach((inp) => {
        config[inp.dataset.cfg] = inp.type === 'number' ? Number(inp.value) : inp.value.trim();
      });
      try {
        const res = await api('/api/admin/config', { method: 'PUT', body: { config } });
        if (res && res.config) gameConfig = { ...DEFAULT_CONFIG, ...res.config };
        toast('Đã lưu cấu hình game.', 'success');
        loadConfig();
      } catch (e) { toast(e.message, 'error'); }
      btn.disabled = false; btn.textContent = 'Lưu cấu hình';
    };
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
async function loadAdminAnnouncements() {
  const box = $('adminAnnouncements'); if (!box) return;
  try {
    const data = await api('/api/admin/announcements');
    const list = (data && (data.announcements || data.items)) || (Array.isArray(data) ? data : []);
    if (!list.length) { box.innerHTML = '<p class="muted small">Chưa có thông báo nào.</p>'; return; }
    box.innerHTML = list.map((a) =>
      '<div class="quest-row" data-ann-row="' + esc(a.id) + '"><div class="quest-main">' +
      '<input type="text" data-f="title" value="' + esc(a.title) + '" style="width:100%;margin-bottom:.4rem" maxlength="120">' +
      '<textarea data-f="body" rows="2" style="width:100%" maxlength="1000">' + esc(a.body) + '</textarea>' +
      '<span class="muted tiny">' + esc(fmtDate(a.created_at)) + '</span> ' +
      (a.active === false ? '<span class="badge bad">Đang ẩn</span>' : '<span class="badge ok">Đang hiện</span>') + '</div>' +
      '<div class="btn-row"><button class="btn btn-sm" data-act="save">Lưu</button>' +
      '<button class="btn btn-sm" data-act="toggle">' + (a.active === false ? 'Hiện' : 'Ẩn') + '</button>' +
      '<button class="btn btn-sm btn-danger" data-act="delete">Xóa</button></div></div>').join('');
    box.querySelectorAll('[data-ann-row]').forEach((row) => {
      const id = row.dataset.annRow;
      const ann = list.find((a) => String(a.id) === String(id));
      row.querySelectorAll('[data-act]').forEach((btn) => {
        btn.onclick = async () => {
          if (btn.dataset.act === 'delete' && !confirm('Xóa thông báo "' + (ann ? ann.title : id) + '"?')) return;
          btn.disabled = true;
          try {
            if (btn.dataset.act === 'save') {
              await api('/api/admin/announcements/' + encodeURIComponent(id), {
                method: 'PATCH',
                body: { title: row.querySelector('[data-f="title"]').value.trim(), body: row.querySelector('[data-f="body"]').value.trim(), active: ann.active !== false },
              });
              toast('Đã cập nhật thông báo.', 'success');
            } else if (btn.dataset.act === 'toggle') {
              await api('/api/admin/announcements/' + encodeURIComponent(id), {
                method: 'PATCH', body: { active: ann.active === false },
              });
              toast('Đã đổi trạng thái thông báo.', 'success');
            } else {
              await api('/api/admin/announcements/' + encodeURIComponent(id), { method: 'DELETE' });
              toast('Đã xóa thông báo.', 'success');
            }
            loadAdminAnnouncements(); loadAnnouncements();
          } catch (e) { toast(e.message, 'error'); btn.disabled = false; }
        };
      });
    });
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
async function loadAdminAudit() {
  const box = $('adminAudit'); if (!box) return;
  try {
    const data = await api('/api/admin/audit?limit=50');
    const logs = data.logs || [];
    if (!logs.length) { box.innerHTML = '<p class="empty-note">Chưa có nhật ký nào.</p>'; return; }
    box.innerHTML = '<div class="table-wrap"><table><thead><tr><th>Thời gian</th><th>Admin</th><th>Hành động</th>' +
      '<th>Đối tượng</th><th>Chi tiết</th></tr></thead><tbody>' +
      logs.map((l) => '<tr><td>' + esc(fmtDate(l.created_at)) + '</td><td>' + esc(l.admin_username || '—') + '</td>' +
        '<td><span class="badge gold">' + esc(l.action) + '</span></td>' +
        '<td>' + esc(l.target_type || '') + (l.target_id != null ? ' #' + esc(l.target_id) : '') + '</td>' +
        '<td class="small">' + esc(typeof l.details === 'string' ? l.details : JSON.stringify(l.details || '')) + '</td></tr>').join('') +
      '</tbody></table></div>';
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}

/* ================================================================
   GÓI 1/2/3 — Panel Pet/Cưỡi/Cánh, Đấu trường, Bang hội, Sự kiện
   ================================================================ */
let companionsData = null;
let arenaData = null;
let guildData = null;
let eventsData = null;
let guildChatTimer = null;
let eventsTimer = null;

function rarityBadgeHtml(rarity) {
  return rarity ? '<span class="badge rarity-' + esc(rarity) + '">' +
    esc(RARITY_LABELS[rarity] || rarity) + '</span>' : '';
}
function priceText(item) {
  const price = (item.prices || [0])[0];
  return item.currency === 'gems' ? '◆ ' + fmtNum(price) + ' kim cương'
    : fmtNum(price) + ' vàng';
}
async function buyCatalogItem(itemId, after) {
  try {
    const data = await api('/api/shop/purchase', { method: 'POST', body: { item_id: itemId } });
    if (data.profile && currentUser) { currentUser.profile = data.profile; renderAuthArea(); }
    toast('Thành công!', 'success');
    if (after) after(data);
  } catch (e) { toast(e.message, 'error'); }
}

/* ---------------- Pet / Thú cưỡi / Cánh ---------------- */
async function loadCompanionsView() {
  const box = $('companionsContent');
  if (!currentUser) { box.innerHTML = loginPromptHtml('Đăng nhập để ấp trứng pet, mua thú cưỡi và cánh.'); return; }
  box.innerHTML = '<p class="muted">Đang tải bạn đồng hành…</p>';
  try {
    const data = await api('/api/companions');
    companionsData = data.companions;
    if (data.profile) { currentUser.profile = data.profile; renderAuthArea(); }
    renderCompanions();
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
function renderCompanions() {
  const c = companionsData;
  if (!c) return;
  const petCard = (pet) => {
    const stageNames = ['Thường', 'Tiến hóa I', 'Tiến hóa II', 'Tiến hóa III (MAX)'];
    return '<div class="shop-card rarity-border-' + esc(pet.rarity) + '">' +
      '<div class="btn-row">' + rarityBadgeHtml(pet.rarity) +
      (pet.selected ? '<span class="badge gold">Đang ra trận</span>' : '') +
      (pet.owned ? '<span class="badge ok">Cấp ' + pet.level + '/' + c.pet_max_level + '</span>' : '') + '</div>' +
      '<h4 class="rarity-' + esc(pet.rarity) + '">' + esc(pet.icon) + ' ' + esc(pet.name) + '</h4>' +
      '<p>' + esc(pet.description) + '<br><strong>' + esc(pet.skill_name) + ':</strong> ' +
      esc(pet.skill_description) + '</p>' +
      '<div class="item-stats">' + esc(statsLabel(pet.effective_stats)) + '</div>' +
      (pet.owned
        ? '<div class="muted small">' + stageNames[pet.evolution_stage] +
          (pet.xp_needed ? ' · XP ' + fmtNum(pet.xp) + '/' + fmtNum(pet.xp_needed) : ' · Cấp tối đa') +
          (pet.shards ? ' · Mảnh x' + pet.shards : '') + '</div>' +
          (pet.selected
            ? '<button class="btn" data-pet-select="">Cho pet nghỉ</button>'
            : '<button class="btn btn-primary" data-pet-select="' + esc(pet.id) + '">Chọn ra trận</button>')
        : '<span class="muted small">Chưa sở hữu — ấp trứng để nhận ngẫu nhiên.</span>') +
      '</div>';
  };
  const mountCard = (item) =>
    '<div class="shop-card rarity-border-' + esc(item.rarity || 'common') + '">' +
    '<div class="btn-row">' + rarityBadgeHtml(item.rarity) +
    (item.selected ? '<span class="badge gold">Đang cưỡi</span>' : '') + '</div>' +
    '<h4 class="rarity-' + esc(item.rarity || 'common') + '">' + esc(item.name) + '</h4>' +
    '<p>' + esc(item.description) + '</p>' +
    '<div class="item-stats">' + esc(statsLabel(item.stats)) + '</div>' +
    (item.selected
      ? '<button class="btn" data-mount-select="">Xuống ngựa (đi bộ)</button>'
      : item.owned
        ? '<button class="btn btn-primary" data-mount-select="' + esc(item.id) + '">Cưỡi con này</button>'
        : '<button class="btn btn-primary" data-buy-companion="' + esc(item.id) + '">Mua · ' + priceText(item) + '</button>') +
    '</div>';
  const wingCard = (item) =>
    '<div class="shop-card rarity-border-' + esc(item.rarity || 'common') + '">' +
    '<div class="btn-row">' + rarityBadgeHtml(item.rarity) +
    (item.enhancement_level ? '<span class="badge gold">+' + item.enhancement_level + '</span>' : '') +
    (item.selected ? '<span class="badge gold">Đang đeo</span>' : '') +
    (item.owned && item.bound ? '<span class="badge bad">🔒 Khóa</span>' : '') +
    (item.owned && item.unbound ? '<span class="badge ok">Không khóa</span>' : '') + '</div>' +
    '<h4 class="rarity-' + esc(item.rarity || 'common') + '">' + esc(item.display_name) + '</h4>' +
    '<p>' + esc(item.description) + '</p>' +
    '<div class="item-stats">' + esc(statsLabel(item.stats)) +
    (item.next_stats ? '<br>Nếu lên +' + (item.enhancement_level + 1) + ': ' + esc(statsLabel(item.next_stats)) : '') + '</div>' +
    (item.owned
      ? (item.selected
          ? '<button class="btn" data-wing-select="">Tháo cánh</button>'
          : '<button class="btn btn-primary" data-wing-select="' + esc(item.id) + '">Đeo cánh này</button>') +
        (item.enhancement_level < c.max_enhancement
          ? '<div class="btn-row" style="margin-top:.4rem"><label class="muted small">Đập bằng ' +
            '<select data-wing-stones="' + esc(item.id) + '">' +
            [1, 3, 5, 10].map((n) => '<option value="' + n + '"' + (n === 5 ? ' selected' : '') + '>' + n + ' đá</option>').join('') +
            '</select></label><button class="btn" data-wing-enhance="' + esc(item.id) + '">Đập cánh +N</button></div>'
          : '<span class="badge gold">Đã +' + c.max_enhancement + ' tối đa</span>') +
        '<div style="margin-top:.4rem">' +
        sellButtonHtml(item.id, item.display_name, item.unbound ? 1 : 0,
          item.enhancement_level || 0,
          item.selected && !item.bound ? 'Đang đeo — tháo trước khi bán' : '') + '</div>'
      : '<button class="btn btn-primary" data-buy-companion="' + esc(item.id) + '">Mua · ' + priceText(item) + '</button>') +
    '</div>';

  $('companionsContent').innerHTML =
    '<div class="panel"><div class="panel-head"><h2>Pet · Thú cưỡi · Cánh</h2>' +
    '<span>Vàng: <span class="gold-text">' + fmtNum(c.bank_gold) + '</span> · Kim cương: ' +
    '<span class="gem-text">◆ ' + fmtNum(c.gems) + '</span> · Đá: <span class="stone-text">⛏ ' +
    fmtNum(c.enhancement_stones) + '</span></span></div>' +
    '<p class="muted small">Pet đi theo đánh phụ và tự nhặt đồ gần nó trong cả thủ thành lẫn săn boss; ' +
    'pet nhận XP khi bạn chơi, tiến hóa ở cấp 10/20/30. Thú cưỡi tự xuất hiện khi di chuyển. ' +
    'Cánh vỗ sau lưng, đập +N bằng đá như trang bị. Chỉ số cộng thật vào nhân vật.</p>' +
    '<div class="panel" style="margin:.6rem 0"><h3>🥚 Trứng pet: ' + fmtNum(c.pet_eggs) + ' quả</h3>' +
    '<p class="muted small">Tỉ lệ ấp: <span class="rarity-common">Xanh lá ' + c.egg_rarity_weights.common + '%</span> · ' +
    '<span class="rarity-rare">Xanh lam ' + c.egg_rarity_weights.rare + '%</span> · ' +
    '<span class="rarity-epic">Tím ' + c.egg_rarity_weights.epic + '%</span> · ' +
    '<span class="rarity-legendary">Vàng ' + c.egg_rarity_weights.legendary + '%</span>. ' +
    'Pet trùng chuyển thành mảnh + XP. Boss săn boss cũng rơi trứng.</p>' +
    '<div class="btn-row">' +
    '<button class="btn btn-primary" data-hatch="1"' + (c.pet_eggs < 1 ? ' disabled' : '') + '>Ấp 1 trứng</button>' +
    '<button class="btn" data-hatch="5"' + (c.pet_eggs < 5 ? ' disabled' : '') + '>Ấp 5 trứng</button>' +
    '<button class="btn" data-buy-companion="pet_egg">Mua trứng · ◆ ' + c.egg_price_gems + ' kim cương</button>' +
    sellButtonHtml('pet_egg', 'Trứng pet bí ẩn',
      Math.max(0, (c.pet_eggs || 0) - (c.bound_pet_eggs || 0)), 0, '') +
    '</div>' +
    ((c.bound_pet_eggs || 0)
      ? '<p class="muted small">Trong đó 🔒 khóa x' + c.bound_pet_eggs +
        ' (mua shop/quà — không bán được), không khóa x' +
        Math.max(0, (c.pet_eggs || 0) - (c.bound_pet_eggs || 0)) + ' (rao bán được). Ấp trứng dùng trứng khóa trước.</p>'
      : '') +
    '<div id="hatchResult"></div></div>' +
    '<h3 style="margin:1rem 0 .6rem">Pet đồng hành</h3><div class="cards-grid">' +
    c.pets.map(petCard).join('') + '</div>' +
    '<h3 style="margin:1rem 0 .6rem">Thú cưỡi</h3><div class="cards-grid">' +
    c.mounts.map(mountCard).join('') + '</div>' +
    '<h3 style="margin:1rem 0 .6rem">Cánh (đập +15 bằng đá)</h3><div class="cards-grid">' +
    c.wings.map(wingCard).join('') + '</div></div>';

  const root = $('companionsContent');
  bindSellButtons(root);
  root.querySelectorAll('[data-hatch]').forEach((b) => {
    b.onclick = async () => {
      b.disabled = true;
      try {
        const data = await api('/api/companions/egg/hatch',
          { method: 'POST', body: { count: Number(b.dataset.hatch) } });
        companionsData = data.companions;
        if (data.profile) { currentUser.profile = data.profile; renderAuthArea(); }
        renderCompanions();
        const names = (data.hatched || []).map((h) =>
          h.pet.icon + ' ' + h.pet.name + ' (' + h.pet.rarity_label + ')' +
          (h.duplicate ? ' — trùng, +' + h.shards_gained + ' mảnh' : ' — MỚI!')).join(' · ');
        const resultBox = $('hatchResult');
        if (resultBox) resultBox.innerHTML = '<p class="rewards-line">🥚 Ấp trứng nhận: ' + esc(names) + '</p>';
        toast('Ấp trứng thành công!', 'success');
      } catch (e) { toast(e.message, 'error'); b.disabled = false; }
    };
  });
  const selectHandler = (selector, path, key) => {
    root.querySelectorAll(selector).forEach((b) => {
      b.onclick = async () => {
        try {
          const data = await api(path, { method: 'POST',
            body: { item_id: b.dataset[key] || null } });
          companionsData = data.companions;
          if (data.profile) { currentUser.profile = data.profile; renderAuthArea(); }
          renderCompanions();
          if (G.state === 'menu') resetRun();
        } catch (e) { toast(e.message, 'error'); }
      };
    });
  };
  selectHandler('[data-pet-select]', '/api/companions/pet/select', 'petSelect');
  selectHandler('[data-mount-select]', '/api/companions/mount/select', 'mountSelect');
  selectHandler('[data-wing-select]', '/api/companions/wing/select', 'wingSelect');
  root.querySelectorAll('[data-buy-companion]').forEach((b) => {
    b.onclick = () => buyCatalogItem(b.dataset.buyCompanion, () => loadCompanionsView());
  });
  root.querySelectorAll('[data-wing-enhance]').forEach((b) => {
    b.onclick = async () => {
      const select = root.querySelector('[data-wing-stones="' + b.dataset.wingEnhance + '"]');
      const stones = select ? Number(select.value) : 5;
      b.disabled = true;
      try {
        const data = await api('/api/inventory/enhance',
          { method: 'POST', body: { item_id: b.dataset.wingEnhance, stones } });
        if (data.profile) { currentUser.profile = data.profile; renderAuthArea(); }
        const e = data.enhancement || {};
        toast(e.success
          ? 'Đập cánh thành công! ' + e.display_name + ' (tỉ lệ ' + e.chance + '%)'
          : 'Đập cánh thất bại (tỉ lệ ' + e.chance + '%) — ' + e.display_name,
          e.success ? 'success' : 'error');
        loadCompanionsView();
      } catch (err) { toast(err.message, 'error'); b.disabled = false; }
    };
  });
}

/* ---------------- Đấu trường PvP ---------------- */
async function loadArenaView() {
  const box = $('arenaContent');
  if (!currentUser) { box.innerHTML = loginPromptHtml('Đăng nhập để vào đấu trường PvP.'); return; }
  box.innerHTML = '<p class="muted">Đang tải đấu trường…</p>';
  try {
    arenaData = await api('/api/arena');
    if (arenaData.profile) { currentUser.profile = arenaData.profile; renderAuthArea(); }
    renderArena();
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
function renderArena() {
  const data = arenaData;
  if (!data) return;
  const a = data.arena || {};
  const oppCard = (o) => {
    const cls = CLASS_INFO[o.class] || {};
    const fs = o.final_stats || {};
    return '<div class="shop-card"><div class="btn-row">' +
      '<span class="badge gold">Điểm ' + fmtNum(o.rating) + '</span>' +
      (o.is_demo ? '<span class="badge">Demo</span>' : '') +
      (o.guild_tag ? '<span class="badge">[' + esc(o.guild_tag) + ']</span>' : '') + '</div>' +
      '<h4>' + esc(o.display_name) + '</h4>' +
      '<p>' + esc(cls.icon || '') + ' ' + esc(o.class_name) + ' cấp ' + o.level +
      ' · Thắng ' + o.wins + ' / Thua ' + o.losses + '<br>' +
      'Dame ' + fmtNum(Math.round(fs.damage || 0)) + ' · Máu ' + fmtNum(Math.round(fs.hp || 0)) +
      ' · Giáp ' + fmtNum(Math.round(fs.armor || 0)) + ' · Tầm ' + fmtNum(Math.round(fs.range || 0)) +
      (o.pet ? '<br>Pet: ' + esc(o.pet.icon) + ' ' + esc(o.pet.name) + ' cấp ' + o.pet.level : '') + '</p>' +
      '<button class="btn btn-primary" data-challenge="' + o.user_id + '"' +
      (a.matches_left <= 0 ? ' disabled title="Hết lượt hôm nay"' : '') + '>Thách đấu 1v1</button></div>';
  };
  const lbRows = (data.leaderboard || []).map((e) =>
    '<tr' + (currentUser && e.user_id === currentUser.id ? ' class="me-row"' : '') + '>' +
    '<td>' + e.rank + '</td><td>' + esc(e.display_name) + (e.is_demo ? ' <span class="muted small">(demo)</span>' : '') +
    '</td><td>' + (CLASS_INFO[e.class] ? CLASS_INFO[e.class].icon + ' ' + CLASS_INFO[e.class].name : '—') +
    '</td><td>' + e.level + '</td><td><strong>' + fmtNum(e.rating) + '</strong></td><td>' +
    e.wins + '/' + e.losses + '</td></tr>').join('');
  $('arenaContent').innerHTML =
    '<div class="panel"><div class="panel-head"><h2>⚔ Đấu trường PvP</h2>' +
    '<span>Điểm của bạn: <strong class="gold-text" style="font-size:1.2rem">' + fmtNum(a.rating) +
    '</strong> · Thắng ' + a.wins + ' / Thua ' + a.losses +
    ' · Lượt hôm nay: ' + a.matches_left + '/' + a.daily_limit + '</span></div>' +
    '<p class="muted small">Đấu 1v1 với bản sao AI dùng chỉ số/đồ/skill/pet thật của người chơi khác. ' +
    'WASD di chuyển, vũ khí tự đánh, phím 1–4 dùng kỹ năng lớp, Q bình máu. Thắng cộng điểm ELO + thưởng vàng/kim cương/đá.</p>' +
    '<h3 style="margin:.8rem 0 .6rem">Đối thủ gợi ý (gần điểm của bạn)</h3>' +
    '<div class="cards-grid">' + (data.opponents || []).map(oppCard).join('') + '</div>' +
    '<h3 style="margin:1rem 0 .6rem">Bảng xếp hạng đấu trường</h3>' +
    '<div class="table-wrap"><table class="data-table"><thead><tr><th>Hạng</th><th>Người chơi</th>' +
    '<th>Lớp</th><th>Cấp</th><th>Điểm</th><th>Thắng/Thua</th></tr></thead><tbody>' + lbRows +
    '</tbody></table></div></div>';
  $('arenaContent').querySelectorAll('[data-challenge]').forEach((b) => {
    b.onclick = () => {
      const opponent = (arenaData.opponents || []).find(
        (o) => String(o.user_id) === b.dataset.challenge);
      if (opponent) startSpecialRun({ mode: 'arena', opponent });
    };
  });
}

/* ---------------- Bang hội ---------------- */
async function loadGuildView() {
  const box = $('guildContent');
  if (!currentUser) { box.innerHTML = loginPromptHtml('Đăng nhập để tạo/gia nhập bang hội.'); return; }
  box.innerHTML = '<p class="muted">Đang tải bang hội…</p>';
  try {
    guildData = await api('/api/guilds');
    if (guildData.profile) { currentUser.profile = guildData.profile; renderAuthArea(); }
    renderGuild();
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
function guildRoleLabel(role) {
  return { leader: 'Bang chủ', deputy: 'Phó bang', member: 'Thành viên' }[role] || role;
}
function renderGuild() {
  const data = guildData;
  if (!data) return;
  const mine = data.my_guild;
  let html = '<div class="panel"><div class="panel-head"><h2>🏰 Bang hội</h2>' +
    (mine ? '<span>[' + esc(mine.tag) + '] <strong>' + esc(mine.name) + '</strong> · Cấp bang ' +
      mine.level + ' · Buff: +' + mine.buff.damage_pct + '% dame, +' + mine.buff.hp_pct +
      '% máu, +' + mine.buff.speed_pct + '% tốc</span>' : '') + '</div>';
  if (!mine) {
    html += '<p class="muted small">Chưa có bang? Tạo bang tốn ' + fmtNum(data.create_cost_gold) +
      ' vàng, hoặc gia nhập bang bên dưới. Thành viên nhận buff chỉ số theo cấp bang, chat bang và đánh boss bang mỗi ngày.</p>' +
      '<div class="guild-form">' +
      '<label class="field">Tên bang<input id="guildName" maxlength="60" placeholder="vd: Hội Hiệp Sĩ Rồng"></label>' +
      '<label class="field">Tag (2-8 chữ/số)<input id="guildTag" maxlength="8" placeholder="vd: DRAGON"></label>' +
      '<label class="field">Mô tả<input id="guildDesc" maxlength="500" placeholder="Bang vui vẻ, săn boss mỗi tối…"></label>' +
      '<label class="field">Kiểu bang<select id="guildOpen"><option value="1">Mở — vào thẳng</option>' +
      '<option value="0">Kín — xin vào, chờ duyệt</option></select></label>' +
      '<button class="btn btn-primary" id="btnCreateGuild">Tạo bang · ' + fmtNum(data.create_cost_gold) + ' vàng</button></div>';
  } else {
    const isLeader = mine.my_role === 'leader';
    const canApprove = mine.my_role === 'leader' || mine.my_role === 'deputy';
    html += '<p class="muted">' + esc(mine.description || '') + '</p>' +
      '<div class="btn-row">' +
      '<button class="btn btn-primary" id="btnGuildBoss">🐉 Đánh boss bang hôm nay</button>' +
      '<span id="guildBossInfo" class="muted small">Đang tải boss bang…</span></div>' +
      '<h3 style="margin:1rem 0 .6rem">Cống hiến (tăng cấp bang + buff)</h3>' +
      '<div class="btn-row"><input type="number" id="contributeAmount" value="1000" min="1" style="width:130px">' +
      '<button class="btn" data-contribute="gold">Cống hiến vàng (100 vàng = 1 điểm)</button>' +
      '<button class="btn" data-contribute="gems">Cống hiến kim cương (1 ◆ = 2 điểm)</button></div>' +
      '<h3 style="margin:1rem 0 .6rem">Thành viên (' + mine.member_count + '/' + mine.max_members + ')</h3>' +
      '<div class="table-wrap"><table class="data-table"><thead><tr><th>Tên</th><th>Cấp</th><th>Vai trò</th>' +
      '<th>Cống hiến</th><th></th></tr></thead><tbody>' +
      mine.members.map((m) => '<tr><td>' + esc(m.display_name) + '</td><td>' + m.level + '</td><td>' +
        guildRoleLabel(m.role) + '</td><td>' + fmtNum(m.contribution) + '</td><td>' +
        (isLeader && m.role !== 'leader'
          ? '<button class="btn btn-sm" data-guild-role="' + m.user_id + '" data-role="' +
            (m.role === 'deputy' ? 'member' : 'deputy') + '">' +
            (m.role === 'deputy' ? 'Hạ phó bang' : 'Bổ nhiệm phó bang') + '</button> ' +
            '<button class="btn btn-sm btn-danger" data-guild-kick="' + m.user_id + '">Đuổi</button>'
          : '') + '</td></tr>').join('') +
      '</tbody></table></div>';
    if (canApprove && (data.join_requests || []).length) {
      html += '<h3 style="margin:1rem 0 .6rem">Đơn xin vào bang</h3>' +
        data.join_requests.map((r) => '<div class="btn-row" style="margin-bottom:.4rem"><span>' +
          esc(r.display_name) + ' (cấp ' + r.level + ')</span>' +
          '<button class="btn btn-sm btn-primary" data-approve="' + r.user_id + '">Duyệt</button>' +
          '<button class="btn btn-sm" data-reject="' + r.user_id + '">Từ chối</button></div>').join('');
    }
    html += '<h3 style="margin:1rem 0 .6rem">💬 Chat bang</h3>' +
      '<div id="guildChatBox" class="chat-box"><p class="muted small">Đang tải tin nhắn…</p></div>' +
      '<div class="btn-row" style="margin-top:.5rem"><input id="guildChatInput" maxlength="300" ' +
      'placeholder="Nhắn gì đó với bang…" style="flex:1;min-width:200px">' +
      '<button class="btn btn-primary" id="btnGuildChatSend">Gửi</button></div>' +
      '<div class="btn-row" style="margin-top:1rem">' +
      (isLeader
        ? '<button class="btn btn-danger" id="btnDisbandGuild">Giải tán bang</button>'
        : '<button class="btn btn-danger" id="btnLeaveGuild">Rời bang</button>') + '</div>';
  }
  html += '<h3 style="margin:1.2rem 0 .6rem">Bảng xếp hạng bang hội</h3>' +
    '<div class="table-wrap"><table class="data-table"><thead><tr><th>Hạng</th><th>Bang</th><th>Cấp</th>' +
    '<th>Điểm</th><th>Thành viên</th><th>Kiểu</th><th></th></tr></thead><tbody>' +
    (data.guilds || []).map((g, i) => '<tr><td>' + (i + 1) + '</td><td>[' + esc(g.tag) + '] <strong>' +
      esc(g.name) + '</strong>' + (g.description ? '<br><span class="muted small">' + esc(g.description) + '</span>' : '') +
      '</td><td>' + g.level + '</td><td>' + fmtNum(g.points) + '</td><td>' + g.member_count + '/' + g.max_members +
      '</td><td>' + (g.is_open ? 'Mở' : 'Kín') + '</td><td>' +
      (!mine
        ? ((data.pending_guild_ids || []).includes(g.id)
            ? '<span class="badge">Đã gửi đơn</span>'
            : '<button class="btn btn-sm btn-primary" data-join-guild="' + g.id + '">' +
              (g.is_open ? 'Gia nhập' : 'Xin vào') + '</button>')
        : '') + '</td></tr>').join('') +
    '</tbody></table></div></div>';
  $('guildContent').innerHTML = html;
  bindGuildActions();
  if (mine) { loadGuildChat(); loadGuildBossInfo(); startGuildChatPolling(); }
}
function startGuildChatPolling() {
  stopGuildChatPolling();
  guildChatTimer = setInterval(() => {
    if (currentView === 'guild') loadGuildChat(true);
  }, 5000);
}
function stopGuildChatPolling() {
  if (guildChatTimer) { clearInterval(guildChatTimer); guildChatTimer = null; }
}
async function loadGuildChat(silent) {
  const box = $('guildChatBox');
  if (!box) return;
  try {
    const data = await api('/api/guilds/chat');
    const messages = data.messages || [];
    box.innerHTML = messages.length
      ? messages.map((m) => '<div class="chat-msg"><strong>' + esc(m.display_name) +
          '</strong> <span class="muted tiny">' + esc(fmtDate(m.created_at)) + '</span><br>' +
          esc(m.message) + '</div>').join('')
      : '<p class="muted small">Chưa có tin nhắn nào. Chào bang một câu đi!</p>';
    box.scrollTop = box.scrollHeight;
  } catch (e) {
    if (!silent) box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>';
  }
}
let guildBossData = null;
async function loadGuildBossInfo() {
  const info = $('guildBossInfo');
  try {
    const data = await api('/api/guilds/boss');
    guildBossData = data.boss;
    if (info) {
      const b = data.boss;
      info.innerHTML = esc(b.boss_name) + ' · Máu còn <strong>' + fmtNum(b.current_hp) + '/' +
        fmtNum(b.max_hp) + '</strong> · Sát thương của bạn: ' + fmtNum(b.my_damage) +
        ' · Lượt còn: ' + b.attempts_left + '/3' +
        (b.defeated ? ' · <strong>Đã hạ!</strong>' : '') +
        (b.can_claim ? ' <button class="btn btn-sm btn-primary" id="btnClaimGuildBoss">Nhận thưởng</button>' : '');
      const claimBtn = $('btnClaimGuildBoss');
      if (claimBtn) claimBtn.onclick = async () => {
        try {
          const res = await api('/api/guilds/boss/claim', { method: 'POST', body: {} });
          if (res.profile) { currentUser.profile = res.profile; renderAuthArea(); }
          const r = res.rewards || {};
          toast('Nhận thưởng boss bang: +' + fmtNum(r.gold) + ' vàng, +◆ ' + r.gems +
            ', +⛏ ' + r.stones + (r.eggs ? ', +🥚 ' + r.eggs + ' trứng' : ''), 'success');
          loadGuildBossInfo();
        } catch (e) { toast(e.message, 'error'); }
      };
    }
    const fightBtn = $('btnGuildBoss');
    if (fightBtn) {
      fightBtn.disabled = guildBossData.defeated || guildBossData.attempts_left <= 0;
      fightBtn.onclick = () => startSpecialRun({ mode: 'guildboss', boss: guildBossData });
    }
  } catch (e) {
    if (info) info.textContent = e.message;
  }
}
function bindGuildActions() {
  const root = $('guildContent');
  const createBtn = $('btnCreateGuild');
  if (createBtn) createBtn.onclick = async () => {
    try {
      const data = await api('/api/guilds', { method: 'POST', body: {
        name: $('guildName').value.trim(), tag: $('guildTag').value.trim(),
        description: $('guildDesc').value.trim(),
        is_open: $('guildOpen').value === '1',
      } });
      if (data.profile) { currentUser.profile = data.profile; renderAuthArea(); }
      toast('Đã tạo bang ' + data.guild.name + '!', 'success');
      loadGuildView();
    } catch (e) { toast(e.message, 'error'); }
  };
  root.querySelectorAll('[data-join-guild]').forEach((b) => {
    b.onclick = async () => {
      try {
        const data = await api('/api/guilds/' + b.dataset.joinGuild + '/join',
          { method: 'POST', body: {} });
        toast(data.message || 'Đã gia nhập bang!', 'success');
        loadGuildView();
      } catch (e) { toast(e.message, 'error'); }
    };
  });
  const simpleAction = (selector, fn) => {
    root.querySelectorAll(selector).forEach((b) => { b.onclick = () => fn(b); });
  };
  simpleAction('[data-approve]', async (b) => {
    try {
      await api('/api/guilds/requests/approve',
        { method: 'POST', body: { user_id: Number(b.dataset.approve) } });
      toast('Đã duyệt thành viên mới!', 'success'); loadGuildView();
    } catch (e) { toast(e.message, 'error'); }
  });
  simpleAction('[data-reject]', async (b) => {
    try {
      await api('/api/guilds/requests/reject',
        { method: 'POST', body: { user_id: Number(b.dataset.reject) } });
      loadGuildView();
    } catch (e) { toast(e.message, 'error'); }
  });
  simpleAction('[data-guild-kick]', async (b) => {
    if (!confirm('Đuổi thành viên này khỏi bang?')) return;
    try {
      await api('/api/guilds/kick',
        { method: 'POST', body: { user_id: Number(b.dataset.guildKick) } });
      toast('Đã đuổi thành viên.'); loadGuildView();
    } catch (e) { toast(e.message, 'error'); }
  });
  simpleAction('[data-guild-role]', async (b) => {
    try {
      await api('/api/guilds/role', { method: 'POST',
        body: { user_id: Number(b.dataset.guildRole), role: b.dataset.role } });
      loadGuildView();
    } catch (e) { toast(e.message, 'error'); }
  });
  simpleAction('[data-contribute]', async (b) => {
    const amount = Number(($('contributeAmount') || {}).value || 0);
    try {
      const data = await api('/api/guilds/contribute', { method: 'POST',
        body: { currency: b.dataset.contribute, amount } });
      if (data.profile) { currentUser.profile = data.profile; renderAuthArea(); }
      toast('Cống hiến +' + fmtNum(data.points_gained) + ' điểm bang' +
        (data.guild.level > data.guild_level_before
          ? ' — BANG LÊN CẤP ' + data.guild.level + ', buff mạnh hơn!' : ''), 'success');
      loadGuildView();
    } catch (e) { toast(e.message, 'error'); }
  });
  const sendBtn = $('btnGuildChatSend');
  const chatInput = $('guildChatInput');
  const sendChat = async () => {
    const message = chatInput.value.trim();
    if (!message) return;
    try {
      await api('/api/guilds/chat', { method: 'POST', body: { message } });
      chatInput.value = '';
      loadGuildChat(true);
    } catch (e) { toast(e.message, 'error'); }
  };
  if (sendBtn) sendBtn.onclick = sendChat;
  if (chatInput) chatInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') sendChat();
  });
  const leaveBtn = $('btnLeaveGuild');
  if (leaveBtn) leaveBtn.onclick = async () => {
    if (!confirm('Rời bang hội? Buff bang sẽ mất.')) return;
    try {
      const data = await api('/api/guilds/leave', { method: 'POST', body: {} });
      if (data.profile) { currentUser.profile = data.profile; renderAuthArea(); }
      stopGuildChatPolling();
      toast('Đã rời bang.');
      loadGuildView();
    } catch (e) { toast(e.message, 'error'); }
  };
  const disbandBtn = $('btnDisbandGuild');
  if (disbandBtn) disbandBtn.onclick = async () => {
    if (!confirm('Giải tán bang? Toàn bộ thành viên, chat và boss bang sẽ bị xóa.')) return;
    try {
      const data = await api('/api/guilds/mine', { method: 'DELETE' });
      if (data.profile) { currentUser.profile = data.profile; renderAuthArea(); }
      stopGuildChatPolling();
      toast('Đã giải tán bang.');
      loadGuildView();
    } catch (e) { toast(e.message, 'error'); }
  };
}

/* ---------------- Sự kiện / Boss thế giới / Tháp ---------------- */
async function loadEventsView() {
  const box = $('eventsContent');
  if (!currentUser) { box.innerHTML = loginPromptHtml('Đăng nhập để đánh boss thế giới, điểm danh và leo tháp.'); return; }
  box.innerHTML = '<p class="muted">Đang tải sự kiện…</p>';
  try {
    const [worldBoss, events, tower] = await Promise.all([
      api('/api/world-boss'), api('/api/events'), api('/api/tower'),
    ]);
    eventsData = { worldBoss, events, tower };
    if (events.profile) { currentUser.profile = events.profile; renderAuthArea(); }
    renderEvents();
    startEventsPolling();
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
function startEventsPolling() {
  stopEventsPolling();
  eventsTimer = setInterval(async () => {
    if (currentView !== 'events') { stopEventsPolling(); return; }
    try {
      const worldBoss = await api('/api/world-boss');
      if (eventsData) { eventsData.worldBoss = worldBoss; renderEvents(true); }
    } catch (e) { /* polling lỗi thì giữ dữ liệu cũ */ }
  }, 8000);
}
function stopEventsPolling() {
  if (eventsTimer) { clearInterval(eventsTimer); eventsTimer = null; }
}
function countdownText(iso) {
  if (!iso) return '';
  const diff = new Date(iso) - new Date();
  if (diff <= 0) return 'đang diễn ra';
  const totalMin = Math.floor(diff / 60000);
  const h = Math.floor(totalMin / 60), m = totalMin % 60, s = Math.floor(diff / 1000) % 60;
  return (h ? h + ' giờ ' : '') + m + ' phút ' + s + ' giây';
}
function bossLeaderboardHtml(boss) {
  if (!boss || !(boss.leaderboard || []).length) {
    return '<p class="muted small">Chưa ai gây sát thương.</p>';
  }
  return '<div class="table-wrap"><table class="data-table"><thead><tr><th>Hạng</th><th>Người chơi</th>' +
    '<th>Sát thương</th><th>Lượt</th></tr></thead><tbody>' +
    boss.leaderboard.map((r) => '<tr' + (currentUser && r.user_id === currentUser.id ? ' class="me-row"' : '') +
      '><td>' + r.rank + '</td><td>' + esc(r.display_name) + '</td><td>' + fmtNum(r.damage) +
      '</td><td>' + r.attempts + '</td></tr>').join('') + '</tbody></table></div>';
}
function renderEvents(keepScroll) {
  const data = eventsData;
  if (!data) return;
  const wb = data.worldBoss || {};
  const active = wb.active;
  const previous = wb.previous;
  const ev = (data.events && data.events.event) || wb.event || {};
  const checkin = (data.events && data.events.checkin) || {};
  const tower = data.tower || {};
  const isAdmin = currentUser && currentUser.role === 'admin';
  let bossHtml = '';
  if (active) {
    const pct = active.max_hp ? Math.round(active.current_hp / active.max_hp * 100) : 0;
    bossHtml = '<h3>🐲 ' + esc(active.boss_name) + (active.manual ? ' (admin mở)' : '') + '</h3>' +
      '<div class="bar bar-hp" style="height:22px"><div class="bar-fill" style="width:' + pct + '%"></div>' +
      '<span class="bar-text">' + fmtNum(active.current_hp) + ' / ' + fmtNum(active.max_hp) + ' máu (' + pct + '%)</span></div>' +
      '<p class="muted small">Kết thúc lúc ' + esc(fmtDate(active.ends_at)) +
      (active.defeated ? ' · <strong>ĐÃ BỊ HẠ!</strong>' : '') +
      (active.my ? ' · Sát thương của bạn: <strong>' + fmtNum(active.my.damage) +
        '</strong> (hạng ' + active.my.rank + ')' : '') + '</p>' +
      '<div class="btn-row">' +
      (!active.defeated
        ? '<button class="btn btn-primary btn-lg" id="btnFightWorldBoss">Vào đánh boss thế giới</button>' : '') +
      (active.can_claim
        ? '<button class="btn btn-primary" id="btnClaimWorldBoss">Nhận thưởng theo hạng</button>' : '') +
      '</div>' + bossLeaderboardHtml(active);
  } else {
    bossHtml = '<h3>🐲 Boss thế giới</h3><p class="muted">Hiện không có đợt boss nào. Boss xuất hiện lúc ' +
      (wb.schedule ? wb.schedule.hours_vn.join('h, ') + 'h' : '9h, 13h, 19h, 21h') +
      ' (giờ VN), mỗi đợt ' + (wb.schedule ? wb.schedule.duration_minutes : 30) + ' phút.' +
      (wb.schedule && wb.schedule.next_starts_at
        ? '<br>Đợt kế: <strong>' + esc(wb.schedule.next_boss_name) + '</strong> sau ' +
          '<strong id="worldBossCountdown">' + countdownText(wb.schedule.next_starts_at) + '</strong>.'
        : '') + '</p>' +
      (previous
        ? '<h4>Kết quả đợt trước: ' + esc(previous.boss_name) +
          (previous.defeated ? ' — ĐÃ BỊ HẠ' : ' — chưa hạ được') + '</h4>' +
          bossLeaderboardHtml(previous) +
          (previous.can_claim
            ? '<button class="btn btn-primary" id="btnClaimWorldBoss">Nhận thưởng đợt trước</button>' : '')
        : '');
  }
  if (isAdmin) {
    bossHtml += '<div class="panel" style="margin-top:.8rem"><h4>Admin: mở boss thế giới thủ công (demo)</h4>' +
      '<div class="btn-row"><input id="adminBossName" value="Ma Vương Thử Nghiệm" maxlength="80">' +
      '<input id="adminBossHp" type="number" value="500000" min="10000" style="width:140px">' +
      '<button class="btn" id="btnAdminWorldBoss">Mở đợt boss ngay</button></div></div>';
  }
  const checkinHtml = '<h3>📅 Điểm danh 7 ngày</h3><div class="cards-grid">' +
    (checkin.rewards || []).map((r) => {
      const claimed = r.day <= (checkin.day || 0) && checkin.claimed_today
        ? true : r.day < (checkin.next_day || 1) && (checkin.day || 0) > 0 && !checkin.can_claim;
      const isNext = checkin.can_claim && r.day === checkin.next_day;
      return '<div class="shop-card' + (isNext ? ' rarity-border-legendary' : '') + '">' +
        '<h4>Ngày ' + r.day + (isNext ? ' — hôm nay' : '') + '</h4><p>' +
        [r.gold ? fmtNum(r.gold) + ' vàng' : '', r.gems ? '◆ ' + r.gems : '',
         r.stones ? '⛏ ' + r.stones + ' đá' : '', r.eggs ? '🥚 ' + r.eggs + ' trứng pet' : '']
          .filter(Boolean).join(' · ') + '</p>' +
        (claimed ? '<span class="badge ok">Đã nhận</span>' : '') + '</div>';
    }).join('') + '</div>' +
    '<button class="btn btn-primary" id="btnCheckin"' + (checkin.can_claim ? '' : ' disabled') + '>' +
    (checkin.can_claim ? 'Điểm danh nhận quà ngày ' + checkin.next_day : 'Đã điểm danh hôm nay') + '</button>';
  const towerRows = (tower.leaderboard || []).map((e) =>
    '<tr' + (currentUser && e.user_id === currentUser.id ? ' class="me-row"' : '') + '><td>' + e.rank +
    '</td><td>' + esc(e.display_name) + (e.is_demo ? ' <span class="muted small">(demo)</span>' : '') +
    '</td><td>' + (CLASS_INFO[e.class] ? CLASS_INFO[e.class].icon + ' ' + CLASS_INFO[e.class].name : '—') +
    '</td><td>' + e.level + '</td><td><strong>Tầng ' + e.best_floor + '</strong></td><td>' +
    e.total_runs + '</td></tr>').join('');
  $('eventsContent').innerHTML =
    '<div class="panel event-banner"><h2>🎉 ' + esc(ev.name || 'Sự kiện') + '</h2>' +
    '<p>' + esc(ev.description || '') + '</p>' +
    '<p class="muted small">' + esc(ev.starts_on || '') + ' → ' + esc(ev.ends_on || '') + '</p></div>' +
    '<div class="panel">' + bossHtml + '</div>' +
    '<div class="panel">' + checkinHtml + '</div>' +
    '<div class="panel"><div class="panel-head"><h2>🗼 Tháp vô tận</h2>' +
    '<span>Kỷ lục của bạn: <strong class="gold-text">Tầng ' +
    fmtNum(tower.tower ? tower.tower.best_floor : 0) + '</strong></span></div>' +
    '<p class="muted small">Leo tầng vô tận: quái mạnh dần, mỗi 5 tầng có boss. Chết hoặc bấm Rút lui để nộp kết quả, ' +
    'thưởng theo tầng cao nhất. Chọn chế độ Tháp vô tận ở màn Chơi hoặc bấm nút dưới.</p>' +
    '<button class="btn btn-primary btn-lg" id="btnStartTower">Leo tháp ngay</button>' +
    '<h3 style="margin:1rem 0 .6rem">Bảng xếp hạng tháp</h3>' +
    '<div class="table-wrap"><table class="data-table"><thead><tr><th>Hạng</th><th>Người chơi</th>' +
    '<th>Lớp</th><th>Cấp</th><th>Kỷ lục</th><th>Lượt leo</th></tr></thead><tbody>' + towerRows +
    '</tbody></table></div></div>';

  const fightBtn = $('btnFightWorldBoss');
  if (fightBtn) fightBtn.onclick = () => startSpecialRun({ mode: 'worldboss', boss: active });
  const claimBtn = $('btnClaimWorldBoss');
  if (claimBtn) claimBtn.onclick = async () => {
    try {
      const res = await api('/api/world-boss/claim', { method: 'POST', body: {} });
      if (res.profile) { currentUser.profile = res.profile; renderAuthArea(); }
      const r = res.rewards || {};
      toast('Nhận thưởng boss thế giới hạng ' + res.rank + ': +' + fmtNum(r.gold) +
        ' vàng, +◆ ' + r.gems + ', +⛏ ' + r.stones +
        (r.eggs ? ', +🥚 ' + r.eggs + ' trứng' : '') +
        (res.wing ? (res.wing.duplicate ? ' · Cánh trùng đổi đá/kim cương'
          : ' · Nhận cánh ' + res.wing.name + '!') : ''), 'success');
      loadEventsView();
    } catch (e) { toast(e.message, 'error'); }
  };
  const checkinBtn = $('btnCheckin');
  if (checkinBtn) checkinBtn.onclick = async () => {
    try {
      const res = await api('/api/events/checkin', { method: 'POST', body: {} });
      if (res.profile) { currentUser.profile = res.profile; renderAuthArea(); }
      const r = res.reward || {};
      toast('Điểm danh ngày ' + r.day + ': +' + fmtNum(r.gold) + ' vàng' +
        (r.gems ? ', +◆ ' + r.gems : '') + (r.stones ? ', +⛏ ' + r.stones : '') +
        (r.eggs ? ', +🥚 trứng pet' : ''), 'success');
      loadEventsView();
    } catch (e) { toast(e.message, 'error'); }
  };
  const towerBtn = $('btnStartTower');
  if (towerBtn) towerBtn.onclick = () => {
    selection.mode = 'tower'; saveSelection(); renderSelection();
    switchView('play');
    startRun();
  };
  const adminBtn = $('btnAdminWorldBoss');
  if (adminBtn) adminBtn.onclick = async () => {
    try {
      await api('/api/admin/world-boss/start', { method: 'POST', body: {
        boss_name: $('adminBossName').value.trim() || 'Ma Vương Thử Nghiệm',
        max_hp: Number($('adminBossHp').value || 500000),
        duration_minutes: 30,
      } });
      toast('Đã mở đợt boss thế giới!', 'success');
      loadEventsView();
    } catch (e) { toast(e.message, 'error'); }
  };
}

/* ================================================================
   GAME ENGINE — Canvas 960x600, vẽ bằng shapes, không asset ngoài
   ================================================================ */
const W = 960, H = 600;
const canvas = $('gameCanvas');
const ctx = canvas.getContext('2d');
function fitCanvas() {
  const dpr = clamp(window.devicePixelRatio || 1, 1, 2);
  canvas.width = W * dpr; canvas.height = H * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}
fitCanvas();
window.addEventListener('resize', fitCanvas);

/* Trang trí nền cố định (seed) để không nhấp nháy */
const decor = (() => {
  let seed = 1234567;
  const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
  const items = [];
  for (let i = 0; i < 46; i++) {
    const x = rnd() * W, y = rnd() * H;
    if (dist2(x, y, W / 2, H / 2) < 150 * 150) continue;
    items.push({ x, y, s: 0.7 + rnd() * 0.8, kind: rnd() < 0.55 ? 'tree' : (rnd() < 0.5 ? 'rock' : 'grass') });
  }
  return items;
})();

/* ---- Âm thanh WebAudio ---- */
let audioCtx = null;
let muted = localStorage.getItem('ks_muted') === '1';
let lastShootSound = 0;
function ensureAudio() {
  if (!audioCtx) {
    try { audioCtx = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { audioCtx = null; }
  }
  if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume();
}
function tone(freq, dur, type, vol, slideTo) {
  if (muted || !audioCtx) return;
  const t = audioCtx.currentTime;
  const osc = audioCtx.createOscillator(), gain = audioCtx.createGain();
  osc.type = type || 'sine'; osc.frequency.setValueAtTime(freq, t);
  if (slideTo) osc.frequency.exponentialRampToValueAtTime(Math.max(30, slideTo), t + dur);
  gain.gain.setValueAtTime(vol || 0.05, t);
  gain.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  osc.connect(gain).connect(audioCtx.destination);
  osc.start(t); osc.stop(t + dur + 0.02);
}
const sfx = {
  shoot() { const n = performance.now(); if (n - lastShootSound < 110) return; lastShootSound = n; tone(720, 0.08, 'triangle', 0.025, 320); },
  hit() { tone(180, 0.06, 'square', 0.02, 90); },
  pickup() { tone(880, 0.09, 'sine', 0.04, 1320); },
  gold() { tone(1180, 0.1, 'sine', 0.035, 1560); },
  levelup() { [523, 659, 784, 1046].forEach((f, i) => setTimeout(() => tone(f, 0.16, 'triangle', 0.06), i * 90)); },
  hurt() { tone(140, 0.15, 'sawtooth', 0.05, 70); },
  castleHit() { tone(90, 0.18, 'sawtooth', 0.045, 55); },
  build() { tone(392, 0.12, 'triangle', 0.06, 587); },
  error() { tone(220, 0.14, 'square', 0.04, 160); },
  boss() { tone(98, 0.7, 'sawtooth', 0.08, 65); setTimeout(() => tone(147, 0.6, 'sawtooth', 0.06, 73), 180); },
  lightning() { tone(1400, 0.12, 'sawtooth', 0.035, 240); },
  victory() { [523, 659, 784, 1046, 1318].forEach((f, i) => setTimeout(() => tone(f, 0.25, 'triangle', 0.07), i * 140)); },
  defeat() { [392, 330, 262, 196].forEach((f, i) => setTimeout(() => tone(f, 0.3, 'triangle', 0.06), i * 180)); },
};
function renderSoundBtn() {
  $('btnSound').textContent = 'Âm thanh: ' + (muted ? 'Tắt' : 'Bật');
  $('btnSound').setAttribute('aria-pressed', muted ? 'true' : 'false');
}

/* ---- Kỹ năng lên cấp ---- */
const SKILLS = [
  { id: 'damage', name: 'Cung cường lực', max: 8, desc: '+18% sát thương vũ khí và tháp.', apply(g) { g.player.damage *= 1.18; } },
  { id: 'firerate', name: 'Tay nhanh như gió', max: 8, desc: '+15% tốc độ tấn công của tướng.', apply(g) { g.player.fireInterval *= 0.87; } },
  { id: 'multishot', name: 'Mưa tên phụ', max: 4, desc: '+1 đòn đánh: thêm tên/cầu phép, kiếm chém rộng và mạnh hơn.', apply(g) { g.player.projectiles += 1; } },
  { id: 'crit', name: 'Mắt ưng', max: 6, desc: '+12% tỉ lệ chí mạng (gấp đôi sát thương).', apply(g) { g.player.critChance = clamp(g.player.critChance + 0.12, 0, 0.85); } },
  { id: 'vitality', name: 'Thể chất hiệp sĩ', max: 8, desc: '+25 máu tối đa và hồi 40 máu.', apply(g) { g.player.maxHp += 25; g.player.hp = clamp(g.player.hp + 40, 0, g.player.maxHp); } },
  { id: 'speed', name: 'Giày gió', max: 6, desc: '+10% tốc độ chạy.', apply(g) { g.player.speed *= 1.10; } },
  { id: 'arrowRain', name: 'Mưa tên trời giáng', max: 5, desc: 'Định kỳ trút mưa tên lên đám quái đông nhất.', apply() {} },
  { id: 'chain', name: 'Sét chuỗi', max: 5, desc: 'Định kỳ sét đánh lan qua nhiều quái.', apply() {} },
  { id: 'fireRing', name: 'Vòng lửa hộ thân', max: 5, desc: 'Vòng lửa quanh tướng thiêu đốt quái áp sát.', apply() {} },
  { id: 'castle', name: 'Gia cố lâu đài', max: 6, desc: 'Thủ thành: +40 máu thành, sửa 140. Săn boss: +25 máu tướng, hồi 80.', apply(g) { if (g.mode === 'hunt') { g.player.maxHp += 25; g.player.hp = clamp(g.player.hp + 80, 0, g.player.maxHp); return; } g.castle.maxHp += 40; g.castle.hp = clamp(g.castle.hp + 140, 0, g.castle.maxHp); } },
  { id: 'greed', name: 'Chiến lợi phẩm', max: 5, desc: '+18% XP và vàng nhặt được.', apply(g) { g.gainMul *= 1.18; } },
];

/* ---- Trạng thái ván ---- */
const G = {};
function permanentUpgrades() {
  const save = (currentUser && currentUser.profile && currentUser.profile.save_data) || {};
  const ch = characterData();
  const companions = (ch && ch.companions) || {};
  return {
    upgrades: save.upgrades || {},
    skin: save.selected_skin || 'skin_default',
    selectedEffect: save.selected_effect || null,
    equipmentStats: save.equipment_stats || {},
    inventory: save.inventory || {},
    weaponType: currentWeaponType(),
    classId: currentClassId(),
    finalStats: currentFinalStats(),
    passiveStats: (currentUser && ch && ch.passive_stats) || {},
    accountLevel: currentUser && ch ? ch.level : 1,
    pet: companions.selected_pet || null,
    mount: (companions.mounts || []).find((m) => m.selected) || null,
    wing: (companions.wings || []).find((w) => w.selected) || null,
  };
}
/* Trận đặc biệt: đấu trường / boss thế giới / boss bang (null = ván thường). */
let specialRun = null;
function startSpecialRun(spec) {
  if (!currentUser) { openAuth('login'); return; }
  if (!currentClassId()) { openClassModal(true); toast('Hãy chọn lớp nhân vật trước khi chơi.'); return; }
  specialRun = spec;
  switchView('play');
  startRun();
}
const WEAPON_BASE = {
  sword: { damage: 27, fireInterval: 0.62, range: 96, critBonus: 0, speedBonus: 0, hpBonus: 30, aoe: 0 },
  bow: { damage: 15, fireInterval: 0.45, range: 355, critBonus: 0.05, speedBonus: 0.05, hpBonus: 0, aoe: 0 },
  staff: { damage: 35, fireInterval: 0.95, range: 335, critBonus: 0, speedBonus: 0, hpBonus: 10, aoe: 78 },
};
function resetRun() {
  const { upgrades, skin, selectedEffect, equipmentStats, inventory, weaponType, classId, finalStats, passiveStats, accountLevel, pet, mount, wing } = permanentUpgrades();
  const cfg = gameConfig;
  const map = selectedMap();
  const diff = selectedDifficulty();
  const base = WEAPON_BASE[weaponType] || WEAPON_BASE.bow;
  const skinVisual = SKIN_VISUALS[skin] || SKIN_VISUALS.skin_default;
  // Hiệu ứng độc lập đã chọn ghi đè hiệu ứng riêng của skin.
  const effectId = selectedEffect || skinVisual.effect || null;
  G.state = 'menu';           // menu | playing | paused | levelup | won | over
  G.cfg = { ...cfg };
  G.mode = specialRun ? specialRun.mode : selection.mode;
  G.special = specialRun;
  G.damageDealt = 0;
  G.opponent = null;
  G.sharedBoss = null;
  G.arenaResult = null;
  G.map = map;
  G.diff = diff;
  G.weaponType = weaponType;
  G.classId = classId;
  G.accountLevel = accountLevel;
  G.finalStats = finalStats;
  G.passiveStats = passiveStats;
  G.classSkillCooldowns = {};
  G.stonesCollected = 0;
  G.skinId = skin;
  G.skinVisual = skinVisual;
  G.effectId = effectId;
  G.effect = effectId ? EFFECT_VISUALS[effectId] : null;
  G.time = 0; G.wave = 0; G.kills = 0; G.bossKills = 0;
  G.goldEarned = 0; G.towersBuilt = 0; G.score = 0;
  G.won = false; G.wonShown = false; G.submitted = false; G.endless = false;
  G.gainMul = (1 + (equipmentStats.gold_pct || 0) / 100) * (effectId === 'effect_rainbow' ? 1.1 : 1);
  G.gemsCollected = 0;
  G.lootCollected = [];
  // Bình máu mang theo từ túi đồ (khách được 1 bình dùng thử).
  G.potions = currentUser
    ? ['potion_hp', 'potion_greater', 'potion_elixir']
        .map((id) => ({ id, count: inventory[id] || 0,
          healPct: id === 'potion_hp' ? 40 : 100 }))
        .filter((x) => x.count > 0)
    : [{ id: 'potion_hp', count: 1, healPct: 40, guest: true }];
  // Chỉ số cuối từ lớp + cấp + điểm cộng + trang bị/đập đồ + bị động.
  // Pháp sư: sát thương cầu phép = phép thuật + 35% sát thương vật lý.
  const maxHp = Math.round(finalStats.hp || 140);
  const spellDamage = (finalStats.magic || 0) + (finalStats.damage || 0) * 0.35;
  G.player = {
    x: G.mode === 'hunt' ? 90 : G.mode === 'arena' ? 180 : W / 2,
    y: G.mode === 'defense' ? H / 2 + 110 : H / 2,
    r: 16, angle: 0, walkPhase: 0, moving: false,
    maxHp,
    damage: weaponType === 'staff' ? spellDamage : (finalStats.damage || base.damage),
    magic: finalStats.magic || 0,
    armor: finalStats.armor || 0,
    speed: finalStats.speed || 218,
    fireInterval: base.fireInterval / (1 + (passiveStats.fire_rate_pct || 0) / 100),
    fireTimer: 0, range: finalStats.range || base.range, projectiles: 1,
    aoe: (base.aoe + (finalStats.magic || 0) * 0.7) *
      (1 + ((equipmentStats.aoe_pct || 0) + (passiveStats.aoe_pct || 0)) / 100),
    critChance: clamp((finalStats.crit || 5) / 100, 0, 0.85),
    critDamageMul: 2 + (passiveStats.crit_damage_pct || 0) / 100,
    lifestealPct: passiveStats.lifesteal_pct || 0,
    bossDamagePct: passiveStats.boss_damage_pct || 0,
    rageDamagePct: passiveStats.rage_damage_pct || 0,
    cooldownMul: 1 - (passiveStats.cooldown_pct || 0) / 100,
    shield: Math.round(maxHp * (passiveStats.shield_pct || 0) / 100),
    reviveLeft: passiveStats.revive || 0,
    buffUntil: 0, buffDamageMul: 1, buffArmor: 0, godFormUntil: 0, stormUntil: 0, stormDps: 0,
    level: 1, xp: 0, xpNext: 6,
    gold: 60 + 25 * (upgrades.fortune || 0),
    color: skinVisual.body, hurtFlash: 0, speedBoostUntil: 0,
  };
  G.player.hp = G.player.maxHp;
  // Pet đi theo + thú cưỡi + cánh (chỉ số đã cộng trong finalStats server).
  G.pet = pet ? {
    info: pet, x: G.player.x - 44, y: G.player.y + 26, r: 13 + pet.evolution_stage * 2.5,
    angle: 0, walkPhase: 0, attackTimer: 0.6, healTimer: 1,
  } : null;
  G.mount = mount;
  G.wing = wing;
  G.castle = { x: W / 2, y: H / 2, r: 48, maxHp: 650, hp: 650, hurtFlash: 0 };
  G.enemies = []; G.arrows = []; G.enemyShots = []; G.towers = [];
  G.pickups = []; G.particles = []; G.floaters = []; G.effects = [];
  G.spawnQueue = []; G.spawnTimer = 0; G.spawnInterval = 1;
  G.intermission = 0; G.pendingLevels = 0;
  G.skillLevels = {}; SKILLS.forEach((sk) => { G.skillLevels[sk.id] = 0; });
  G.specialTimers = { arrowRain: 3, chain: 2.2 };
  G.buildMode = false; G.hover = null; G.selectedTower = null; G.selectedUntil = 0;
  G.shake = 0; G.bossRef = null;
  // Săn boss: 3 khu vực chia dọc sân, cổng ở x=320 và x=640.
  G.hunt = { zone: 0, phase: 'idle', packsLeft: 0, gateOpen: false, victoryTimer: 0, zoneBossKills: 0 };
  updateBuildUI(); updateHUD(true); updateRunSummary(); syncControls(); renderSkillBar();
}
function computeScore() {
  const progress = G.mode === 'hunt' ? (G.hunt ? G.hunt.zone : 0) : G.wave;
  if (['arena', 'worldboss', 'guildboss'].includes(G.mode)) {
    G.score = Math.round(G.damageDealt || 0);
    return G.score;
  }
  G.score = G.kills * 15 + G.bossKills * 400 + Math.max(0, progress - 1) * 250 +
    G.goldEarned + Math.floor(G.time) * 2 + (G.won ? 1500 : 0);
  return G.score;
}

/* ---- Wave & quái ---- */
const ENEMY_TYPES = {
  goblin:  { hp: 27, speed: 122, damage: 8,  gold: 3, xp: 1, r: 14 },
  orc:     { hp: 105, speed: 56, damage: 19, gold: 7, xp: 3, r: 21 },
  spitter: { hp: 46, speed: 74, damage: 11, gold: 6, xp: 2, r: 16 },
  boss:    { hp: 430, speed: 40, damage: 34, gold: 120, xp: 26, r: 38 },
};
function isBossWave(wave) { return wave > 0 && wave % Math.max(1, G.cfg.boss_every || 5) === 0; }
function startWave(wave) {
  G.wave = wave;
  const queue = [];
  if (G.mode === 'tower') {
    // Tháp vô tận: mỗi wave = 1 tầng, mỗi 5 tầng có boss, quái đông dần.
    if (wave % 5 === 0) {
      queue.push('boss');
      for (let i = 0; i < 4 + wave; i++) queue.push(pickEnemyType(wave));
      G.spawnInterval = 1.4;
      showBanner('TẦNG ' + wave + ' — BOSS THÁP!', true);
      sfx.boss();
    } else {
      const count = 7 + wave * 2;
      for (let i = 0; i < count; i++) queue.push(pickEnemyType(wave));
      G.spawnInterval = clamp(1.0 - wave * 0.03, 0.35, 1.0);
      showBanner('THÁP VÔ TẬN — TẦNG ' + wave, false);
    }
    G.spawnQueue = queue;
    G.spawnTimer = 0.4;
    updateHUD(true);
    return;
  }
  if (isBossWave(wave)) {
    queue.push('boss');
    const minions = 6 + wave;
    for (let i = 0; i < minions; i++) queue.push(pickEnemyType(wave));
    G.spawnInterval = 1.5;
    showBanner('BOSS XUẤT HIỆN — WAVE ' + wave, true);
    sfx.boss();
  } else {
    const count = 6 + wave * 2 + (G.endless ? Math.floor((wave - 10) * 1.5) : 0);
    for (let i = 0; i < count; i++) queue.push(pickEnemyType(wave));
    G.spawnInterval = clamp(1.05 - wave * 0.055, 0.38, 1.05);
    showBanner(wave === 10 ? 'WAVE 10 — TRẬN CUỐI!' : 'WAVE ' + wave, false);
  }
  G.spawnQueue = queue;
  G.spawnTimer = 0.4;
  updateHUD(true);
}
function pickEnemyType(wave) {
  const roll = Math.random();
  if (wave >= 3 && roll < 0.18) return 'spitter';
  if (wave >= 2 && roll < 0.18 + 0.30) return 'orc';
  return 'goblin';
}
function spawnEnemy(type, opts = {}) {
  if (G.enemies.length >= 75) return false;
  const base = ENEMY_TYPES[type];
  let x = opts.x, y = opts.y;
  if (x === undefined || y === undefined) {
    if (G.mode === 'hunt') {
      const zone = G.hunt.zone || 1;
      x = (zone - 1) * (W / 3) + rand(70, W / 3 - 40);
      y = rand(60, H - 60);
    } else {
      const side = Math.floor(rand(0, 4));
      if (side === 0) { x = rand(30, W - 30); y = -30; }
      else if (side === 1) { x = rand(30, W - 30); y = H + 30; }
      else if (side === 2) { x = -30; y = rand(30, H - 30); }
      else { x = W + 30; y = rand(30, H - 30); }
    }
  }
  const diff = G.diff || selectedDifficulty();
  const tier = (G.map && G.map.loot_tier) || 1;
  const progressScale = G.mode === 'hunt'
    ? 1 + ((G.hunt.zone || 1) - 1) * 0.55 + (tier - 1) * 0.38
    : G.mode === 'tower'
      ? 1 + (G.wave - 1) * 0.34 + (tier - 1) * 0.18
      : 1 + (G.wave - 1) * 0.21 + (tier - 1) * 0.18;
  const hpScale = progressScale * (Number(G.cfg.monster_hp) || 1) * diff.monster_hp;
  const dmgScale = (G.mode === 'hunt'
    ? 1 + ((G.hunt.zone || 1) - 1) * 0.3 + (tier - 1) * 0.15
    : G.mode === 'tower'
      ? 1 + (G.wave - 1) * 0.11
      : 1 + (G.wave - 1) * 0.07) * (Number(G.cfg.monster_damage) || 1) * diff.monster_damage;
  let hp;
  if (type === 'boss') {
    hp = G.mode === 'hunt'
      ? (620 + (G.hunt.zone || 1) * 300 + tier * 140) * (Number(G.cfg.monster_hp) || 1) * diff.monster_hp
      : G.mode === 'tower'
        ? (520 + G.wave * 150) * (Number(G.cfg.monster_hp) || 1) * diff.monster_hp
        : (base.hp + G.wave * 65) * (Number(G.cfg.monster_hp) || 1) * diff.monster_hp;
  } else {
    hp = base.hp * hpScale * rand(0.9, 1.1);
  }
  if (opts.hp) hp = opts.hp;
  const mapMonsters = (G.map && G.map.monsters) || {};
  const e = {
    type, x, y, r: opts.r || base.r, hp, maxHp: opts.maxHp || hp,
    name: opts.name || (type === 'boss'
      ? (G.mode === 'tower' ? 'Boss Tháp tầng ' + G.wave : ((G.map && G.map.boss_name) || 'Boss'))
      : (mapMonsters[type] || type)),
    tint: G.map && G.map.theme ? G.map.theme.monster_tint : null,
    speed: (opts.speed || base.speed) * rand(0.9, 1.08),
    damage: opts.damage || base.damage * dmgScale,
    isSharedBoss: !!opts.isSharedBoss,
    gold: Math.round(base.gold * (Number(G.cfg.gold_reward) || 1) * diff.reward_multiplier),
    xp: Math.max(1, Math.round(base.xp * (Number(G.cfg.xp_reward) || 1))),
    attackTimer: rand(0.2, 0.7), shootTimer: rand(1.2, 2.2),
    radialTimer: 3.2, summonTimer: 6, chargeTimer: rand(3, 4.5), chargeState: null,
    flash: 0, walkPhase: rand(0, 6),
    slowTimer: 0, slowFactor: 1, dotDps: 0, dotTimer: 0, dotColor: null,
    dead: false,
  };
  G.enemies.push(e);
  if (type === 'boss') {
    G.bossRef = e;
    addFloater(W / 2, 90, e.name + ' xuất hiện!', '#ff9d99', 20);
  }
  return true;
}

/* ---- Săn Boss: khu vực / đợt quái / cổng ---- */
function huntZoneBounds(zone) {
  return { x1: (zone - 1) * (W / 3), x2: zone * (W / 3) };
}
function startHuntZone(zone) {
  G.hunt.zone = zone;
  G.hunt.phase = 'packs';
  G.hunt.packsLeft = 2;
  G.hunt.gateOpen = false;
  G.wave = zone;
  const zoneName = (G.map.zones && G.map.zones[zone - 1]) || ('Khu vực ' + zone);
  showBanner('KHU VỰC ' + zone + '/3 — ' + zoneName.toUpperCase(), false);
  addFloater(W / 2, 120, zoneName + ': diệt quái để gọi boss khu vực!', '#ffe9a8', 16);
  spawnHuntPack();
  updateHUD(true); updateRunSummary();
}
function spawnHuntPack() {
  const zone = G.hunt.zone;
  const count = 5 + zone * 2 + Math.floor(rand(0, 3));
  for (let i = 0; i < count; i++) {
    const roll = Math.random();
    const type = zone >= 2 && roll < 0.2 ? 'spitter' : roll < 0.5 ? 'orc' : 'goblin';
    spawnEnemy(type);
  }
  G.hunt.packsLeft--;
}
function spawnHuntBoss() {
  G.hunt.phase = 'boss';
  const { x1, x2 } = huntZoneBounds(G.hunt.zone);
  spawnEnemy('boss', { x: (x1 + x2) / 2 + 60, y: H / 2 });
  showBanner('BOSS KHU VỰC ' + G.hunt.zone + ' — ' + String(G.map.boss_name).toUpperCase(), true);
  sfx.boss();
  updateHUD(true);
}
function onHuntBossKilled(e) {
  G.hunt.zoneBossKills++;
  // Đồ rơi trên mặt đất để nhặt: vàng/kim cương/bình máu/trang bị (hiển thị).
  dropPickup(e.x - 34, e.y + 14, 'gold', Math.round(e.gold * 0.7 * G.gainMul));
  dropPickup(e.x + 34, e.y + 14, 'gems', 2 + G.hunt.zone);
  dropPickup(e.x, e.y + 38, 'potion', 30);
  dropPickup(e.x - 52, e.y - 18, 'stones', 1 + G.hunt.zone);
  const lootNames = ['Kiếm xanh lam', 'Cung tím', 'Gậy phép vàng', 'Giáp xanh lá', 'Bùa tím'];
  dropPickup(e.x, e.y - 30, 'item', lootNames[Math.floor(Math.random() * lootNames.length)]);
  if (G.hunt.zone >= 3) {
    G.hunt.phase = 'victory';
    G.hunt.victoryTimer = 1.6;
    showBanner('ĐÃ HẠ BOSS CUỐI — NHẶT ĐỒ RƠI!', false);
  } else {
    G.hunt.phase = 'gate';
    G.hunt.gateOpen = true;
    showBanner('CỔNG ĐÃ MỞ — ĐI SANG KHU VỰC ' + (G.hunt.zone + 1) + '!', false);
    addFloater(W / 2, 120, 'Nhặt đồ rơi rồi đi qua cổng phát sáng ở giữa tường ngăn.', '#a5e392', 15);
  }
  sfx.victory();
}
function showBanner(text, isBoss) {
  const b = $('waveBanner');
  b.textContent = text;
  b.classList.toggle('boss', !!isBoss);
  b.classList.remove('hidden');
  clearTimeout(showBanner._t);
  showBanner._t = setTimeout(() => b.classList.add('hidden'), 2100);
}
function addFloater(x, y, text, color, size) {
  if (G.floaters.length > 42) G.floaters.shift();
  G.floaters.push({ x, y, text, color: color || '#fff', size: size || 14, ttl: 1.1, maxTtl: 1.1 });
}
function burst(x, y, color, n, speed) {
  for (let i = 0; i < n && G.particles.length < 240; i++) {
    const a = rand(0, Math.PI * 2), s = rand(speed * 0.3, speed);
    G.particles.push({ x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s, ttl: rand(0.25, 0.6), color, r: rand(1.5, 3.5) });
  }
}

/* ---- Sát thương / chết / nhặt đồ ---- */
function playerDamageMul() {
  const p = G.player;
  let mul = 1;
  if (p.rageDamagePct && p.hp < p.maxHp * 0.5) mul *= 1 + p.rageDamagePct / 100;
  if (performance.now() < (p.buffUntil || 0)) mul *= p.buffDamageMul || 1;
  return mul;
}
function damageEnemy(e, dmg, isCrit) {
  if (e.dead) return;
  if (e.type === 'boss' && G.player.bossDamagePct) dmg *= 1 + G.player.bossDamagePct / 100;
  if (e.type === 'opponent' && e.armor) dmg *= 100 / (100 + Math.max(0, e.armor));
  G.damageDealt = (G.damageDealt || 0) + Math.min(dmg, Math.max(0, e.hp));
  e.hp -= dmg; e.flash = 0.12;
  if (G.player.lifestealPct) {
    G.player.hp = clamp(G.player.hp + dmg * G.player.lifestealPct / 100, 0, G.player.maxHp);
  }
  if (isCrit) addFloater(e.x, e.y - e.r - 6, Math.round(dmg) + '!', '#ffd94d', 17);
  if (e.hp <= 0) killEnemy(e);
}
function applyEffectHit(e, dmg) {
  /* Flavor gameplay của hiệu ứng bắn đang chọn (cân bằng nhẹ). */
  if (!G.effectId || e.dead) return;
  if (G.effectId === 'effect_fire') {
    e.dotDps = Math.max(e.dotDps, dmg * 0.16); e.dotTimer = Math.max(e.dotTimer, 2); e.dotColor = '#e8762d';
  } else if (G.effectId === 'effect_poison') {
    e.dotDps = Math.max(e.dotDps, dmg * 0.13); e.dotTimer = Math.max(e.dotTimer, 3); e.dotColor = '#58b368';
  } else if (G.effectId === 'effect_ice') {
    e.slowTimer = Math.max(e.slowTimer, 1.2); e.slowFactor = 0.55;
    burst(e.x, e.y, '#bdeaff', 4, 70);
  } else if (G.effectId === 'effect_lightning') {
    let nearest = null, nd = 150 * 150;
    for (const o of G.enemies) {
      if (o === e || o.dead) continue;
      const d = dist2(e.x, e.y, o.x, o.y);
      if (d < nd) { nd = d; nearest = o; }
    }
    if (nearest) {
      G.effects.push({ kind: 'bolt', x1: e.x, y1: e.y - 8, x2: nearest.x, y2: nearest.y - 8, ttl: 0.18, maxTtl: 0.18 });
      damageEnemy(nearest, dmg * 0.35, false);
    }
  }
  // effect_void: +20% sát thương trực tiếp (xử lý lúc trúng đạn/chém).
  // effect_rainbow: +10% vàng nhặt (xử lý ở gainMul).
}
function killEnemy(e) {
  e.dead = true;
  if (e.type === 'opponent') {
    burst(e.x, e.y, '#ffd94d', 46, 230);
    G.arenaResult = { won: true };
    gameOver(true, 'Bạn đã hạ ' + e.name + ' trong đấu trường!');
    return;
  }
  G.kills++;
  burst(e.x, e.y, e.type === 'boss' ? '#e0524d' : '#8fce6a', e.type === 'boss' ? 42 : 12, e.type === 'boss' ? 220 : 140);
  sfx.hit();
  const xpVal = Math.max(1, Math.round(e.xp * G.gainMul));
  dropPickup(e.x, e.y, 'xp', xpVal);
  if (e.type === 'boss') {
    G.bossKills++;
    G.bossRef = null;
    G.shake = 10;
    if (e.isSharedBoss) {
      dropPickup(e.x - 30, e.y + 16, 'gems', 10);
      dropPickup(e.x + 30, e.y + 16, 'stones', 8);
      dropPickup(e.x, e.y - 34, 'item', 'Trứng pet bí ẩn');
      gameOver(true, 'Đã hạ ' + e.name + '! Nộp sát thương để nhận thưởng theo hạng/đóng góp.');
    } else if (G.mode === 'hunt') {
      onHuntBossKilled(e);
    } else {
      dropPickup(e.x - 24, e.y + 10, 'gold', Math.round(e.gold * 0.6 * G.gainMul));
      dropPickup(e.x + 24, e.y + 10, 'gold', Math.round(e.gold * 0.4 * G.gainMul));
      if (Math.random() < 0.5) dropPickup(e.x, e.y - 26, 'gems', 1 + Math.floor(rand(0, 3)));
      addFloater(e.x, e.y - 60, 'HẠ BOSS! +' + e.gold + ' vàng', '#ffd94d', 20);
      toast('Đã hạ ' + e.name + ' (wave ' + G.wave + ')!', 'success');
    }
  } else {
    if (Math.random() < 0.68) {
      dropPickup(e.x + rand(-12, 12), e.y + rand(-12, 12), 'gold', Math.max(1, Math.round(e.gold * G.gainMul)));
    }
    // Quái thường săn boss thỉnh thoảng rơi bình máu/kim cương nhỏ.
    if (G.mode === 'hunt' && Math.random() < 0.045) dropPickup(e.x, e.y, 'potion', 25);
    else if (G.mode === 'hunt' && Math.random() < 0.03) dropPickup(e.x, e.y, 'gems', 1);
  }
}
function dropPickup(x, y, kind, value) {
  if (G.pickups.length > 130 && (kind === 'xp' || kind === 'gold')) {
    const same = G.pickups.find((pk) => pk.kind === kind);
    if (same) { same.value += value; return; }
  }
  G.pickups.push({ x: clamp(x, 16, W - 16), y: clamp(y, 16, H - 16), kind, value,
    vx: rand(-26, 26), vy: rand(-26, 26), bob: rand(0, 6) });
}
function gainXp(amount) {
  const p = G.player;
  p.xp += amount;
  while (p.xp >= p.xpNext) {
    p.xp -= p.xpNext;
    p.level++;
    p.xpNext = Math.round(6 + (p.level - 1) * 4.5);
    G.pendingLevels++;
  }
  if (G.pendingLevels > 0 && G.state === 'playing') openLevelUp();
}
function hurtPlayer(dmg) {
  const p = G.player;
  const armor = (p.armor || 0) + (performance.now() < (p.buffUntil || 0) ? (p.buffArmor || 0) : 0);
  let reduced = dmg * 100 / (100 + Math.max(0, armor));
  if (p.shield > 0) {
    const absorbed = Math.min(p.shield, reduced);
    p.shield -= absorbed;
    reduced -= absorbed;
    if (absorbed > 0) addFloater(p.x, p.y - 34, 'Khiên chặn ' + Math.round(absorbed), '#bdeaff', 12);
  }
  p.hp -= reduced; p.hurtFlash = 0.25;
  sfx.hurt();
  if (p.hp <= 0) {
    if (p.reviveLeft > 0) {
      p.reviveLeft--;
      p.hp = Math.round(p.maxHp * 0.35);
      p.shield = Math.round(p.maxHp * 0.25);
      burst(p.x, p.y - 20, '#ffd94d', 42, 220);
      addFloater(p.x, p.y - 54, 'HỒI SINH!', '#ffd94d', 20);
      showBanner('KỸ NĂNG BỊ ĐỘNG: HỒI SINH!', false);
      sfx.levelup();
      return;
    }
    p.hp = 0;
    if (G.mode === 'arena') {
      G.arenaResult = { won: false };
      gameOver(false, 'Bạn đã thua trong đấu trường. Luyện thêm rồi tái đấu nhé!');
    } else if (G.mode === 'worldboss' || G.mode === 'guildboss') {
      gameOver(false, 'Bạn đã ngã xuống, nhưng sát thương đã gây vẫn được nộp cho bang/toàn server.');
    } else if (G.mode === 'tower') {
      gameOver(false, 'Bạn đã dừng ở tầng ' + G.wave + ' của Tháp vô tận.');
    } else {
      gameOver(false, 'Hiệp sĩ đã ngã xuống trước cổng thành.');
    }
  }
}
function hurtCastle(dmg) {
  G.castle.hp -= dmg; G.castle.hurtFlash = 0.25;
  sfx.castleHit();
  if (G.castle.hp <= 0) { G.castle.hp = 0; G.shake = 14; gameOver(false, 'Lâu đài đã sụp đổ dưới tay quái vật.'); }
}

/* ---- Kỹ năng đặc biệt ---- */
function triggerArrowRain(level) {
  if (!G.enemies.length) return;
  // Nhắm vào cụm quái đông nhất (quái có nhiều đồng loại quanh mình nhất)
  let best = G.enemies[0], bestCount = -1;
  for (const e of G.enemies) {
    let c = 0;
    for (const o of G.enemies) if (dist2(e.x, e.y, o.x, o.y) < 110 * 110) c++;
    if (c > bestCount) { bestCount = c; best = e; }
  }
  const radius = 95 + level * 14;
  const dmg = G.player.damage * (1.6 + level * 0.55);
  G.effects.push({ kind: 'rain', x: best.x, y: best.y, r: radius, ttl: 0.55, maxTtl: 0.55 });
  [...G.enemies].forEach((e) => {
    if (dist2(e.x, e.y, best.x, best.y) <= radius * radius) damageEnemy(e, dmg, false);
  });
  sfx.shoot();
}
function triggerChainLightning(level) {
  if (!G.enemies.length) return;
  const p = G.player;
  let from = { x: p.x, y: p.y - 18 };
  const hitSet = new Set();
  const jumps = 2 + level;
  let dmg = p.damage * (1.5 + level * 0.4);
  for (let i = 0; i < jumps; i++) {
    let nearest = null, nd = 240 * 240;
    for (const e of G.enemies) {
      if (e.dead || hitSet.has(e)) continue;
      const d = dist2(from.x, from.y, e.x, e.y);
      if (d < nd) { nd = d; nearest = e; }
    }
    if (!nearest) break;
    hitSet.add(nearest);
    G.effects.push({ kind: 'bolt', x1: from.x, y1: from.y, x2: nearest.x, y2: nearest.y - 8, ttl: 0.22, maxTtl: 0.22 });
    damageEnemy(nearest, dmg, false);
    from = { x: nearest.x, y: nearest.y - 8 };
    dmg *= 0.78;
  }
  if (hitSet.size) sfx.lightning();
}

/* ---- Pet đồng hành: đi theo, đánh phụ, nhặt đồ ---- */
function updatePet(dt) {
  const pet = G.pet, p = G.player;
  if (!pet || !pet.info) return;
  const info = pet.info;
  // Vị trí bám theo: sau lưng chủ, lệch sang trái.
  const followX = p.x - Math.cos(p.angle) * 46 - 14;
  const followY = p.y - Math.sin(p.angle) * 30 + 24;
  // Ưu tiên chạy tới đồ rơi gần pet để nhặt hộ.
  let targetX = followX, targetY = followY;
  let nearestPickup = null, npd = 170 * 170;
  for (const pk of G.pickups) {
    const d = dist2(pet.x, pet.y, pk.x, pk.y);
    if (d < npd) { npd = d; nearestPickup = pk; }
  }
  if (nearestPickup) { targetX = nearestPickup.x; targetY = nearestPickup.y; }
  const dx = targetX - pet.x, dy = targetY - pet.y;
  const dist = Math.hypot(dx, dy);
  if (dist > 8) {
    const speed = 265 + info.level * 3 + info.evolution_stage * 22;
    pet.x += (dx / dist) * Math.min(dist, speed * dt);
    pet.y += (dy / dist) * Math.min(dist, speed * dt);
    pet.angle = Math.atan2(dy, dx);
    pet.walkPhase += dt * 12;
  }
  // Tiên hoa hồi máu theo thời gian.
  if (info.id === 'pet_fairy') {
    pet.healTimer -= dt;
    if (pet.healTimer <= 0) {
      pet.healTimer = 1;
      const heal = p.maxHp * (0.004 + info.level * 0.00035);
      if (p.hp < p.maxHp) {
        p.hp = clamp(p.hp + heal, 0, p.maxHp);
        if (Math.random() < 0.5) addFloater(p.x, p.y - 40, '+' + Math.round(heal) + ' 🧚', '#a5e392', 12);
      }
    }
  }
  // Đánh phụ: chọn quái gần pet nhất trong tầm.
  pet.attackTimer -= dt;
  if (pet.attackTimer > 0) return;
  const rarityMul = { common: 0.16, rare: 0.24, epic: 0.34, legendary: 0.48 }[info.rarity] || 0.2;
  const petDamage = p.damage * rarityMul * (0.7 + info.level * 0.045) *
    (1 + info.evolution_stage * 0.25);
  let nearest = null, nd = 300 * 300;
  for (const e of G.enemies) {
    if (e.dead) continue;
    const d = dist2(pet.x, pet.y, e.x, e.y);
    if (d < nd) { nd = d; nearest = e; }
  }
  if (!nearest) { pet.attackTimer = 0.25; return; }
  pet.angle = Math.atan2(nearest.y - pet.y, nearest.x - pet.x);
  const kind = (info.visual && info.visual.kind) || '';
  if (kind === 'dragon') {
    pet.attackTimer = 1.6;
    G.effects.push({ kind: 'blast', x: nearest.x, y: nearest.y, r: 92,
      ttl: 0.35, maxTtl: 0.35, color: '#e8762d' });
    [...G.enemies].forEach((e) => {
      if (dist2(e.x, e.y, nearest.x, nearest.y) <= 92 * 92) {
        damageEnemy(e, petDamage, false);
        e.dotDps = Math.max(e.dotDps, petDamage * 0.18);
        e.dotTimer = Math.max(e.dotTimer, 2); e.dotColor = '#e8762d';
      }
    });
    burst(nearest.x, nearest.y, '#e8762d', 14, 160);
  } else if (kind === 'golem') {
    pet.attackTimer = 1.8;
    G.effects.push({ kind: 'blast', x: pet.x, y: pet.y, r: 105,
      ttl: 0.3, maxTtl: 0.3, color: '#b8a37e' });
    [...G.enemies].forEach((e) => {
      if (dist2(e.x, e.y, pet.x, pet.y) <= 105 * 105) damageEnemy(e, petDamage * 0.9, false);
    });
    G.shake = Math.max(G.shake, 3);
  } else if (kind === 'phoenix') {
    pet.attackTimer = 1.1;
    const ang = Math.atan2(nearest.y - pet.y, nearest.x - pet.x);
    G.arrows.push({ x: pet.x, y: pet.y - 8, vx: Math.cos(ang) * 430,
      vy: Math.sin(ang) * 430, dmg: petDamage, crit: false, ttl: 0.9,
      fromTower: false, orb: true, aoe: 58, effectId: 'effect_fire' });
  } else if (kind === 'wolf') {
    pet.attackTimer = 0.85;
    const crit = Math.random() < 0.45;
    damageEnemy(nearest, petDamage * (crit ? 2.2 : 1), crit);
    burst(nearest.x, nearest.y, '#dfe9f5', 5, 110);
  } else if (kind === 'bat') {
    pet.attackTimer = 0.95;
    damageEnemy(nearest, petDamage, false);
    p.hp = clamp(p.hp + petDamage * 0.22, 0, p.maxHp);
    burst(nearest.x, nearest.y, '#a855f7', 5, 100);
  } else if (kind === 'slime') {
    pet.attackTimer = 1.3;
    damageEnemy(nearest, petDamage * 0.8, false);
    nearest.slowTimer = Math.max(nearest.slowTimer, 1.4);
    nearest.slowFactor = 0.6;
    burst(nearest.x, nearest.y, '#6fbf5a', 6, 90);
  } else if (kind === 'unicorn') {
    pet.attackTimer = 1.15;
    [...G.enemies].forEach((e) => {
      if (dist2(e.x, e.y, nearest.x, nearest.y) <= 76 * 76) {
        damageEnemy(e, petDamage * 0.85, false);
      }
    });
    burst(nearest.x, nearest.y, '#ec7fb0', 10, 130);
  } else { // fairy bắn bụi phép
    pet.attackTimer = 1.2;
    const ang = Math.atan2(nearest.y - pet.y, nearest.x - pet.x);
    G.arrows.push({ x: pet.x, y: pet.y - 10, vx: Math.cos(ang) * 470,
      vy: Math.sin(ang) * 470, dmg: petDamage * 0.8, crit: false, ttl: 0.8,
      fromTower: false, orb: false, effectId: 'effect_rainbow' });
  }
  G.enemies = G.enemies.filter((e) => !e.dead);
}

/* ---- Đối thủ PvP (bản sao AI) ---- */
function spawnOpponent(snapshot) {
  const fs = snapshot.final_stats || {};
  const hp = Math.max(120, Math.round(fs.hp || 300));
  const opp = {
    type: 'opponent', x: W - 180, y: H / 2, r: 16, hp, maxHp: hp,
    name: snapshot.display_name || snapshot.username,
    snapshot, classId: snapshot.class, weaponType: snapshot.weapon_type,
    damage: fs.damage || 25, magic: fs.magic || 0, armor: fs.armor || 0,
    range: fs.range || 300, speed: Math.min(fs.speed || 210, 300),
    critChance: clamp((fs.crit || 5) / 100, 0, 0.7),
    angle: Math.PI, walkPhase: 0, flash: 0, attackTimer: 0.8,
    skillTimer: rand(3.5, 5.5), strafeDir: 1, strafeTimer: 1.6,
    slowTimer: 0, slowFactor: 1, dotDps: 0, dotTimer: 0, dead: false,
    gold: 0, xp: 0,
  };
  G.opponent = opp;
  G.enemies.push(opp);
  showBanner('ĐẤU TRƯỜNG — ' + String(opp.name).toUpperCase() + ' (' +
    (CLASS_INFO[opp.classId] ? CLASS_INFO[opp.classId].name : '') + ' cấp ' +
    snapshot.level + ', điểm ' + snapshot.rating + ')', true);
  return opp;
}
function updateOpponent(dt) {
  const e = G.opponent, p = G.player;
  if (!e || e.dead) return;
  e.flash = Math.max(0, e.flash - dt);
  e.walkPhase += dt * 10;
  if (e.slowTimer > 0) e.slowTimer -= dt;
  if (e.frozenTimer > 0) { e.frozenTimer -= dt; return; }
  const dx = p.x - e.x, dy = p.y - e.y;
  const dist = Math.hypot(dx, dy) || 1;
  e.angle = Math.atan2(dy, dx);
  const wantRange = e.weaponType === 'sword' ? 74 : Math.min(e.range * 0.72, 285);
  e.strafeTimer -= dt;
  if (e.strafeTimer <= 0) { e.strafeTimer = rand(1.1, 2.2); e.strafeDir *= -1; }
  let mx = 0, my = 0;
  if (dist > wantRange + 18) { mx = dx / dist; my = dy / dist; }
  else if (dist < wantRange - 42 && e.weaponType !== 'sword') { mx = -dx / dist; my = -dy / dist; }
  // Lướt ngang để né đạn như người chơi thật.
  mx += (-dy / dist) * e.strafeDir * 0.55;
  my += (dx / dist) * e.strafeDir * 0.55;
  const mLen = Math.hypot(mx, my) || 1;
  const slow = e.slowTimer > 0 ? (e.slowFactor || 0.55) : 1;
  e.x = clamp(e.x + (mx / mLen) * e.speed * slow * dt, e.r, W - e.r);
  e.y = clamp(e.y + (my / mLen) * e.speed * slow * dt, e.r, H - e.r);
  // Tấn công theo loại vũ khí.
  e.attackTimer -= dt;
  if (e.attackTimer <= 0 && dist <= e.range + 30) {
    const crit = Math.random() < e.critChance;
    const baseDmg = (e.weaponType === 'staff' ? e.magic + e.damage * 0.35 : e.damage) *
      (crit ? 2 : 1);
    if (e.weaponType === 'sword') {
      e.attackTimer = 0.72;
      G.effects.push({ kind: 'slash', x: e.x, y: e.y, angle: e.angle, arc: 1.1,
        r: e.range + 12, ttl: 0.22, maxTtl: 0.22, color: '#ffb3ae' });
      if (dist <= e.range + p.r) hurtPlayer(baseDmg);
    } else {
      e.attackTimer = e.weaponType === 'staff' ? 1.05 : 0.58;
      const ang = Math.atan2(p.y - e.y, p.x - e.x) + rand(-0.045, 0.045);
      const speed = e.weaponType === 'staff' ? 330 : 545;
      G.enemyShots.push({ x: e.x + Math.cos(ang) * 20, y: e.y - 6 + Math.sin(ang) * 20,
        vx: Math.cos(ang) * speed, vy: Math.sin(ang) * speed,
        dmg: baseDmg, ttl: 1.4, kind: 'pvp', r: e.weaponType === 'staff' ? 9 : 6 });
    }
    if (G.state !== 'playing') return;
  }
  // Kỹ năng lớp của đối thủ theo chu kỳ.
  e.skillTimer -= dt;
  if (e.skillTimer <= 0) {
    e.skillTimer = rand(6, 9);
    const loadout = (e.snapshot && e.snapshot.skill_loadout) || [];
    const skillId = loadout[Math.floor(Math.random() * loadout.length)];
    const skill = skillId ? skillById(skillId) : null;
    addFloater(e.x, e.y - 52, (skill ? skill.icon + ' ' + skill.name : 'Kỹ năng!'), '#ffb3ae', 15);
    if (e.weaponType === 'sword') {
      G.effects.push({ kind: 'slash', x: e.x, y: e.y, angle: e.angle, arc: Math.PI,
        r: 150, ttl: 0.3, maxTtl: 0.3, color: '#e0524d' });
      if (dist <= 160) hurtPlayer(e.damage * 1.7);
    } else if (e.weaponType === 'staff') {
      G.effects.push({ kind: 'blast', x: p.x, y: p.y, r: 105,
        ttl: 0.4, maxTtl: 0.4, color: '#a855f7' });
      hurtPlayer((e.magic + e.damage * 0.35) * 1.35);
    } else {
      for (let i = -2; i <= 2; i++) {
        const ang = Math.atan2(p.y - e.y, p.x - e.x) + i * 0.14;
        G.enemyShots.push({ x: e.x, y: e.y - 8, vx: Math.cos(ang) * 520,
          vy: Math.sin(ang) * 520, dmg: e.damage * 0.85, ttl: 1.3, kind: 'pvp', r: 6 });
      }
    }
    if (e.hp < e.maxHp * 0.35 && Math.random() < 0.6) {
      const heal = Math.round(e.maxHp * 0.12);
      e.hp = clamp(e.hp + heal, 0, e.maxHp);
      addFloater(e.x, e.y - 66, '+' + heal + ' máu', '#a5e392', 13);
    }
  }
}

/* ---- Boss dùng chung (thế giới / bang hội) ---- */
function spawnSharedBoss(boss, kind) {
  const currentHp = Math.max(1, boss.current_hp || boss.max_hp);
  spawnEnemy('boss', {
    x: W / 2 + 170, y: H / 2, hp: currentHp, maxHp: boss.max_hp,
    name: boss.boss_name, r: 56, speed: 46,
    damage: kind === 'worldboss' ? 62 : 48, isSharedBoss: true,
  });
  G.sharedBoss = { kind, boss };
  G.wave = 1;
  showBanner((kind === 'worldboss' ? 'BOSS THẾ GIỚI — ' : 'BOSS BANG — ') +
    String(boss.boss_name).toUpperCase(), true);
  sfx.boss();
}

/* ---- Cập nhật logic ---- */
const keys = new Set();
let joystick = null; // {id, ox, oy, dx, dy}
function update(dt) {
  const p = G.player, castle = G.castle;
  G.time += dt;
  p.hurtFlash = Math.max(0, p.hurtFlash - dt);
  castle.hurtFlash = Math.max(0, castle.hurtFlash - dt);
  G.shake = Math.max(0, G.shake - dt * 26);

  /* Di chuyển */
  let mx = 0, my = 0;
  if (keys.has('a') || keys.has('arrowleft')) mx -= 1;
  if (keys.has('d') || keys.has('arrowright')) mx += 1;
  if (keys.has('w') || keys.has('arrowup')) my -= 1;
  if (keys.has('s') || keys.has('arrowdown')) my += 1;
  if (joystick && (joystick.dx || joystick.dy)) { mx = joystick.dx; my = joystick.dy; }
  const mLen = Math.hypot(mx, my);
  p.moving = mLen > 0.05;
  if (p.moving) {
    const boost = performance.now() < (p.speedBoostUntil || 0) ? 1.35 : 1;
    const sp = p.speed * boost * Math.min(1, mLen);
    const prevX = p.x;
    p.x = clamp(p.x + (mx / (mLen || 1)) * sp * dt, p.r, W - p.r);
    p.y = clamp(p.y + (my / (mLen || 1)) * sp * dt, p.r, H - p.r);
    p.walkPhase += dt * 11;
    if (G.mode === 'hunt') {
      // Tường ngăn khu vực: chỉ qua được cổng giữa khi boss khu đã chết.
      for (const wallX of [W / 3, (2 * W) / 3]) {
        const gateHalf = 52;
        const inGate = Math.abs(p.y - H / 2) < gateHalf;
        const gateForWall = G.hunt.gateOpen &&
          ((wallX === W / 3 && G.hunt.zone === 1) || (wallX === (2 * W) / 3 && G.hunt.zone === 2));
        if (!inGate || !gateForWall) {
          if (prevX < wallX && p.x >= wallX - p.r && prevX <= wallX) p.x = Math.min(p.x, wallX - p.r);
          if (prevX > wallX && p.x <= wallX + p.r && prevX >= wallX) p.x = Math.max(p.x, wallX + p.r);
        }
      }
      // Sang khu vực mới -> bắt đầu đợt quái của khu đó.
      const zoneNow = clamp(Math.floor(p.x / (W / 3)) + 1, 1, 3);
      if (zoneNow > G.hunt.zone && G.hunt.phase === 'gate') startHuntZone(zoneNow);
    } else if (G.mode === 'defense') {
      // Không đi xuyên lâu đài
      const dC = Math.hypot(p.x - castle.x, p.y - castle.y);
      const minD = castle.r + p.r - 6;
      if (dC < minD && dC > 0.01) {
        p.x = castle.x + ((p.x - castle.x) / dC) * minD;
        p.y = castle.y + ((p.y - castle.y) / dC) * minD;
      }
    }
  }

  /* Sinh quái / chuyển wave / khu vực săn boss */
  if (G.mode === 'arena') {
    updateOpponent(dt);
    if (G.state !== 'playing') return;
  } else if (G.mode === 'worldboss' || G.mode === 'guildboss') {
    // Boss dùng chung: hết giờ trận (5 phút) thì tự nộp sát thương.
    if (G.time >= 300) {
      gameOver(false, 'Hết thời gian đánh boss — nộp sát thương đã gây.');
      return;
    }
  } else if (G.mode === 'hunt') {
    if (G.hunt.phase === 'packs' && !G.enemies.length) {
      if (G.hunt.packsLeft > 0) {
        spawnHuntPack();
        addFloater(W / 2, 110, 'Đợt quái tiếp theo!', '#ffb3ae', 15);
      } else {
        spawnHuntBoss();
      }
    } else if (G.hunt.phase === 'victory') {
      G.hunt.victoryTimer -= dt;
      if (G.hunt.victoryTimer <= 0) { huntVictory(); return; }
    }
  } else if (G.spawnQueue.length) {
    G.spawnTimer -= dt;
    if (G.spawnTimer <= 0) {
      if (spawnEnemy(G.spawnQueue[0])) G.spawnQueue.shift();
      G.spawnTimer = G.spawnInterval;
    }
  } else if (!G.enemies.length && G.state === 'playing' &&
             (G.mode === 'defense' || G.mode === 'tower')) {
    if (G.mode === 'defense' && G.wave >= 10 && !G.wonShown) { victory(); return; }
    G.intermission -= dt;
    if (G.intermission <= 0) {
      const bonus = 10 + G.wave * 2;
      if (G.wave > 0) {
        p.gold += bonus; G.goldEarned += bonus;
        p.hp = clamp(p.hp + p.maxHp * 0.08, 0, p.maxHp);
        addFloater(p.x, p.y - 62,
          (G.mode === 'tower' ? 'Qua tầng ' + G.wave + '! +' : 'Qua wave! +') + bonus + ' vàng',
          '#ffd94d', 16);
      }
      startWave(G.wave + 1);
      G.intermission = 2.6;
    }
  }
  updatePet(dt);
  if (G.state !== 'playing') return;

  /* Tướng tự tấn công quái gần nhất theo loại vũ khí */
  let nearest = null, nd = p.range * p.range;
  const inRange = [];
  for (const e of G.enemies) {
    const d = dist2(p.x, p.y, e.x, e.y);
    if (d <= (p.range + e.r) * (p.range + e.r)) inRange.push([d, e]);
    if (d < nd) { nd = d; nearest = e; }
  }
  if (nearest) p.angle = Math.atan2(nearest.y - p.y, nearest.x - p.x);
  else if (p.moving) p.angle = Math.atan2(my, mx);
  p.fireTimer -= dt;
  if (nearest && p.fireTimer <= 0) {
    p.fireTimer = p.fireInterval;
    inRange.sort((a, b) => a[0] - b[0]);
    const voidMul = G.effectId === 'effect_void' ? 1.2 : 1;
    if (G.weaponType === 'sword') {
      // Kiếm: chém vòng cung trước mặt, trúng mọi quái trong tầm + góc chém.
      // Skill thêm đòn: vòng cung rộng dần tới chém quanh người, mạnh hơn.
      const arcHalf = Math.min(Math.PI, 1.05 + (p.projectiles - 1) * 0.55);
      const dmgMul = (1 + (p.projectiles - 1) * 0.12) * voidMul;
      G.effects.push({ kind: 'slash', x: p.x, y: p.y, angle: p.angle, arc: arcHalf,
        r: p.range + 14, ttl: 0.22, maxTtl: 0.22,
        color: G.effect ? G.effect.color : '#dfe9f5' });
      sfx.shoot();
      [...G.enemies].forEach((e) => {
        const d = Math.hypot(e.x - p.x, e.y - p.y);
        if (d > p.range + e.r) return;
        let diff = Math.atan2(e.y - p.y, e.x - p.x) - p.angle;
        while (diff > Math.PI) diff -= Math.PI * 2;
        while (diff < -Math.PI) diff += Math.PI * 2;
        if (Math.abs(diff) <= arcHalf) {
          const crit = Math.random() < p.critChance;
          const dmg = p.damage * playerDamageMul() * dmgMul * (crit ? p.critDamageMul : 1);
          damageEnemy(e, dmg, crit);
          applyEffectHit(e, dmg);
          burst(e.x, e.y, G.effect ? G.effect.color : '#dfe9f5', 4, 110);
        }
      });
      G.enemies = G.enemies.filter((e) => !e.dead);
    } else {
      // Cung: tên nhanh chí mạng cao. Gậy phép: cầu phép chậm, nổ lan.
      const isStaff = G.weaponType === 'staff';
      for (let i = 0; i < p.projectiles; i++) {
        const target = inRange[Math.min(i, inRange.length - 1)][1];
        const spread = inRange.length > i ? 0 : (i - (p.projectiles - 1) / 2) * 0.13;
        const ang = Math.atan2(target.y - p.y, target.x - p.x) + spread;
        const crit = Math.random() < p.critChance;
        const speed = isStaff ? 335 : 560;
        G.arrows.push({
          x: p.x + Math.cos(ang) * 20, y: p.y + Math.sin(ang) * 20 - 6,
          vx: Math.cos(ang) * speed, vy: Math.sin(ang) * speed,
          dmg: p.damage * playerDamageMul() * voidMul * (crit ? p.critDamageMul : 1), crit,
          ttl: isStaff ? 1.15 : 0.85, fromTower: false,
          orb: isStaff, aoe: isStaff ? p.aoe : 0, effectId: G.effectId,
        });
      }
      sfx.shoot();
    }
  }

  /* Kỹ năng định kỳ + vòng lửa */
  if (G.skillLevels.arrowRain > 0) {
    G.specialTimers.arrowRain -= dt;
    if (G.specialTimers.arrowRain <= 0) {
      G.specialTimers.arrowRain = Math.max(3.2, 6.2 - G.skillLevels.arrowRain * 0.5);
      triggerArrowRain(G.skillLevels.arrowRain);
    }
  }
  if (G.skillLevels.chain > 0) {
    G.specialTimers.chain -= dt;
    if (G.specialTimers.chain <= 0) {
      G.specialTimers.chain = Math.max(2.6, 4.6 - G.skillLevels.chain * 0.4);
      triggerChainLightning(G.skillLevels.chain);
    }
  }
  if (G.skillLevels.fireRing > 0) {
    const ringR = 74 + G.skillLevels.fireRing * 11;
    const dps = p.damage * (0.55 + G.skillLevels.fireRing * 0.3);
    if (Math.random() < 0.55) {
      const a = rand(0, Math.PI * 2);
      G.particles.push({ x: p.x + Math.cos(a) * ringR, y: p.y + Math.sin(a) * ringR * 0.82,
        vx: rand(-14, 14), vy: rand(-52, -26), ttl: rand(0.25, 0.5), color: Math.random() < 0.5 ? '#e8762d' : '#e8b93e', r: rand(2, 4) });
    }
    [...G.enemies].forEach((e) => {
      if (dist2(e.x, e.y, p.x, p.y) <= ringR * ringR) damageEnemy(e, dps * dt, false);
    });
  }

  /* Chiêu cuối Hóa Thần: xoáy kiếm liên tục; Bão Ma Thuật: sát thương quanh người */
  if (performance.now() < (p.godFormUntil || 0) && Math.random() < 0.5) {
    G.effects.push({ kind: 'slash', x: p.x, y: p.y, angle: rand(0, Math.PI * 2), arc: Math.PI,
      r: p.range + 46, ttl: 0.2, maxTtl: 0.2, color: '#ffd94d' });
    [...G.enemies].forEach((e) => {
      if (dist2(e.x, e.y, p.x, p.y) <= (p.range + 46) * (p.range + 46)) {
        damageEnemy(e, p.damage * playerDamageMul() * 2.2 * dt, false);
      }
    });
  }
  if (performance.now() < (p.stormUntil || 0)) {
    if (Math.random() < 0.6) burst(p.x + rand(-130, 130), p.y + rand(-110, 110),
      G.effect ? G.effect.color : '#a855f7', 2, 90);
    [...G.enemies].forEach((e) => {
      if (dist2(e.x, e.y, p.x, p.y) <= 170 * 170) damageEnemy(e, (p.stormDps || 0) * dt, false);
    });
  }
  // Hồi chiêu kỹ năng lớp giảm dần + cập nhật thanh skill
  let cdChanged = false;
  for (const id of Object.keys(G.classSkillCooldowns || {})) {
    if (G.classSkillCooldowns[id] > 0) {
      G.classSkillCooldowns[id] = Math.max(0, G.classSkillCooldowns[id] - dt);
      cdChanged = true;
    }
  }
  if (cdChanged) renderSkillBar();

  /* Tháp bắn */
  for (const t of G.towers) {
    t.fireTimer -= dt;
    let target = null, td = t.range * t.range;
    for (const e of G.enemies) {
      const d = dist2(t.x, t.y, e.x, e.y);
      if (d < td) { td = d; target = e; }
    }
    t.angle = target ? Math.atan2(target.y - t.y, target.x - t.x) : t.angle;
    if (target && t.fireTimer <= 0) {
      t.fireTimer = t.fireInterval;
      const ang = Math.atan2(target.y - t.y, target.x - t.x);
      G.arrows.push({
        x: t.x + Math.cos(ang) * 16, y: t.y - 26 + Math.sin(ang) * 16,
        vx: Math.cos(ang) * 500, vy: Math.sin(ang) * 500,
        dmg: t.damage * (1 + 0.18 * G.skillLevels.damage), crit: false, ttl: 0.8, fromTower: true,
      });
    }
  }

  /* Quái di chuyển / tấn công */
  for (const e of [...G.enemies]) {
    if (e.dead || e.type === 'opponent') continue;
    e.flash = Math.max(0, e.flash - dt);
    e.walkPhase += dt * (e.type === 'goblin' ? 13 : 8);
    if (e.slowTimer > 0) e.slowTimer -= dt;
    if (e.dotTimer > 0 && e.dotDps > 0) {
      e.dotTimer -= dt;
      if (Math.random() < 0.3) {
        G.particles.push({ x: e.x + rand(-e.r, e.r) * 0.6, y: e.y - e.r * 0.5,
          vx: rand(-12, 12), vy: rand(-46, -22), ttl: 0.4, color: e.dotColor || '#e8762d', r: rand(2, 3.6) });
      }
      damageEnemy(e, e.dotDps * dt, false);
      if (e.dead) continue;
    }
    if (e.frozenTimer > 0) { e.frozenTimer -= dt; continue; }
    const dPlayer = Math.hypot(p.x - e.x, p.y - e.y);
    const dCastle = Math.hypot(castle.x - e.x, castle.y - e.y);
    const chasePlayer = G.mode !== 'defense' || (e.type !== 'boss' && dPlayer < 150);
    e.attackTimer -= dt;

    if (e.type === 'spitter') {
      const tx = chasePlayer ? p.x : castle.x, ty = chasePlayer ? p.y : castle.y;
      const dT = chasePlayer ? dPlayer : dCastle;
      const wantRange = chasePlayer ? 195 : 215;
      if (dT > wantRange) moveEnemy(e, tx, ty, dt);
      else if (dT < wantRange - 55) moveEnemy(e, e.x + (e.x - tx), e.y + (e.y - ty), dt);
      e.shootTimer -= dt;
      if (e.shootTimer <= 0 && dT < 300) {
        e.shootTimer = rand(2.1, 2.7);
        const ang = Math.atan2(ty - e.y, tx - e.x);
        G.enemyShots.push({ x: e.x, y: e.y - 8, vx: Math.cos(ang) * 235, vy: Math.sin(ang) * 235,
          dmg: e.damage, ttl: 2.2, kind: 'poison', r: 7 });
      }
    } else if (chasePlayer) {
      if (dPlayer > e.r + p.r - 2) moveEnemy(e, p.x, p.y, dt);
      else if (e.attackTimer <= 0) {
        e.attackTimer = 0.9;
        hurtPlayer(e.damage);
        if (G.state !== 'playing') return;
      }
    } else {
      if (dCastle > castle.r + e.r - 4) moveEnemy(e, castle.x, castle.y, dt);
      else if (e.attackTimer <= 0) {
        e.attackTimer = 1.0;
        hurtCastle(e.damage);
        burst(castle.x + rand(-30, 30), castle.y + rand(-10, 34), '#b8a37e', 5, 90);
        if (G.state !== 'playing') return;
      }
      // Boss tiện tay đánh tướng nếu áp sát
      if (e.type === 'boss' && dPlayer < e.r + p.r + 6 && e.attackTimer <= 0) {
        e.attackTimer = 1.1;
        hurtPlayer(e.damage * 0.8);
        if (G.state !== 'playing') return;
      }
    }

    if (e.type === 'boss' && G.mode !== 'defense') {
      // Boss săn boss/tháp/thế giới/bang: lao thẳng vào tướng theo chu kỳ.
      e.chargeTimer -= dt;
      if (e.chargeState === 'telegraph') {
        e.chargeStateTimer -= dt;
        if (e.chargeStateTimer <= 0) {
          e.chargeState = 'charging';
          e.chargeStateTimer = 0.55;
          const ang = Math.atan2(p.y - e.y, p.x - e.x);
          e.chargeVx = Math.cos(ang) * 430;
          e.chargeVy = Math.sin(ang) * 430;
          sfx.boss();
        }
      } else if (e.chargeState === 'charging') {
        e.chargeStateTimer -= dt;
        e.x = clamp(e.x + e.chargeVx * dt, e.r, W - e.r);
        e.y = clamp(e.y + e.chargeVy * dt, e.r, H - e.r);
        burst(e.x, e.y + e.r * 0.6, '#b8a37e', 2, 70);
        if (dPlayer < e.r + p.r + 4 && e.attackTimer <= 0) {
          e.attackTimer = 1.0;
          hurtPlayer(e.damage * 1.15);
          if (G.state !== 'playing') return;
        }
        if (e.chargeStateTimer <= 0) { e.chargeState = null; e.chargeTimer = rand(3.4, 4.6); }
      } else if (e.chargeTimer <= 0 && dPlayer > 130) {
        e.chargeState = 'telegraph';
        e.chargeStateTimer = 0.65;
        addFloater(e.x, e.y - e.r - 18, 'Boss sắp lao tới!', '#ff9d99', 15);
      }
    }
    if (e.type === 'boss') {
      e.radialTimer -= dt;
      if (e.radialTimer <= 0) {
        e.radialTimer = 4.2;
        const n = 14, offset = rand(0, Math.PI * 2);
        for (let i = 0; i < n; i++) {
          const ang = offset + (i / n) * Math.PI * 2;
          G.enemyShots.push({ x: e.x, y: e.y - 10, vx: Math.cos(ang) * 185, vy: Math.sin(ang) * 185,
            dmg: e.damage * 0.55, ttl: 3.4, kind: 'boss', r: 8 });
        }
        addFloater(e.x, e.y - e.r - 16, 'Boss bắn vòng đạn!', '#ff9d99', 15);
        sfx.boss();
      }
      e.summonTimer -= dt;
      if (e.summonTimer <= 0) {
        e.summonTimer = 7.5;
        let summoned = 0;
        for (let i = 0; i < 3; i++) {
          if (spawnEnemy(Math.random() < 0.6 ? 'goblin' : 'orc')) {
            const m = G.enemies[G.enemies.length - 1];
            m.x = clamp(e.x + rand(-70, 70), 20, W - 20);
            m.y = clamp(e.y + rand(-70, 70), 20, H - 20);
            summoned++;
          }
        }
        if (summoned) addFloater(e.x, e.y - e.r - 16, 'Boss gọi viện binh!', '#ff9d99', 15);
      }
    }
  }
  // Tách quái chồng nhau (giới hạn số lượng nên O(n²) vẫn mượt)
  for (let i = 0; i < G.enemies.length; i++) {
    for (let j = i + 1; j < G.enemies.length; j++) {
      const a = G.enemies[i], b = G.enemies[j];
      const dx = b.x - a.x, dy = b.y - a.y;
      const d = Math.hypot(dx, dy), min = (a.r + b.r) * 0.82;
      if (d > 0.01 && d < min) {
        const push = ((min - d) / d) * 0.5;
        a.x -= dx * push * 0.5; a.y -= dy * push * 0.5;
        b.x += dx * push * 0.5; b.y += dy * push * 0.5;
      }
    }
  }
  G.enemies = G.enemies.filter((e) => !e.dead);
  if (G.bossRef && G.bossRef.dead) G.bossRef = null;

  /* Tên của tướng/tháp, cầu phép của gậy */
  for (const a of G.arrows) {
    a.x += a.vx * dt; a.y += a.vy * dt; a.ttl -= dt;
    if (a.effectId && EFFECT_VISUALS[a.effectId] && Math.random() < 0.75) {
      const visual = EFFECT_VISUALS[a.effectId];
      const rainbowColors = ['#e0524d', '#e8762d', '#facc15', '#6fbf5a', '#5aa7e8', '#a855f7'];
      G.particles.push({
        x: a.x, y: a.y, vx: rand(-16, 16), vy: rand(-16, 16),
        ttl: rand(0.2, 0.42),
        color: a.effectId === 'effect_rainbow'
          ? rainbowColors[Math.floor(performance.now() / 90) % rainbowColors.length]
          : (Math.random() < 0.5 ? visual.color : visual.trail),
        r: a.orb ? rand(2.6, 4.4) : rand(1.6, 3),
      });
    }
    let hit = null;
    for (const e of G.enemies) {
      if (a.pierce && a.hitSet && a.hitSet.has(e)) continue;
      if (!e.dead && dist2(a.x, a.y, e.x, e.y) <= (e.r + (a.orb ? 9 : 5)) * (e.r + (a.orb ? 9 : 5))) {
        hit = e;
        break;
      }
    }
    if (hit || (a.orb && a.ttl <= 0)) {
      if (a.orb) {
        // Cầu phép nổ lan: quái trong bán kính AoE ăn sát thương giảm dần.
        const aoe = a.aoe || 74;
        G.effects.push({ kind: 'blast', x: a.x, y: a.y, r: aoe, ttl: 0.32, maxTtl: 0.32,
          color: a.effectId && EFFECT_VISUALS[a.effectId] ? EFFECT_VISUALS[a.effectId].color : '#a678e8' });
        burst(a.x, a.y, a.effectId && EFFECT_VISUALS[a.effectId] ? EFFECT_VISUALS[a.effectId].color : '#a678e8', 16, 170);
        [...G.enemies].forEach((e) => {
          const d = Math.hypot(e.x - a.x, e.y - a.y);
          if (d <= aoe + e.r) {
            const falloff = clamp(1 - (d / (aoe + e.r)) * 0.55, 0.45, 1);
            const dmg = a.dmg * falloff;
            damageEnemy(e, dmg, a.crit && e === hit);
            applyEffectHit(e, dmg);
          }
        });
        sfx.hit();
      } else if (hit) {
        damageEnemy(hit, a.dmg, a.crit);
        applyEffectHit(hit, a.dmg);
        burst(a.x, a.y, a.crit ? '#ffd94d'
          : (a.effectId && EFFECT_VISUALS[a.effectId] ? EFFECT_VISUALS[a.effectId].color : '#f3e7cf'), 3, 80);
        if (a.pierce) {
          if (!a.hitSet) a.hitSet = new Set();
          a.hitSet.add(hit);
          continue;
        }
      }
      a.ttl = 0;
    }
  }
  G.arrows = G.arrows.filter((a) => a.ttl > 0 && a.x > -30 && a.x < W + 30 && a.y > -30 && a.y < H + 30);
  G.enemies = G.enemies.filter((e) => !e.dead);

  /* Đạn quái */
  for (const s of G.enemyShots) {
    s.x += s.vx * dt; s.y += s.vy * dt; s.ttl -= dt;
    if (dist2(s.x, s.y, p.x, p.y) <= (p.r + s.r) * (p.r + s.r)) {
      s.ttl = 0;
      hurtPlayer(s.dmg);
      burst(s.x, s.y, s.kind === 'poison' ? '#7ee08a' : '#e0524d', 8, 110);
      if (G.state !== 'playing') return;
    } else if (G.mode === 'defense' && s.kind === 'poison' && dist2(s.x, s.y, castle.x, castle.y) <= (castle.r + s.r) * (castle.r + s.r)) {
      s.ttl = 0;
      hurtCastle(s.dmg);
      if (G.state !== 'playing') return;
    }
  }
  G.enemyShots = G.enemyShots.filter((s) => s.ttl > 0 && s.x > -40 && s.x < W + 40 && s.y > -40 && s.y < H + 40);

  /* Nhặt XP / vàng (hút về tướng) */
  for (const pk of G.pickups) {
    pk.bob += dt * 5;
    const d = Math.hypot(p.x - pk.x, p.y - pk.y);
    if (d < 118) {
      const pull = 340 * (1 - d / 140) + 130;
      pk.vx += ((p.x - pk.x) / (d || 1)) * pull * dt * 4;
      pk.vy += ((p.y - pk.y) / (d || 1)) * pull * dt * 4;
    } else { pk.vx *= 0.88; pk.vy *= 0.88; }
    pk.x += pk.vx * dt; pk.y += pk.vy * dt;
    const petDist = G.pet ? Math.hypot(G.pet.x - pk.x, G.pet.y - pk.y) : Infinity;
    if (d < p.r + 14 || petDist < (G.pet ? G.pet.r + 12 : 0)) {
      pk.collected = true;
      if (pk.kind === 'xp') { gainXp(pk.value); sfx.pickup(); }
      else if (pk.kind === 'gems') {
        G.gemsCollected += pk.value;
        addFloater(p.x, p.y - 30, '+◆ ' + pk.value + ' kim cương', '#6fd3f2', 14);
        sfx.gold();
      } else if (pk.kind === 'stones') {
        G.stonesCollected += pk.value;
        addFloater(p.x, p.y - 30, '+⛏ ' + pk.value + ' đá cường hóa', '#7dd3fc', 14);
        sfx.gold();
      } else if (pk.kind === 'stones') {
      ctx.save(); ctx.translate(pk.x, pk.y + bobY);
      ctx.fillStyle = 'rgba(56,189,248,.35)'; ctx.beginPath(); ctx.arc(0, 0, 14, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#38bdf8';
      ctx.beginPath(); ctx.moveTo(-8, 6); ctx.lineTo(-3, -8); ctx.lineTo(5, -5); ctx.lineTo(9, 5); ctx.lineTo(2, 10); ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#dff6ff'; ctx.font = 'bold 9px sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('⛏', 0, 1);
      ctx.restore();
      ctx.fillStyle = '#bdeaff'; ctx.font = 'bold 11px sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.strokeStyle = 'rgba(0,0,0,.7)'; ctx.lineWidth = 3;
      ctx.strokeText('Đá cường hóa', pk.x, pk.y - 24 + bobY);
      ctx.fillText('Đá cường hóa', pk.x, pk.y - 24 + bobY);
    } else if (pk.kind === 'potion') {
        const heal = Math.round(p.maxHp * (pk.value || 25) / 100);
        p.hp = clamp(p.hp + heal, 0, p.maxHp);
        addFloater(p.x, p.y - 30, '+' + heal + ' máu', '#a5e392', 14);
        sfx.pickup();
      } else if (pk.kind === 'item') {
        G.lootCollected.push(String(pk.value));
        addFloater(p.x, p.y - 34, 'Nhặt được: ' + pk.value + '!', '#c084fc', 15);
        burst(p.x, p.y - 16, '#c084fc', 16, 140);
        sfx.levelup();
      } else {
        p.gold += pk.value; G.goldEarned += pk.value;
        addFloater(p.x, p.y - 30, '+' + pk.value + ' vàng', '#ffd94d', 13);
        sfx.gold();
      }
    }
  }
  G.pickups = G.pickups.filter((pk) => !pk.collected);

  updateFx(dt);
  computeScore();
  updateHUD(false);
}
function moveEnemy(e, tx, ty, dt) {
  if (e.chargeState === 'charging' || e.chargeState === 'telegraph') return;
  const dx = tx - e.x, dy = ty - e.y;
  const d = Math.hypot(dx, dy) || 1;
  const slow = e.slowTimer > 0 ? (e.slowFactor || 0.55) : 1;
  e.x += (dx / d) * e.speed * slow * dt;
  e.y += (dy / d) * e.speed * slow * dt;
}
function updateFx(dt) {
  for (const pt of G.particles) { pt.x += pt.vx * dt; pt.y += pt.vy * dt; pt.vy += 130 * dt; pt.ttl -= dt; }
  G.particles = G.particles.filter((pt) => pt.ttl > 0);
  for (const f of G.floaters) { f.y -= 34 * dt; f.ttl -= dt; }
  G.floaters = G.floaters.filter((f) => f.ttl > 0);
  for (const ef of G.effects) ef.ttl -= dt;
  G.effects = G.effects.filter((ef) => ef.ttl > 0);
}

/* ---- Vẽ ---- */
function circle(x, y, r, fill) { ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fillStyle = fill; ctx.fill(); }
function ellipse(x, y, rx, ry, fill) { ctx.beginPath(); ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2); ctx.fillStyle = fill; ctx.fill(); }
function hpBar(x, y, w, ratio, color) {
  ctx.fillStyle = 'rgba(0,0,0,.55)';
  ctx.fillRect(x - w / 2, y, w, 5);
  ctx.fillStyle = color;
  ctx.fillRect(x - w / 2, y, w * clamp(ratio, 0, 1), 5);
}
function render() {
  const p = G.player, castle = G.castle;
  ctx.save();
  if (G.shake > 0) ctx.translate(rand(-G.shake, G.shake) * 0.5, rand(-G.shake, G.shake) * 0.5);

  /* Nền theo theme bản đồ + đường mòn */
  const theme = (G.map && G.map.theme) || {};
  const grad = ctx.createRadialGradient(W / 2, H / 2, 60, W / 2, H / 2, 640);
  grad.addColorStop(0, theme.bg || '#476b34');
  grad.addColorStop(0.55, theme.bg || '#38592a');
  grad.addColorStop(1, theme.bg2 || '#27431f');
  ctx.fillStyle = grad; ctx.fillRect(-20, -20, W + 40, H + 40);
  ctx.strokeStyle = 'rgba(0,0,0,.07)'; ctx.lineWidth = 1;
  for (let x = 0; x <= W; x += 60) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
  for (let y = 0; y <= H; y += 60) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }
  ctx.fillStyle = theme.path || 'rgba(190,160,105,.20)';
  if (G.mode === 'hunt') {
    ctx.fillRect(0, H / 2 - 30, W, 60);
    // Tường ngăn + cổng giữa các khu vực
    for (const [idx, wallX] of [[1, W / 3], [2, (2 * W) / 3]]) {
      const gateOpen = G.hunt.gateOpen && G.hunt.zone === idx;
      const passed = G.hunt.zone > idx;
      ctx.fillStyle = 'rgba(20,14,7,.55)';
      ctx.fillRect(wallX - 7, 0, 14, H / 2 - 52);
      ctx.fillRect(wallX - 7, H / 2 + 52, 14, H / 2 - 52);
      ctx.strokeStyle = theme.accent || '#8fce6a'; ctx.lineWidth = 2;
      ctx.strokeRect(wallX - 7, 0, 14, H / 2 - 52);
      ctx.strokeRect(wallX - 7, H / 2 + 52, 14, H / 2 - 52);
      if (gateOpen || passed) {
        const pulse = 0.35 + Math.sin(performance.now() / 220) * 0.18;
        ctx.fillStyle = 'rgba(126,224,138,' + pulse + ')';
        ctx.fillRect(wallX - 9, H / 2 - 52, 18, 104);
        ctx.fillStyle = '#dfffd9'; ctx.font = 'bold 13px sans-serif';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText('CỔNG', wallX, H / 2 - 64);
      } else {
        ctx.fillStyle = 'rgba(224,82,77,.5)';
        ctx.fillRect(wallX - 7, H / 2 - 52, 14, 104);
        ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 3;
        for (let gy = H / 2 - 44; gy < H / 2 + 52; gy += 16) {
          ctx.beginPath(); ctx.moveTo(wallX - 7, gy); ctx.lineTo(wallX + 7, gy); ctx.stroke();
        }
        ctx.fillStyle = '#ffb3ae'; ctx.font = 'bold 12px sans-serif';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText('KHÓA', wallX, H / 2 - 64);
      }
    }
    // Nhãn khu vực
    ctx.font = 'bold 14px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (let zone = 1; zone <= 3; zone++) {
      const cx = (zone - 0.5) * (W / 3);
      const zoneName = (G.map.zones && G.map.zones[zone - 1]) || ('Khu vực ' + zone);
      ctx.fillStyle = zone === G.hunt.zone ? 'rgba(255,233,168,.95)' : 'rgba(255,255,255,.45)';
      ctx.fillText('Khu ' + zone + ': ' + zoneName, cx, 22);
    }
  } else {
    ctx.beginPath(); ctx.ellipse(castle.x, castle.y, 128, 104, 0, 0, Math.PI * 2); ctx.fill();
    ctx.fillRect(castle.x - 26, castle.y, 52, H - castle.y);
    ctx.fillRect(0, castle.y - 22, castle.x, 44);
    ctx.fillRect(castle.x, castle.y - 22, W - castle.x, 44);
  }

  for (const d of decor) {
    if (d.kind === 'tree') {
      ellipse(d.x, d.y + 12 * d.s, 17 * d.s, 6 * d.s, 'rgba(0,0,0,.22)');
      ctx.fillStyle = '#5a4023'; ctx.fillRect(d.x - 3 * d.s, d.y, 6 * d.s, 15 * d.s);
      circle(d.x, d.y - 12 * d.s, 16 * d.s, theme.decor || '#2e5a26');
      circle(d.x - 10 * d.s, d.y - 4 * d.s, 11 * d.s, '#38682e');
      circle(d.x + 10 * d.s, d.y - 5 * d.s, 12 * d.s, '#31602a');
    } else if (d.kind === 'rock') {
      ellipse(d.x, d.y, 13 * d.s, 9 * d.s, '#7c7f7a');
      ellipse(d.x - 4 * d.s, d.y - 3 * d.s, 8 * d.s, 5 * d.s, '#969a93');
    } else {
      ctx.strokeStyle = theme.accent || 'rgba(140,200,105,.55)'; ctx.globalAlpha = 0.55; ctx.lineWidth = 2;
      for (let i = -1; i <= 1; i++) {
        ctx.beginPath(); ctx.moveTo(d.x + i * 5, d.y);
        ctx.quadraticCurveTo(d.x + i * 7, d.y - 9 * d.s, d.x + i * 9, d.y - 13 * d.s); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }
  }

  /* Vòng lửa */
  if (G.skillLevels.fireRing > 0 && (G.state === 'playing' || G.state === 'paused' || G.state === 'levelup')) {
    const ringR = 74 + G.skillLevels.fireRing * 11;
    ctx.beginPath(); ctx.ellipse(p.x, p.y, ringR, ringR * 0.82, 0, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(232,118,45,.65)'; ctx.lineWidth = 3; ctx.stroke();
    ctx.fillStyle = 'rgba(232,118,45,.07)'; ctx.fill();
  }

  /* Đồ nhặt */
  for (const pk of G.pickups) {
    const bobY = Math.sin(pk.bob) * 2.5;
    if (pk.kind === 'xp') {
      ctx.save(); ctx.translate(pk.x, pk.y + bobY); ctx.rotate(Math.PI / 4);
      ctx.fillStyle = '#7ee08a'; ctx.fillRect(-5, -5, 10, 10);
      ctx.fillStyle = '#d9ffd9'; ctx.fillRect(-2.5, -2.5, 5, 5);
      ctx.restore();
    } else if (pk.kind === 'gems') {
      ctx.save(); ctx.translate(pk.x, pk.y + bobY);
      ctx.fillStyle = 'rgba(111,211,242,.35)'; ctx.beginPath(); ctx.arc(0, 0, 13, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#6fd3f2';
      ctx.beginPath(); ctx.moveTo(0, -10); ctx.lineTo(7, -2); ctx.lineTo(0, 11); ctx.lineTo(-7, -2); ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#dff6ff';
      ctx.beginPath(); ctx.moveTo(0, -10); ctx.lineTo(7, -2); ctx.lineTo(-7, -2); ctx.closePath(); ctx.fill();
      ctx.restore();
    } else if (pk.kind === 'stones') {
      ctx.save(); ctx.translate(pk.x, pk.y + bobY);
      ctx.fillStyle = 'rgba(56,189,248,.35)'; ctx.beginPath(); ctx.arc(0, 0, 14, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#38bdf8';
      ctx.beginPath(); ctx.moveTo(-8, 6); ctx.lineTo(-3, -8); ctx.lineTo(5, -5);
      ctx.lineTo(9, 5); ctx.lineTo(2, 10); ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#dff6ff'; ctx.font = 'bold 9px sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('⛏', 0, 1);
      ctx.restore();
    } else if (pk.kind === 'potion') {
      ctx.save(); ctx.translate(pk.x, pk.y + bobY);
      ctx.fillStyle = 'rgba(224,82,77,.3)'; ctx.beginPath(); ctx.arc(0, 0, 13, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#8d2f2c'; ctx.beginPath(); ctx.roundRect(-6, -3, 12, 14, 5); ctx.fill();
      ctx.fillStyle = '#e0524d'; ctx.beginPath(); ctx.roundRect(-4.5, 1, 9, 8, 4); ctx.fill();
      ctx.fillStyle = '#c7ccd4'; ctx.fillRect(-2.5, -9, 5, 6);
      ctx.fillStyle = '#fff'; ctx.font = 'bold 9px sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('+', 0, 5);
      ctx.restore();
    } else if (pk.kind === 'item') {
      const pulse = 15 + Math.sin(performance.now() / 200) * 2.5;
      ctx.save(); ctx.translate(pk.x, pk.y + bobY);
      ctx.fillStyle = 'rgba(192,132,252,.32)'; ctx.beginPath(); ctx.arc(0, 0, pulse, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = '#c084fc'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(0, 0, pulse, 0, Math.PI * 2); ctx.stroke();
      ctx.fillStyle = '#3a2a16'; ctx.beginPath(); ctx.roundRect(-11, -6, 22, 15, 3); ctx.fill();
      ctx.fillStyle = '#e8b93e'; ctx.fillRect(-11, -2, 22, 3);
      ctx.fillStyle = '#ffe9a8'; ctx.font = 'bold 10px sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(String(pk.value).charAt(0), 0, 4);
      ctx.restore();
      ctx.fillStyle = '#e9d5ff'; ctx.font = 'bold 11px sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.strokeStyle = 'rgba(0,0,0,.7)'; ctx.lineWidth = 3;
      ctx.strokeText(String(pk.value), pk.x, pk.y - 24 + bobY);
      ctx.fillText(String(pk.value), pk.x, pk.y - 24 + bobY);
    } else {
      circle(pk.x, pk.y + bobY, 7, '#e8b93e');
      circle(pk.x, pk.y + bobY, 4.5, '#f7dc7d');
      ctx.fillStyle = '#8a5f0c'; ctx.font = 'bold 8px sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText('V', pk.x, pk.y + bobY + 0.5);
    }
  }

  /* Tháp */
  for (const t of G.towers) drawTower(t);
  if (G.selectedTower && performance.now() < G.selectedUntil) {
    ctx.beginPath(); ctx.arc(G.selectedTower.x, G.selectedTower.y, G.selectedTower.range, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(232,185,62,.8)'; ctx.lineWidth = 2; ctx.setLineDash([7, 6]); ctx.stroke(); ctx.setLineDash([]);
    ctx.fillStyle = 'rgba(232,185,62,.07)'; ctx.fill();
  }

  if (G.mode === 'defense') drawCastle(castle);
  if (G.mode === 'arena') {
    // Sân đấu trường: vòng tròn giữa sân.
    ctx.beginPath(); ctx.ellipse(W / 2, H / 2, 330, 235, 0, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(232,185,62,.55)'; ctx.lineWidth = 3; ctx.stroke();
    ctx.fillStyle = 'rgba(232,185,62,.05)'; ctx.fill();
    ctx.fillStyle = 'rgba(255,233,168,.8)'; ctx.font = 'bold 15px sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText('⚔ ĐẤU TRƯỜNG ⚔', W / 2, 34);
  }
  const sorted = [...G.enemies].sort((a, b) => a.y - b.y);
  for (const e of sorted) {
    if (e.type === 'opponent') drawOpponent(e);
    else drawEnemy(e);
  }
  drawPet();
  drawPlayer(p);

  /* Tên */
  ctx.lineCap = 'round';
  for (const a of G.arrows) {
    const ang = Math.atan2(a.vy, a.vx);
    const visual = a.effectId ? EFFECT_VISUALS[a.effectId] : null;
    if (a.orb) {
      const orbColor = visual ? visual.color : '#a678e8';
      circle(a.x, a.y, 13, orbColor + '55');
      circle(a.x, a.y, 8.5, orbColor);
      circle(a.x - 2.5, a.y - 2.5, 3.2, visual ? visual.trail : '#e9d5ff');
      continue;
    }
    ctx.strokeStyle = a.crit ? '#ffd94d' : (a.fromTower ? '#c9e4ff' : (visual ? visual.color : '#f3e7cf'));
    ctx.lineWidth = a.crit ? 3.4 : 2.6;
    ctx.beginPath();
    ctx.moveTo(a.x - Math.cos(ang) * 13, a.y - Math.sin(ang) * 13);
    ctx.lineTo(a.x, a.y); ctx.stroke();
    circle(a.x, a.y, visual ? 3 : 2.2, a.crit ? '#ffd94d' : (visual ? visual.trail : '#fff'));
  }
  /* Đạn quái */
  for (const s of G.enemyShots) {
    circle(s.x, s.y, s.r + 3, s.kind === 'poison' ? 'rgba(126,224,138,.30)' : 'rgba(224,82,77,.32)');
    circle(s.x, s.y, s.r, s.kind === 'poison' ? '#58b368' : '#e0524d');
    circle(s.x - 2, s.y - 2, 2.4, 'rgba(255,255,255,.75)');
  }

  /* Hiệu ứng kỹ năng */
  for (const ef of G.effects) {
    const alpha = clamp(ef.ttl / ef.maxTtl, 0, 1);
    if (ef.kind === 'rain') {
      ctx.beginPath(); ctx.arc(ef.x, ef.y, ef.r, 0, Math.PI * 2);
      ctx.fillStyle = 'rgba(232,185,62,' + (0.13 * alpha) + ')'; ctx.fill();
      ctx.strokeStyle = 'rgba(255,217,77,' + (0.85 * alpha) + ')'; ctx.lineWidth = 2.4;
      for (let i = 0; i < 16; i++) {
        const a = (i / 16) * Math.PI * 2 + ef.ttl * 3;
        const rx = ef.x + Math.cos(a) * ef.r * (0.25 + ((i * 37) % 70) / 100);
        const ry = ef.y + Math.sin(a) * ef.r * 0.8 * (0.25 + ((i * 53) % 70) / 100);
        ctx.beginPath(); ctx.moveTo(rx + 16, ry - 42); ctx.lineTo(rx, ry); ctx.stroke();
      }
    } else if (ef.kind === 'slash') {
      // Vệt chém kiếm theo màu hiệu ứng đang chọn.
      ctx.beginPath();
      ctx.arc(ef.x, ef.y, ef.r, ef.angle - ef.arc, ef.angle + ef.arc);
      ctx.strokeStyle = ef.color; ctx.globalAlpha = alpha * 0.9; ctx.lineWidth = 9;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(ef.x, ef.y, ef.r * 0.78, ef.angle - ef.arc * 0.92, ef.angle + ef.arc * 0.92);
      ctx.strokeStyle = '#ffffff'; ctx.globalAlpha = alpha * 0.55; ctx.lineWidth = 3.5;
      ctx.stroke();
      ctx.globalAlpha = 1;
    } else if (ef.kind === 'blast') {
      const rr = ef.r * (1.15 - alpha * 0.35);
      ctx.beginPath(); ctx.arc(ef.x, ef.y, rr, 0, Math.PI * 2);
      ctx.fillStyle = ef.color; ctx.globalAlpha = alpha * 0.28; ctx.fill();
      ctx.strokeStyle = ef.color; ctx.globalAlpha = alpha * 0.9; ctx.lineWidth = 3.5; ctx.stroke();
      ctx.globalAlpha = 1;
    } else if (ef.kind === 'bolt') {
      ctx.strokeStyle = 'rgba(170,220,255,' + alpha + ')'; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(ef.x1, ef.y1);
      const segs = 5;
      for (let i = 1; i < segs; i++) {
        const t = i / segs;
        ctx.lineTo(ef.x1 + (ef.x2 - ef.x1) * t + rand(-13, 13), ef.y1 + (ef.y2 - ef.y1) * t + rand(-13, 13));
      }
      ctx.lineTo(ef.x2, ef.y2); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,255,255,' + alpha + ')'; ctx.lineWidth = 1.3; ctx.stroke();
    }
  }

  for (const pt of G.particles) {
    ctx.globalAlpha = clamp(pt.ttl * 2.2, 0, 1);
    circle(pt.x, pt.y, pt.r, pt.color);
  }
  ctx.globalAlpha = 1;

  /* Ghost xây tháp */
  if (G.buildMode && G.hover && G.state === 'playing') drawBuildGhost();

  /* Joystick cảm ứng */
  if (joystick) {
    circle(joystick.ox, joystick.oy, 46, 'rgba(255,255,255,.10)');
    ctx.beginPath(); ctx.arc(joystick.ox, joystick.oy, 46, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(255,255,255,.45)'; ctx.lineWidth = 2; ctx.stroke();
    circle(joystick.ox + joystick.dx * 34, joystick.oy + joystick.dy * 34, 20, 'rgba(232,185,62,.75)');
  }

  for (const f of G.floaters) {
    ctx.globalAlpha = clamp(f.ttl / f.maxTtl, 0, 1);
    ctx.font = 'bold ' + f.size + 'px sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.strokeStyle = 'rgba(0,0,0,.7)'; ctx.lineWidth = 3.5;
    ctx.strokeText(f.text, f.x, f.y);
    ctx.fillStyle = f.color; ctx.fillText(f.text, f.x, f.y);
  }
  ctx.globalAlpha = 1;
  ctx.restore();

  /* Thanh máu boss */
  if (G.bossRef && !G.bossRef.dead) {
    const bw = Math.min(520, W - 160), bx = (W - bw) / 2;
    ctx.fillStyle = 'rgba(0,0,0,.6)';
    ctx.beginPath(); ctx.roundRect(bx - 4, 12, bw + 8, 30, 8); ctx.fill();
    ctx.fillStyle = '#5e1412'; ctx.fillRect(bx, 26, bw, 9);
    ctx.fillStyle = '#e0524d'; ctx.fillRect(bx, 26, bw * clamp(G.bossRef.hp / G.bossRef.maxHp, 0, 1), 9);
    ctx.fillStyle = '#ffe9a8'; ctx.font = 'bold 13px sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(String(G.bossRef.name || 'BOSS').toUpperCase() +
      (G.mode === 'hunt' ? ' — KHU VỰC ' + G.hunt.zone + '/3'
        : G.mode === 'tower' ? ' — TẦNG ' + G.wave
        : G.mode === 'worldboss' ? ' — BOSS THẾ GIỚI'
        : G.mode === 'guildboss' ? ' — BOSS BANG'
        : ' — WAVE ' + G.wave), W / 2, 20);
  }
}
function drawCastle(c) {
  const flash = c.hurtFlash > 0;
  ellipse(c.x, c.y + 44, 66, 16, 'rgba(0,0,0,.28)');
  const stone = flash ? '#c9a0a0' : '#9aa0a8', stoneDark = flash ? '#a87f7f' : '#767d87', roof = '#8c3b34';
  // Tường chính
  ctx.fillStyle = stone;
  ctx.beginPath(); ctx.roundRect(c.x - 46, c.y - 26, 92, 72, 7); ctx.fill();
  ctx.fillStyle = stoneDark;
  for (let i = 0; i < 5; i++) ctx.fillRect(c.x - 46 + i * 19, c.y - 38, 13, 14);
  ctx.strokeStyle = 'rgba(0,0,0,.18)'; ctx.lineWidth = 1.4;
  for (let y = c.y - 8; y < c.y + 42; y += 14) { ctx.beginPath(); ctx.moveTo(c.x - 46, y); ctx.lineTo(c.x + 46, y); ctx.stroke(); }
  // Tháp hai bên
  for (const sx of [-56, 56]) {
    ctx.fillStyle = stone;
    ctx.beginPath(); ctx.roundRect(c.x + sx - 15, c.y - 46, 30, 92, 5); ctx.fill();
    ctx.fillStyle = roof;
    ctx.beginPath();
    ctx.moveTo(c.x + sx - 19, c.y - 44); ctx.lineTo(c.x + sx, c.y - 74); ctx.lineTo(c.x + sx + 19, c.y - 44);
    ctx.closePath(); ctx.fill();
    ctx.fillStyle = '#2b1d0e';
    ctx.beginPath(); ctx.roundRect(c.x + sx - 4, c.y - 34, 8, 13, 4); ctx.fill();
  }
  // Tháp trung tâm + cờ
  ctx.fillStyle = stone;
  ctx.beginPath(); ctx.roundRect(c.x - 19, c.y - 66, 38, 48, 5); ctx.fill();
  ctx.fillStyle = roof;
  ctx.beginPath();
  ctx.moveTo(c.x - 24, c.y - 64); ctx.lineTo(c.x, c.y - 98); ctx.lineTo(c.x + 24, c.y - 64);
  ctx.closePath(); ctx.fill();
  ctx.strokeStyle = '#5a4023'; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(c.x, c.y - 98); ctx.lineTo(c.x, c.y - 118); ctx.stroke();
  const wave = Math.sin(performance.now() / 240) * 3;
  ctx.fillStyle = '#e8b93e';
  ctx.beginPath();
  ctx.moveTo(c.x, c.y - 118); ctx.lineTo(c.x + 26, c.y - 111 + wave); ctx.lineTo(c.x, c.y - 104);
  ctx.closePath(); ctx.fill();
  // Cổng + cửa sổ
  ctx.fillStyle = '#3a2812';
  ctx.beginPath(); ctx.roundRect(c.x - 13, c.y + 8, 26, 38, 12); ctx.fill();
  ctx.strokeStyle = '#241703'; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(c.x, c.y + 10); ctx.lineTo(c.x, c.y + 46); ctx.stroke();
  ctx.fillStyle = '#ffd94d';
  ctx.beginPath(); ctx.roundRect(c.x - 5, c.y - 52, 10, 15, 5); ctx.fill();
  if (c.hp < c.maxHp) hpBar(c.x, c.y + 54, 104, c.hp / c.maxHp, '#5aa7e8');
}
function drawTower(t) {
  ellipse(t.x, t.y + 20, 26, 8, 'rgba(0,0,0,.28)');
  ctx.fillStyle = '#8d939c';
  ctx.beginPath(); ctx.roundRect(t.x - 17, t.y - 24, 34, 46, 5); ctx.fill();
  ctx.fillStyle = '#6e757f';
  for (let i = 0; i < 3; i++) ctx.fillRect(t.x - 17 + i * 12, t.y - 33, 9, 11);
  ctx.fillStyle = '#7a4a21';
  ctx.beginPath(); ctx.roundRect(t.x - 20, t.y - 38, 40, 9, 3); ctx.fill();
  // Lính cung trên tháp
  circle(t.x, t.y - 44, 8, '#e8c39a');
  ctx.fillStyle = '#3b78d6';
  ctx.beginPath(); ctx.arc(t.x, t.y - 46, 8, Math.PI, 0); ctx.fill();
  ctx.save(); ctx.translate(t.x, t.y - 42); ctx.rotate(t.angle || 0);
  ctx.strokeStyle = '#5a4023'; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(9, 0, 10, -1.15, 1.15); ctx.stroke();
  ctx.restore();
  ctx.fillStyle = '#3a2812';
  ctx.beginPath(); ctx.roundRect(t.x - 6, t.y + 2, 12, 20, 6); ctx.fill();
  // Sao cấp tháp
  ctx.fillStyle = '#ffd94d'; ctx.font = 'bold 11px sans-serif';
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText('★'.repeat(t.level), t.x, t.y + 30);
}
/* ---- Vẽ pet / thú cưỡi / cánh / đối thủ PvP ---- */
function drawPet() {
  const pet = G.pet;
  if (!pet || !pet.info) return;
  const info = pet.info;
  const visual = info.visual || {};
  const kind = visual.kind || '';
  const bob = Math.abs(Math.sin(pet.walkPhase)) * 3;
  const scale = 1 + info.evolution_stage * 0.22;
  ellipse(pet.x, pet.y + 13 * scale, 15 * scale, 5.5 * scale, 'rgba(0,0,0,.3)');
  ctx.save();
  ctx.translate(pet.x, pet.y - bob);
  ctx.scale(scale, scale);
  if (Math.cos(pet.angle) < 0) ctx.scale(-1, 1);
  const body = visual.body || '#8d99ae';
  const accent = visual.accent || '#ffd94d';
  if (kind === 'dragon' || kind === 'phoenix' || kind === 'bat' || kind === 'fairy') {
    const flap = Math.sin(performance.now() / 150) * 6;
    ctx.fillStyle = kind === 'fairy' ? 'rgba(255,227,240,.75)' : accent;
    for (const side of [-1, 1]) {
      ctx.beginPath();
      ctx.moveTo(side * 4, -6);
      ctx.quadraticCurveTo(side * 24, -20 - flap, side * 27, -2);
      ctx.quadraticCurveTo(side * 16, -4, side * 17, 6);
      ctx.quadraticCurveTo(side * 9, 2, side * 4, 6);
      ctx.closePath(); ctx.fill();
    }
  }
  if (kind === 'slime') {
    ellipse(0, 2, 15, 12 + Math.sin(performance.now() / 220) * 1.6, body);
    ellipse(-4, -3, 6, 4, 'rgba(255,255,255,.45)');
    circle(-4, 0, 2, '#1d1408'); circle(5, 0, 2, '#1d1408');
    ctx.strokeStyle = accent; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(0, 4, 5, 0.15 * Math.PI, 0.85 * Math.PI); ctx.stroke();
  } else if (kind === 'golem') {
    ctx.fillStyle = body;
    ctx.beginPath(); ctx.roundRect(-13, -12, 26, 24, 6); ctx.fill();
    ctx.fillStyle = accent;
    ctx.beginPath(); ctx.roundRect(-9, -22, 18, 13, 4); ctx.fill();
    circle(-4, -16, 2.2, '#ffd94d'); circle(4, -16, 2.2, '#ffd94d');
    ctx.fillStyle = body;
    ctx.beginPath(); ctx.roundRect(-20, -8, 8, 18, 4); ctx.fill();
    ctx.beginPath(); ctx.roundRect(12, -8, 8, 18, 4); ctx.fill();
    circle(0, 0, 4, '#7ee08a');
  } else if (kind === 'fairy') {
    circle(0, -8, 7, '#ffe3f0');
    ctx.fillStyle = body;
    ctx.beginPath(); ctx.moveTo(-7, 12); ctx.lineTo(0, -4); ctx.lineTo(7, 12); ctx.closePath(); ctx.fill();
    circle(-2.5, -9, 1.4, '#1d1408'); circle(2.5, -9, 1.4, '#1d1408');
    ctx.strokeStyle = '#ffd94d'; ctx.lineWidth = 2.4;
    ctx.beginPath(); ctx.moveTo(8, 4); ctx.lineTo(14, -8); ctx.stroke();
    circle(15, -10, 3, '#ffd94d');
  } else {
    // Bốn chân: sói / dơi / phượng / kỳ lân / rồng.
    ctx.strokeStyle = accent; ctx.lineWidth = 4; ctx.lineCap = 'round';
    const legSwing = Math.sin(pet.walkPhase) * 5;
    ctx.beginPath(); ctx.moveTo(-8, 7); ctx.lineTo(-9 + legSwing, 14); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(8, 7); ctx.lineTo(9 - legSwing, 14); ctx.stroke();
    ellipse(0, 0, 16, 10.5, body);
    circle(15, -7, 8.5, body);
    // Tai / sừng / mào theo loại.
    ctx.fillStyle = accent;
    if (kind === 'unicorn') {
      ctx.beginPath(); ctx.moveTo(18, -14); ctx.lineTo(25, -27); ctx.lineTo(21, -12); ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#ec7fb0';
      ctx.beginPath(); ctx.moveTo(8, -13); ctx.quadraticCurveTo(2, -2, 6, 8);
      ctx.quadraticCurveTo(11, -2, 12, -12); ctx.closePath(); ctx.fill();
    } else if (kind === 'dragon') {
      for (const sx of [10, 18]) {
        ctx.beginPath(); ctx.moveTo(sx, -13); ctx.lineTo(sx + 3, -23); ctx.lineTo(sx + 6, -12);
        ctx.closePath(); ctx.fill();
      }
      ctx.fillStyle = accent;
      ctx.beginPath(); ctx.moveTo(-15, -2); ctx.lineTo(-27, -8); ctx.lineTo(-24, 4);
      ctx.lineTo(-15, 5); ctx.closePath(); ctx.fill();
    } else if (kind === 'phoenix') {
      ctx.fillStyle = '#ffd94d';
      ctx.beginPath(); ctx.moveTo(22, -7); ctx.lineTo(31, -4); ctx.lineTo(22, -2); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = '#e8762d'; ctx.lineWidth = 3.4;
      for (let i = -1; i <= 1; i++) {
        ctx.beginPath(); ctx.moveTo(-14, 2 + i * 3);
        ctx.quadraticCurveTo(-26, 6 + i * 6, -30, 14 + i * 5); ctx.stroke();
      }
    } else {
      ctx.beginPath(); ctx.moveTo(9, -13); ctx.lineTo(11, -22); ctx.lineTo(15, -14); ctx.closePath(); ctx.fill();
      ctx.beginPath(); ctx.moveTo(17, -14); ctx.lineTo(21, -22); ctx.lineTo(23, -12); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = accent; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(-15, -3);
      ctx.quadraticCurveTo(-25, -9 + Math.sin(performance.now() / 200) * 3, -27, -1); ctx.stroke();
    }
    circle(18, -8, 1.9, '#1d1408');
    if (kind === 'wolf' || kind === 'bat' || kind === 'dragon') {
      ctx.fillStyle = '#fff';
      ctx.beginPath(); ctx.moveTo(20, -2); ctx.lineTo(22, 3); ctx.lineTo(24, -2); ctx.closePath(); ctx.fill();
    }
  }
  ctx.restore();
  // Tên + cấp pet.
  ctx.font = 'bold 11px sans-serif';
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.strokeStyle = 'rgba(0,0,0,.7)'; ctx.lineWidth = 3;
  const label = info.icon + ' ' + info.name + ' Lv' + info.level;
  ctx.strokeText(label, pet.x, pet.y - 30 * scale - bob);
  ctx.fillStyle = info.rarity_color || '#fff';
  ctx.fillText(label, pet.x, pet.y - 30 * scale - bob);
}
function drawMount(p) {
  const mount = G.mount;
  if (!mount) return;
  const visual = mount.visual || {};
  const kind = visual.kind || 'horse';
  const gallop = p.moving ? Math.abs(Math.sin(p.walkPhase * 1.15)) * 4 : 0;
  const dir = Math.cos(p.angle) < 0 ? -1 : 1;
  ctx.save();
  ctx.translate(p.x, p.y + 8 - gallop);
  ctx.scale(dir, 1);
  const body = visual.body || '#8a5a33';
  const mane = visual.mane || '#5a3a1e';
  if (kind === 'dragon') {
    const flap = Math.sin(performance.now() / 170) * 7;
    ctx.fillStyle = mane;
    for (const side of [-1, 1]) {
      ctx.beginPath();
      ctx.moveTo(side * 6, -12);
      ctx.quadraticCurveTo(side * 38, -34 - flap, side * 44, -10);
      ctx.quadraticCurveTo(side * 26, -12, side * 28, 2);
      ctx.quadraticCurveTo(side * 14, -4, side * 6, 2);
      ctx.closePath(); ctx.fill();
    }
  }
  // Chân
  ctx.strokeStyle = body; ctx.lineWidth = 6; ctx.lineCap = 'round';
  const swing = p.moving ? Math.sin(p.walkPhase * 1.15) * 10 : 0;
  ctx.beginPath(); ctx.moveTo(-16, 8); ctx.lineTo(-18 + swing, 22); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(-8, 9); ctx.lineTo(-9 - swing, 22); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(14, 8); ctx.lineTo(16 - swing, 22); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(21, 7); ctx.lineTo(23 + swing, 21); ctx.stroke();
  // Thân + cổ + đầu
  ellipse(0, 0, 27, 14, body);
  ctx.fillStyle = body;
  ctx.beginPath();
  ctx.moveTo(16, -6); ctx.lineTo(30, -24); ctx.lineTo(40, -20); ctx.lineTo(28, 2);
  ctx.closePath(); ctx.fill();
  ellipse(37, -21, 11, 7, body);
  // Bờm / sừng / tai
  ctx.fillStyle = mane;
  ctx.beginPath();
  ctx.moveTo(15, -8); ctx.quadraticCurveTo(22, -28, 31, -27);
  ctx.quadraticCurveTo(25, -16, 24, -4); ctx.closePath(); ctx.fill();
  if (kind === 'unicorn') {
    ctx.fillStyle = '#ffd94d';
    ctx.beginPath(); ctx.moveTo(42, -27); ctx.lineTo(52, -42); ctx.lineTo(46, -24); ctx.closePath(); ctx.fill();
  } else if (kind === 'dragon') {
    ctx.fillStyle = mane;
    ctx.beginPath(); ctx.moveTo(30, -27); ctx.lineTo(34, -38); ctx.lineTo(38, -26); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = body; ctx.lineWidth = 6;
    ctx.beginPath(); ctx.moveTo(-25, -2);
    ctx.quadraticCurveTo(-42, -8, -48, 4); ctx.stroke();
  } else {
    ctx.beginPath(); ctx.moveTo(30, -27); ctx.lineTo(33, -36); ctx.lineTo(37, -27); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = mane; ctx.lineWidth = 5;
    ctx.beginPath(); ctx.moveTo(-26, -6);
    ctx.quadraticCurveTo(-36, 4, -33, 16); ctx.stroke();
  }
  circle(40, -22, 2, '#1d1408');
  // Yên cương
  ctx.fillStyle = '#7a4a21';
  ctx.beginPath(); ctx.roundRect(-11, -15, 22, 9, 4); ctx.fill();
  ctx.fillStyle = '#e8b93e'; ctx.fillRect(-11, -8, 22, 3);
  ctx.restore();
}
function drawWing(p, bob) {
  const wing = G.wing;
  if (!wing) return;
  const visual = wing.visual || {};
  const flap = Math.sin(performance.now() / 165) * 7;
  const scale = 1 + (wing.enhancement_level || 0) * 0.018;
  ctx.save();
  ctx.translate(p.x, p.y - 10 - bob);
  ctx.scale(scale, scale);
  for (const side of [-1, 1]) {
    ctx.fillStyle = visual.color || '#eef4fb';
    ctx.beginPath();
    ctx.moveTo(side * 6, 0);
    ctx.quadraticCurveTo(side * 34, -34 - flap, side * 46, -16 - flap * 0.4);
    ctx.quadraticCurveTo(side * 34, -12, side * 38, 2);
    ctx.quadraticCurveTo(side * 26, -2, side * 27, 12);
    ctx.quadraticCurveTo(side * 15, 6, side * 6, 12);
    ctx.closePath(); ctx.fill();
    ctx.strokeStyle = visual.accent || '#ffd94d'; ctx.lineWidth = 2; ctx.stroke();
    // Gân cánh
    ctx.strokeStyle = 'rgba(0,0,0,.18)'; ctx.lineWidth = 1.4;
    for (let i = 1; i <= 3; i++) {
      ctx.beginPath(); ctx.moveTo(side * 8, 2);
      ctx.quadraticCurveTo(side * (18 + i * 6), -14 - flap * 0.5, side * (30 + i * 5), -8 + i * 5);
      ctx.stroke();
    }
  }
  ctx.restore();
}
function drawOpponent(e) {
  const bob = Math.abs(Math.sin(e.walkPhase)) * 3;
  const skin = SKIN_VISUALS[e.snapshot.skin] || SKIN_VISUALS.skin_shadow;
  ellipse(e.x, e.y + 17, 17, 6, 'rgba(0,0,0,.3)');
  ctx.strokeStyle = 'rgba(224,82,77,.8)'; ctx.lineWidth = 2.4;
  ctx.beginPath(); ctx.ellipse(e.x, e.y + 14, 24, 9, 0, 0, Math.PI * 2); ctx.stroke();
  if (e.snapshot.selected_wing) {
    const wingItem = { visual: { color: '#5b21b6', accent: '#c084fc' }, enhancement_level: 5 };
    const savedWing = G.wing;
    G.wing = wingItem;
    drawWing(e, bob);
    G.wing = savedWing;
  }
  ctx.strokeStyle = '#33383f'; ctx.lineWidth = 6; ctx.lineCap = 'round';
  const legSwing = Math.sin(e.walkPhase) * 7;
  ctx.beginPath(); ctx.moveTo(e.x - 5, e.y + 8); ctx.lineTo(e.x - 6 + legSwing, e.y + 17); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(e.x + 5, e.y + 8); ctx.lineTo(e.x + 6 - legSwing, e.y + 17); ctx.stroke();
  ctx.fillStyle = skin.cape;
  ctx.beginPath();
  ctx.moveTo(e.x - 14, e.y + 15 - bob); ctx.lineTo(e.x, e.y - 14 - bob);
  ctx.lineTo(e.x + 14, e.y + 15 - bob); ctx.closePath(); ctx.fill();
  circle(e.x, e.y - 4 - bob, 12.5, e.flash > 0 ? '#fff' : skin.body);
  ctx.fillStyle = skin.accent; ctx.fillRect(e.x - 8, e.y + 4 - bob, 16, 4);
  circle(e.x, e.y - 19 - bob, 9.5, '#e8c39a');
  ctx.fillStyle = '#3b3f4a';
  ctx.beginPath(); ctx.arc(e.x, e.y - 20 - bob, 10, Math.PI * 0.95, Math.PI * 2.05); ctx.fill();
  ctx.save(); ctx.translate(e.x, e.y - 6 - bob); ctx.rotate(e.angle);
  if (e.weaponType === 'sword') {
    ctx.strokeStyle = '#5a4023'; ctx.lineWidth = 4.5; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(8, 0); ctx.lineTo(15, 0); ctx.stroke();
    ctx.fillStyle = '#ffb3ae';
    ctx.beginPath(); ctx.moveTo(15, -2.6); ctx.lineTo(42, -1.2); ctx.lineTo(48, 0);
    ctx.lineTo(42, 1.2); ctx.lineTo(15, 2.6); ctx.closePath(); ctx.fill();
  } else if (e.weaponType === 'staff') {
    ctx.strokeStyle = '#5a4023'; ctx.lineWidth = 4; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(4, 12); ctx.lineTo(22, -16); ctx.stroke();
    circle(24, -19, 6, '#a855f7');
    circle(22, -21, 2.2, '#e9d5ff');
  } else {
    ctx.strokeStyle = '#6b4a21'; ctx.lineWidth = 3.6;
    ctx.beginPath(); ctx.arc(13, 0, 15, -1.2, 1.2); ctx.stroke();
  }
  ctx.restore();
  if (e.snapshot.pet) {
    ctx.font = '15px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(e.snapshot.pet.icon, e.x - 34, e.y + 18 - bob);
  }
  ctx.font = 'bold 12px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.strokeStyle = 'rgba(0,0,0,.75)'; ctx.lineWidth = 3.5;
  const label = e.name + ' · ' + (CLASS_INFO[e.classId] ? CLASS_INFO[e.classId].name : '') +
    ' Lv' + e.snapshot.level;
  ctx.strokeText(label, e.x, e.y - 46 - bob);
  ctx.fillStyle = '#ffb3ae'; ctx.fillText(label, e.x, e.y - 46 - bob);
  hpBar(e.x, e.y - 38 - bob, 58, e.hp / e.maxHp, '#e0524d');
}

function drawPlayer(p) {
  const bob = p.moving ? Math.abs(Math.sin(p.walkPhase)) * 3.5 : Math.sin(performance.now() / 420) * 1.2;
  const skin = G.skinVisual || SKIN_VISUALS.skin_default;
  ellipse(p.x, p.y + 17, 17, 6, 'rgba(0,0,0,.3)');
  // Cánh trang bị vỗ sau lưng; thú cưỡi tự xuất hiện dưới chân khi di chuyển
  // (vẫn hiện mờ khi đứng yên để thấy đang cưỡi con gì).
  drawWing(p, bob);
  if (G.mount) {
    if (!p.moving) ctx.globalAlpha = 0.92;
    drawMount(p);
    ctx.globalAlpha = 1;
  }
  // Hào quang skin đặc biệt
  if (skin.ornament === 'aura' || skin.ornament === 'dragon') {
    const pulse = 30 + Math.sin(performance.now() / 260) * 4;
    ctx.beginPath(); ctx.ellipse(p.x, p.y, pulse, pulse * 0.82, 0, 0, Math.PI * 2);
    ctx.strokeStyle = skin.accent; ctx.globalAlpha = 0.5; ctx.lineWidth = 2.5; ctx.stroke();
    ctx.globalAlpha = 1;
  }
  // Cánh (skin lửa/rồng)
  if (skin.ornament === 'wings' || skin.ornament === 'dragon') {
    const flap = Math.sin(performance.now() / 180) * 5;
    ctx.fillStyle = skin.cape;
    for (const side of [-1, 1]) {
      ctx.beginPath();
      ctx.moveTo(p.x + side * 8, p.y - 12 - bob);
      ctx.quadraticCurveTo(p.x + side * 34, p.y - 30 - bob - flap, p.x + side * 38, p.y - 4 - bob);
      ctx.quadraticCurveTo(p.x + side * 24, p.y - 8 - bob, p.x + side * 26, p.y + 8 - bob);
      ctx.quadraticCurveTo(p.x + side * 14, p.y + 2 - bob, p.x + side * 8, p.y + 8 - bob);
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = skin.accent; ctx.lineWidth = 1.6; ctx.stroke();
    }
  }
  // Chân
  ctx.strokeStyle = '#33383f'; ctx.lineWidth = 6; ctx.lineCap = 'round';
  const legSwing = p.moving ? Math.sin(p.walkPhase) * 7 : 0;
  ctx.beginPath(); ctx.moveTo(p.x - 5, p.y + 8); ctx.lineTo(p.x - 6 + legSwing, p.y + 17); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(p.x + 5, p.y + 8); ctx.lineTo(p.x + 6 - legSwing, p.y + 17); ctx.stroke();
  // Áo choàng + thân giáp (màu skin)
  ctx.fillStyle = skin.cape;
  ctx.beginPath();
  ctx.moveTo(p.x - 14, p.y + 15 - bob); ctx.lineTo(p.x, p.y - 14 - bob); ctx.lineTo(p.x + 14, p.y + 15 - bob);
  ctx.closePath(); ctx.fill();
  circle(p.x, p.y - 4 - bob, 12.5, p.hurtFlash > 0 ? '#e0524d' : skin.body);
  ctx.fillStyle = 'rgba(255,255,255,.28)';
  ctx.beginPath(); ctx.roundRect(p.x - 7, p.y - 10 - bob, 14, 12, 5); ctx.fill();
  ctx.fillStyle = skin.accent; ctx.fillRect(p.x - 8, p.y + 4 - bob, 16, 4);
  // Đầu
  circle(p.x, p.y - 19 - bob, 9.5, '#e8c39a');
  // Trang trí đầu theo skin
  if (skin.ornament === 'crown' || skin.ornament === 'dragon') {
    ctx.fillStyle = '#e8b93e';
    ctx.beginPath();
    ctx.moveTo(p.x - 9, p.y - 26 - bob); ctx.lineTo(p.x - 9, p.y - 35 - bob);
    ctx.lineTo(p.x - 4, p.y - 29 - bob); ctx.lineTo(p.x, p.y - 37 - bob);
    ctx.lineTo(p.x + 4, p.y - 29 - bob); ctx.lineTo(p.x + 9, p.y - 35 - bob);
    ctx.lineTo(p.x + 9, p.y - 26 - bob); ctx.closePath(); ctx.fill();
    circle(p.x, p.y - 29 - bob, 2.2, '#e0524d');
  } else if (skin.ornament === 'horns') {
    ctx.strokeStyle = '#171a21'; ctx.lineWidth = 4.5;
    for (const side of [-1, 1]) {
      ctx.beginPath();
      ctx.moveTo(p.x + side * 7, p.y - 25 - bob);
      ctx.quadraticCurveTo(p.x + side * 15, p.y - 34 - bob, p.x + side * 13, p.y - 42 - bob);
      ctx.stroke();
    }
    ctx.fillStyle = '#3b3f4a';
    ctx.beginPath(); ctx.arc(p.x, p.y - 20 - bob, 10, Math.PI * 0.95, Math.PI * 2.05); ctx.fill();
  } else if (skin.ornament === 'halo') {
    ctx.beginPath();
    ctx.ellipse(p.x, p.y - 34 - bob + Math.sin(performance.now() / 300) * 1.6, 10, 3.6, 0, 0, Math.PI * 2);
    ctx.strokeStyle = skin.accent; ctx.lineWidth = 2.6; ctx.stroke();
    ctx.fillStyle = skin.body;
    ctx.beginPath(); ctx.arc(p.x, p.y - 20 - bob, 10, Math.PI * 0.95, Math.PI * 2.05); ctx.fill();
  } else {
    ctx.fillStyle = '#c7ccd4';
    ctx.beginPath(); ctx.arc(p.x, p.y - 20 - bob, 10, Math.PI * 0.95, Math.PI * 2.05); ctx.fill();
    ctx.fillRect(p.x - 10, p.y - 21 - bob, 20, 3.5);
    ctx.strokeStyle = skin.accent; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(p.x, p.y - 30 - bob);
    ctx.quadraticCurveTo(p.x - 9, p.y - 36 - bob, p.x - 13, p.y - 28 - bob); ctx.stroke();
  }
  // Vũ khí cầm tay theo loại đang trang bị, hướng về mục tiêu
  ctx.save(); ctx.translate(p.x, p.y - 6 - bob); ctx.rotate(p.angle);
  if (G.weaponType === 'sword') {
    const swing = p.fireTimer > p.fireInterval - 0.18
      ? -0.9 + (1 - (p.fireTimer - (p.fireInterval - 0.18)) / 0.18) * 1.7 : 0.45;
    ctx.rotate(swing);
    ctx.strokeStyle = '#5a4023'; ctx.lineWidth = 4.5; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(8, 0); ctx.lineTo(15, 0); ctx.stroke();
    ctx.strokeStyle = skin.accent; ctx.lineWidth = 3.5;
    ctx.beginPath(); ctx.moveTo(15, -6); ctx.lineTo(15, 6); ctx.stroke();
    ctx.fillStyle = G.effect ? G.effect.color : '#dfe9f5';
    ctx.beginPath();
    ctx.moveTo(15, -2.6); ctx.lineTo(42, -1.2); ctx.lineTo(48, 0); ctx.lineTo(42, 1.2); ctx.lineTo(15, 2.6);
    ctx.closePath(); ctx.fill();
  } else if (G.weaponType === 'staff') {
    ctx.strokeStyle = '#5a4023'; ctx.lineWidth = 4; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(4, 12); ctx.lineTo(22, -16); ctx.stroke();
    const orbColor = G.effect ? G.effect.color : '#a678e8';
    circle(24, -19, 9, orbColor + '55');
    circle(24, -19, 6, orbColor);
    circle(22, -21, 2.2, G.effect ? G.effect.trail : '#e9d5ff');
  } else {
    ctx.strokeStyle = '#6b4a21'; ctx.lineWidth = 3.6;
    ctx.beginPath(); ctx.arc(13, 0, 15, -1.2, 1.2); ctx.stroke();
    ctx.strokeStyle = 'rgba(255,255,255,.8)'; ctx.lineWidth = 1.3;
    const bx = 13 + Math.cos(1.2) * 15, by = Math.sin(1.2) * 15;
    ctx.beginPath(); ctx.moveTo(bx, -by); ctx.lineTo(9, 0); ctx.lineTo(bx, by); ctx.stroke();
  }
  ctx.restore();
  if (p.hp < p.maxHp) hpBar(p.x, p.y - 42 - bob, 44, p.hp / p.maxHp, '#6fbf5a');
}
function drawEnemy(e) {
  const bob = Math.abs(Math.sin(e.walkPhase)) * 2.6;
  const flash = e.flash > 0;
  ellipse(e.x, e.y + e.r * 0.92, e.r * 0.95, e.r * 0.34, 'rgba(0,0,0,.3)');
  if (e.tint) {
    ctx.beginPath(); ctx.ellipse(e.x, e.y, e.r * 1.08, e.r * 0.95, 0, 0, Math.PI * 2);
    ctx.strokeStyle = e.tint; ctx.globalAlpha = 0.4; ctx.lineWidth = 2.5; ctx.stroke();
    ctx.globalAlpha = 1;
  }
  if (e.slowTimer > 0) {
    ctx.beginPath(); ctx.ellipse(e.x, e.y, e.r * 1.15, e.r, 0, 0, Math.PI * 2);
    ctx.strokeStyle = '#bdeaff'; ctx.globalAlpha = 0.85; ctx.lineWidth = 2.5; ctx.stroke();
    ctx.globalAlpha = 1;
  }
  if (e.chargeState === 'telegraph') {
    const ang = Math.atan2(G.player.y - e.y, G.player.x - e.x);
    ctx.save(); ctx.translate(e.x, e.y); ctx.rotate(ang);
    ctx.fillStyle = 'rgba(224,82,77,.22)';
    ctx.fillRect(0, -e.r * 0.7, 260, e.r * 1.4);
    ctx.restore();
  }
  ctx.save(); ctx.translate(e.x, e.y - bob);
  if (e.type === 'goblin') {
    ctx.fillStyle = flash ? '#fff' : '#5da244';
    // Tai nhọn
    ctx.beginPath(); ctx.moveTo(-9, -12); ctx.lineTo(-22, -18); ctx.lineTo(-11, -4); ctx.closePath(); ctx.fill();
    ctx.beginPath(); ctx.moveTo(9, -12); ctx.lineTo(22, -18); ctx.lineTo(11, -4); ctx.closePath(); ctx.fill();
    circle(0, 2, 12, flash ? '#fff' : '#6fbf5a');            // thân
    ctx.fillStyle = flash ? '#fff' : '#7a4a21';
    ctx.beginPath(); ctx.roundRect(-9, 4, 18, 10, 4); ctx.fill(); // khố da
    circle(0, -10, 9.5, flash ? '#fff' : '#7cc963');          // đầu
    circle(-3.5, -11, 1.8, '#1d1408'); circle(3.5, -11, 1.8, '#1d1408');
    ctx.strokeStyle = '#2e4a1e'; ctx.lineWidth = 1.8;
    ctx.beginPath(); ctx.arc(0, -5, 4, 0.15 * Math.PI, 0.85 * Math.PI); ctx.stroke();
    ctx.strokeStyle = '#c7ccd4'; ctx.lineWidth = 3;          // dao găm
    ctx.beginPath(); ctx.moveTo(11, 6); ctx.lineTo(19, -3); ctx.stroke();
  } else if (e.type === 'orc') {
    circle(0, 4, 19, flash ? '#fff' : '#4a7a3a');
    ctx.fillStyle = flash ? '#fff' : '#5b4a2c';
    ctx.beginPath(); ctx.roundRect(-16, -6, 32, 22, 8); ctx.fill(); // giáp da
    ctx.fillStyle = '#8d939c';
    circle(-15, -10, 8, flash ? '#fff' : '#8d939c'); circle(15, -10, 8, flash ? '#fff' : '#8d939c'); // giáp vai
    circle(0, -15, 12, flash ? '#fff' : '#5da244');
    circle(-4.5, -16, 2.1, '#e0524d'); circle(4.5, -16, 2.1, '#e0524d');
    ctx.fillStyle = '#fff';                                   // nanh
    ctx.beginPath(); ctx.moveTo(-6, -7); ctx.lineTo(-4, -13); ctx.lineTo(-2, -7); ctx.closePath(); ctx.fill();
    ctx.beginPath(); ctx.moveTo(6, -7); ctx.lineTo(4, -13); ctx.lineTo(2, -7); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = '#5a4023'; ctx.lineWidth = 5; ctx.lineCap = 'round'; // chùy
    ctx.beginPath(); ctx.moveTo(18, 8); ctx.lineTo(28, -8); ctx.stroke();
    circle(29, -11, 7, '#6e757f');
  } else if (e.type === 'spitter') {
    ctx.fillStyle = flash ? '#fff' : '#4a3a6b';
    ctx.beginPath(); ctx.moveTo(-13, 16); ctx.lineTo(0, -16); ctx.lineTo(13, 16); ctx.closePath(); ctx.fill(); // áo choàng
    circle(0, -11, 10, flash ? '#fff' : '#5b4a80');           // mũ trùm
    circle(0, -9, 6.5, flash ? '#fff' : '#a8c686');           // mặt
    circle(-2.6, -10, 1.6, '#1d1408'); circle(2.6, -10, 1.6, '#1d1408');
    circle(0, -4, 3, '#58b368');                              // miệng độc
    ctx.strokeStyle = '#5a4023'; ctx.lineWidth = 3.4; ctx.lineCap = 'round'; // gậy
    ctx.beginPath(); ctx.moveTo(13, 14); ctx.lineTo(18, -16); ctx.stroke();
    circle(18, -19, 5, '#7ee08a');
    circle(18, -19, 2.4, '#d9ffd9');
  } else { // boss
    ctx.fillStyle = flash ? '#fff' : '#3f662f';
    ctx.beginPath(); ctx.moveTo(-16, -24); ctx.lineTo(-40, -38); ctx.lineTo(-20, -8); ctx.closePath(); ctx.fill();
    ctx.beginPath(); ctx.moveTo(16, -24); ctx.lineTo(40, -38); ctx.lineTo(20, -8); ctx.closePath(); ctx.fill();
    circle(0, 8, 32, flash ? '#fff' : '#4a7a3a');
    ctx.fillStyle = flash ? '#fff' : '#4a2c2c';
    ctx.beginPath(); ctx.roundRect(-27, -8, 54, 38, 12); ctx.fill(); // giáp chiến
    ctx.fillStyle = '#e8b93e'; ctx.fillRect(-27, 12, 54, 7);
    circle(-27, -16, 13, flash ? '#fff' : '#6e757f'); circle(27, -16, 13, flash ? '#fff' : '#6e757f');
    // Gai giáp vai
    ctx.fillStyle = '#c7ccd4';
    for (const sx of [-27, 27]) {
      ctx.beginPath(); ctx.moveTo(sx - 5, -26); ctx.lineTo(sx, -40); ctx.lineTo(sx + 5, -26); ctx.closePath(); ctx.fill();
    }
    circle(0, -26, 19, flash ? '#fff' : '#5da244');
    // Vương miện
    ctx.fillStyle = '#e8b93e';
    ctx.beginPath();
    ctx.moveTo(-15, -40); ctx.lineTo(-15, -54); ctx.lineTo(-7, -45); ctx.lineTo(0, -58);
    ctx.lineTo(7, -45); ctx.lineTo(15, -54); ctx.lineTo(15, -40); ctx.closePath(); ctx.fill();
    circle(0, -45, 3.4, '#e0524d');
    circle(-7, -27, 3, '#e0524d'); circle(7, -27, 3, '#e0524d');
    ctx.fillStyle = '#fff';
    ctx.beginPath(); ctx.moveTo(-10, -15); ctx.lineTo(-7, -24); ctx.lineTo(-4, -15); ctx.closePath(); ctx.fill();
    ctx.beginPath(); ctx.moveTo(10, -15); ctx.lineTo(7, -24); ctx.lineTo(4, -15); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = '#5a4023'; ctx.lineWidth = 7; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(32, 16); ctx.lineTo(48, -14); ctx.stroke();
    circle(50, -19, 11, '#6e757f');
  }
  ctx.restore();
  if (e.hp < e.maxHp && e.type !== 'boss') {
    hpBar(e.x, e.y - e.r - 15, Math.max(34, e.r * 2), e.hp / e.maxHp, e.type === 'orc' ? '#e8b93e' : '#e0524d');
  }
}
function towerCost() { return Math.max(1, Math.round(Number(G.cfg.tower_cost) || 50)); }
function upgradeCost(t) { return Math.round(towerCost() * 0.85 * t.level); }
function towerAt(x, y) {
  return G.towers.find((t) => dist2(x, y, t.x, t.y) <= 32 * 32) || null;
}
function placementError(x, y) {
  if (x < 34 || x > W - 34 || y < 44 || y > H - 34) return 'Ngoài phạm vi xây dựng';
  if (dist2(x, y, G.castle.x, G.castle.y) < 96 * 96) return 'Quá gần lâu đài';
  if (G.towers.some((t) => dist2(x, y, t.x, t.y) < 52 * 52)) return 'Quá gần tháp khác';
  return null;
}
function drawBuildGhost() {
  const { x, y } = G.hover;
  const existing = towerAt(x, y);
  if (existing) {
    const cost = existing.level >= 5 ? null : upgradeCost(existing);
    ctx.beginPath(); ctx.arc(existing.x, existing.y, existing.range + (cost ? 12 : 0), 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(90,167,232,.9)'; ctx.lineWidth = 2; ctx.setLineDash([7, 6]); ctx.stroke(); ctx.setLineDash([]);
    ctx.fillStyle = 'rgba(90,167,232,.08)'; ctx.fill();
    labelOnCanvas(existing.x, existing.y - 58,
      cost ? 'Nâng cấp tháp Lv' + existing.level + ' → ' + (existing.level + 1) + ' · ' + cost + ' vàng' : 'Tháp đã tối đa (Lv5)');
    return;
  }
  const err = placementError(x, y);
  const afford = G.player.gold >= towerCost();
  const ok = !err && afford;
  ctx.beginPath(); ctx.arc(x, y, 192, 0, Math.PI * 2);
  ctx.strokeStyle = ok ? 'rgba(126,224,138,.9)' : 'rgba(224,82,77,.9)';
  ctx.lineWidth = 2; ctx.setLineDash([7, 6]); ctx.stroke(); ctx.setLineDash([]);
  ctx.fillStyle = ok ? 'rgba(126,224,138,.07)' : 'rgba(224,82,77,.07)'; ctx.fill();
  ctx.globalAlpha = 0.75;
  drawTower({ x, y, level: 1, angle: -Math.PI / 2 });
  ctx.globalAlpha = 1;
  labelOnCanvas(x, y - 58, err || (afford ? 'Xây tháp · ' + towerCost() + ' vàng' : 'Thiếu vàng · cần ' + towerCost()));
}
function labelOnCanvas(x, y, text) {
  ctx.font = 'bold 14px sans-serif';
  const w = ctx.measureText(text).width + 20;
  const lx = clamp(x, w / 2 + 4, W - w / 2 - 4), ly = clamp(y, 18, H - 14);
  ctx.fillStyle = 'rgba(20,14,7,.88)';
  ctx.beginPath(); ctx.roundRect(lx - w / 2, ly - 14, w, 28, 8); ctx.fill();
  ctx.strokeStyle = 'rgba(232,185,62,.7)'; ctx.lineWidth = 1.4; ctx.stroke();
  ctx.fillStyle = '#ffe9a8'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(text, lx, ly + 0.5);
}

/* ---- Kỹ năng lớp nhân vật (mở mỗi 5 cấp, gắn phím 1-4) ---- */
function skillById(id) {
  return classSkills().find((sk) => sk.id === id) || null;
}
function renderSkillBar() {
  const bar = $('skillBar');
  if (!bar) return;
  const cid = currentClassId();
  const cls = cid ? CLASS_INFO[cid] : null;
  if (!currentUser) {
    bar.innerHTML = '<div class="skill-slot locked"><span class="skill-slot-name">' +
      (cls ? cls.icon + ' ' + esc(cls.name) : 'Chưa chọn lớp') +
      '</span><span class="skill-slot-meta">Khách chưa có kỹ năng lớp — đăng nhập, lên cấp để mở kỹ năng mỗi 5 cấp (tối đa cấp 60).</span></div>';
    return;
  }
  if (!cid) {
    bar.innerHTML = '<button class="skill-slot" id="btnPickClass"><span class="skill-slot-name">Chọn lớp nhân vật</span>' +
      '<span class="skill-slot-meta">Đấu sĩ / Cung thủ / Pháp sư — lần đầu miễn phí.</span></button>';
    const btn = $('btnPickClass');
    if (btn) btn.onclick = () => openClassModal(false);
    return;
  }
  const loadout = skillLoadout();
  const skills = classSkills();
  const nextLocked = skills.find((sk) => !sk.unlocked);
  let html = '';
  for (let i = 0; i < 4; i++) {
    const id = loadout[i];
    const sk = id ? skills.find((x) => x.id === id) : null;
    if (!sk) {
      html += '<div class="skill-slot locked"><span class="skill-slot-key">' + (i + 1) + '</span>' +
        '<span class="skill-slot-name">Ô trống</span><span class="skill-slot-meta">' +
        (nextLocked ? 'Mở kỹ năng tiếp theo ở cấp ' + nextLocked.unlock_level + ': ' + esc(nextLocked.name)
                    : 'Vào tab Nhân vật để gắn kỹ năng.') + '</span></div>';
      continue;
    }
    const cdLeft = (G.classSkillCooldowns && G.classSkillCooldowns[sk.id]) || 0;
    const cdTotal = Math.max(1, (sk.cooldown || 10) * ((G.player && G.player.cooldownMul) || 1));
    html += '<button class="skill-slot' + (sk.type === 'ultimate' ? ' ultimate' : '') +
      '" data-cast-skill="' + esc(sk.id) + '" title="' + esc(sk.description || sk.name) + '">' +
      '<span class="skill-slot-key">' + (i + 1) + '</span>' +
      '<span class="skill-slot-name">' + esc(sk.icon || '✦') + ' ' + esc(sk.name) + '</span>' +
      '<span class="skill-slot-meta">' + (sk.type === 'ultimate' ? 'Chiêu cuối · ' : '') +
      'Hồi chiêu ' + sk.cooldown + 's</span>' +
      (cdLeft > 0
        ? '<span class="cd-overlay" style="width:' + Math.round(cdLeft / cdTotal * 100) + '%"></span>' +
          '<span class="cd-text">' + Math.ceil(cdLeft) + 's</span>' : '') +
      '</button>';
  }
  bar.innerHTML = html;
  bar.querySelectorAll('[data-cast-skill]').forEach((b) => {
    b.onclick = () => castClassSkill(b.dataset.castSkill);
  });
}
function densestCluster(radius) {
  if (!G.enemies.length) return null;
  let best = G.enemies[0], bestCount = -1;
  for (const e of G.enemies) {
    let c = 0;
    for (const o of G.enemies) if (dist2(e.x, e.y, o.x, o.y) < radius * radius) c++;
    if (c > bestCount) { bestCount = c; best = e; }
  }
  return best;
}
function areaDamage(x, y, radius, dmg, opts = {}) {
  [...G.enemies].forEach((e) => {
    const d = Math.hypot(e.x - x, e.y - y);
    if (d <= radius + e.r) {
      const falloff = opts.falloff ? clamp(1 - (d / (radius + e.r)) * 0.5, 0.5, 1) : 1;
      damageEnemy(e, dmg * falloff, false);
      if (opts.slow) { e.slowTimer = Math.max(e.slowTimer, opts.slow); e.slowFactor = opts.slowFactor || 0.45; }
      if (opts.freeze) { e.frozenTimer = Math.max(e.frozenTimer || 0, opts.freeze); }
      if (opts.pull) {
        e.x += (x - e.x) * opts.pull;
        e.y += (y - e.y) * opts.pull;
      }
      if (opts.effect) applyEffectHit(e, dmg * falloff);
    }
  });
  G.enemies = G.enemies.filter((e) => !e.dead);
}
function dashPlayer(distance, damage) {
  const p = G.player;
  let dx = 0, dy = 0;
  if (keys.has('a') || keys.has('arrowleft')) dx -= 1;
  if (keys.has('d') || keys.has('arrowright')) dx += 1;
  if (keys.has('w') || keys.has('arrowup')) dy -= 1;
  if (keys.has('s') || keys.has('arrowdown')) dy += 1;
  if (!dx && !dy) { dx = Math.cos(p.angle); dy = Math.sin(p.angle); }
  const len = Math.hypot(dx, dy) || 1;
  const fromX = p.x, fromY = p.y;
  p.x = clamp(p.x + (dx / len) * distance, p.r, W - p.r);
  p.y = clamp(p.y + (dy / len) * distance, p.r, H - p.r);
  if (G.mode === 'hunt') {
    for (const wallX of [W / 3, (2 * W) / 3]) {
      const gateOpen = G.hunt.gateOpen &&
        ((wallX === W / 3 && G.hunt.zone === 1) || (wallX === (2 * W) / 3 && G.hunt.zone === 2));
      if (!gateOpen) {
        if (fromX < wallX && p.x >= wallX - p.r) p.x = wallX - p.r;
        if (fromX > wallX && p.x <= wallX + p.r) p.x = wallX + p.r;
      }
    }
  }
  burst(fromX, fromY, '#bdeaff', 14, 130);
  burst(p.x, p.y, '#ffffff', 14, 130);
  if (damage) areaDamage(p.x, p.y, 105, damage, { effect: true });
  return { dx: dx / len, dy: dy / len };
}
function castClassSkill(skillId) {
  if (G.state !== 'playing') return false;
  const sk = skillById(skillId);
  if (!sk || !sk.unlocked || sk.type === 'passive') {
    if (sk && !sk.unlocked) toast('Kỹ năng ' + sk.name + ' mở ở cấp ' + sk.unlock_level + '.', 'error');
    return false;
  }
  if ((G.classSkillCooldowns[skillId] || 0) > 0) {
    toast(sk.name + ' đang hồi chiêu (' + Math.ceil(G.classSkillCooldowns[skillId]) + 's).');
    return false;
  }
  const p = G.player;
  const dmg = p.damage * playerDamageMul();
  const magicDmg = (p.magic || 0) + p.damage * 0.4;
  const effectColor = G.effect ? G.effect.color : '#ffd94d';
  const cluster = densestCluster(130);
  const cx = cluster ? cluster.x : p.x + Math.cos(p.angle) * 180;
  const cy = cluster ? cluster.y : p.y + Math.sin(p.angle) * 180;
  G.classSkillCooldowns[skillId] = (sk.cooldown || 10) * (p.cooldownMul || 1);
  addFloater(p.x, p.y - 56, (sk.icon || '✦') + ' ' + sk.name + '!', effectColor, 17);
  sfx.levelup();

  switch (skillId) {
    /* Đấu sĩ */
    case 'fighter_spin':
      G.effects.push({ kind: 'slash', x: p.x, y: p.y, angle: p.angle, arc: Math.PI,
        r: p.range + 55, ttl: 0.35, maxTtl: 0.35, color: effectColor });
      areaDamage(p.x, p.y, p.range + 55, dmg * 2.6, { effect: true });
      break;
    case 'fighter_dash':
      p.shield += Math.round(p.maxHp * 0.22);
      dashPlayer(190, dmg * 1.6);
      break;
    case 'fighter_quake':
      G.shake = 9;
      G.effects.push({ kind: 'blast', x: p.x, y: p.y, r: 185, ttl: 0.4, maxTtl: 0.4, color: '#e8762d' });
      areaDamage(p.x, p.y, 185, dmg * 2.2, { slow: 2.2, slowFactor: 0.45, effect: true });
      break;
    case 'fighter_warcry': {
      const heal = Math.round(p.maxHp * 0.25);
      p.hp = clamp(p.hp + heal, 0, p.maxHp);
      p.shield += Math.round(p.maxHp * 0.3);
      p.speedBoostUntil = performance.now() + 5000;
      addFloater(p.x, p.y - 40, '+' + heal + ' máu · khiên!', '#a5e392', 16);
      burst(p.x, p.y - 16, '#a5e392', 26, 170);
      break;
    }
    case 'fighter_skyblade':
      G.effects.push({ kind: 'rain', x: cx, y: cy, r: 150, ttl: 0.6, maxTtl: 0.6 });
      areaDamage(cx, cy, 150, dmg * 3.4, { falloff: true, effect: true });
      break;
    case 'fighter_execute': {
      let target = null, td = Infinity;
      for (const e of G.enemies) {
        const d = dist2(p.x, p.y, e.x, e.y);
        const score = d - (e.type === 'boss' ? 90000 : 0);
        if (score < td) { td = score; target = e; }
      }
      if (target) {
        const missing = 1 - target.hp / target.maxHp;
        G.effects.push({ kind: 'bolt', x1: p.x, y1: p.y - 14, x2: target.x, y2: target.y - 10, ttl: 0.25, maxTtl: 0.25 });
        damageEnemy(target, dmg * (4 + missing * 5), true);
        applyEffectHit(target, dmg * 2);
      }
      break;
    }
    case 'fighter_godform':
      p.buffUntil = performance.now() + 8000;
      p.buffDamageMul = 1.8;
      p.buffArmor = 30;
      p.godFormUntil = performance.now() + 8000;
      p.speedBoostUntil = performance.now() + 8000;
      p.shield += Math.round(p.maxHp * 0.4);
      showBanner('HÓA THẦN CHIẾN BINH!', true);
      burst(p.x, p.y - 24, '#ffd94d', 60, 260);
      break;
    /* Cung thủ */
    case 'archer_rain':
      G.effects.push({ kind: 'rain', x: cx, y: cy, r: 150, ttl: 0.6, maxTtl: 0.6 });
      areaDamage(cx, cy, 150, dmg * 2.8, { falloff: true, effect: true });
      break;
    case 'archer_dash':
      dashPlayer(215, 0);
      p.speedBoostUntil = performance.now() + 3000;
      break;
    case 'archer_pierce': {
      const ang = cluster ? Math.atan2(cluster.y - p.y, cluster.x - p.x) : p.angle;
      for (let i = -1; i <= 1; i++) {
        G.arrows.push({ x: p.x, y: p.y - 6, vx: Math.cos(ang + i * 0.05) * 760,
          vy: Math.sin(ang + i * 0.05) * 760, dmg: dmg * 3.2, crit: true,
          ttl: 0.9, fromTower: false, pierce: true, effectId: G.effectId });
      }
      break;
    }
    case 'archer_trap':
      G.effects.push({ kind: 'blast', x: p.x, y: p.y, r: 165, ttl: 0.5, maxTtl: 0.5, color: '#4fc3e8' });
      areaDamage(p.x, p.y, 165, dmg * 1.9, { freeze: 1.6, slow: 3, slowFactor: 0.35, effect: true });
      break;
    case 'archer_clone':
      for (let i = 0; i < 16; i++) {
        const ang = (i / 16) * Math.PI * 2;
        G.arrows.push({ x: p.x, y: p.y - 8, vx: Math.cos(ang) * 620, vy: Math.sin(ang) * 620,
          dmg: dmg * 1.7, crit: Math.random() < p.critChance, ttl: 0.75,
          fromTower: false, effectId: G.effectId });
      }
      burst(p.x, p.y - 16, '#a5d8ff', 30, 190);
      break;
    case 'archer_explosive':
      G.effects.push({ kind: 'blast', x: cx, y: cy, r: 165, ttl: 0.45, maxTtl: 0.45, color: '#e8762d' });
      areaDamage(cx, cy, 165, dmg * 3.8, { falloff: true, effect: true });
      G.shake = 7;
      break;
    case 'archer_storm':
      showBanner('BÃO TÊN HOÀNG GIA!', true);
      for (let i = 0; i < 5; i++) {
        const target = G.enemies[Math.floor(Math.random() * G.enemies.length)];
        const tx = target ? target.x : rand(80, W - 80);
        const ty = target ? target.y : rand(80, H - 80);
        G.effects.push({ kind: 'rain', x: tx, y: ty, r: 145, ttl: 0.7, maxTtl: 0.7 });
        areaDamage(tx, ty, 145, dmg * 2.6, { falloff: true, effect: true });
      }
      break;
    /* Pháp sư */
    case 'mage_meteor':
      G.effects.push({ kind: 'blast', x: cx, y: cy, r: 165, ttl: 0.5, maxTtl: 0.5, color: '#e8762d' });
      areaDamage(cx, cy, 165, magicDmg * 3.6, { falloff: true, effect: true });
      G.shake = 8;
      break;
    case 'mage_freeze':
      G.effects.push({ kind: 'blast', x: p.x, y: p.y, r: 195, ttl: 0.5, maxTtl: 0.5, color: '#4fc3e8' });
      areaDamage(p.x, p.y, 195, magicDmg * 1.7, { freeze: 2.2, slow: 3.5, slowFactor: 0.4, effect: true });
      break;
    case 'mage_teleport':
      dashPlayer(240, magicDmg * 2.0);
      break;
    case 'mage_blackhole':
      G.effects.push({ kind: 'blast', x: cx, y: cy, r: 210, ttl: 0.8, maxTtl: 0.8, color: '#a855f7' });
      areaDamage(cx, cy, 210, magicDmg * 2.8, { pull: 0.55, slow: 2.5, slowFactor: 0.4, effect: true });
      break;
    case 'mage_storm':
      p.stormUntil = performance.now() + 5000;
      p.stormDps = magicDmg * 1.5;
      showBanner('BÃO MA THUẬT!', false);
      break;
    case 'mage_timestop':
      [...G.enemies].forEach((e) => { e.frozenTimer = Math.max(e.frozenTimer || 0, 3.2); });
      G.effects.push({ kind: 'blast', x: W / 2, y: H / 2, r: 520, ttl: 0.7, maxTtl: 0.7, color: '#a5d8ff' });
      showBanner('NGƯNG ĐỌNG THỜI GIAN!', true);
      break;
    case 'mage_apocalypse':
      showBanner('TẬN THẾ MA THUẬT!', true);
      G.shake = 12;
      for (let i = 0; i < 6; i++) {
        const target = G.enemies[Math.floor(Math.random() * G.enemies.length)];
        const tx = target ? target.x : rand(80, W - 80);
        const ty = target ? target.y : rand(80, H - 80);
        G.effects.push({ kind: 'blast', x: tx, y: ty, r: 155, ttl: 0.6, maxTtl: 0.6, color: '#a855f7' });
        areaDamage(tx, ty, 155, magicDmg * 3.2, { falloff: true, effect: true });
      }
      areaDamage(p.x, p.y, 220, magicDmg * 3.0, { effect: true });
      break;
    default:
      areaDamage(cx, cy, 140, dmg * 2.5, { effect: true });
  }
  G.enemies = G.enemies.filter((e) => !e.dead);
  renderSkillBar();
  updateHUD();
  return true;
}

/* ---- HUD & điều khiển ván ---- */
const hudCache = {};
function setHud(id, value) {
  if (hudCache[id] !== value) { hudCache[id] = value; $(id).textContent = value; }
}
function setBar(fillId, ratio) {
  const v = Math.round(clamp(ratio, 0, 1) * 100) + '%';
  if (hudCache[fillId] !== v) { hudCache[fillId] = v; $(fillId).style.width = v; }
}
function updateHUD() {
  const p = G.player;
  setBar('hudHpFill', p.hp / p.maxHp);
  setHud('hudHpText', Math.ceil(p.hp) + ' / ' + Math.round(p.maxHp));
  if (G.mode === 'arena' && G.opponent) {
    setHud('hudCastleLabel', 'Máu đối thủ');
    setBar('hudCastleFill', G.opponent.hp / G.opponent.maxHp);
    setHud('hudCastleText', Math.ceil(Math.max(0, G.opponent.hp)) + ' / ' + Math.round(G.opponent.maxHp));
    setHud('hudWaveLabel', 'Đấu trường');
    setHud('hudWave', '1v1');
  } else if (G.mode === 'worldboss' || G.mode === 'guildboss') {
    setHud('hudCastleLabel', G.mode === 'worldboss' ? 'Máu boss thế giới' : 'Máu boss bang');
    if (G.bossRef) {
      setBar('hudCastleFill', G.bossRef.hp / G.bossRef.maxHp);
      setHud('hudCastleText', fmtNum(Math.ceil(Math.max(0, G.bossRef.hp))) + ' / ' + fmtNum(G.bossRef.maxHp));
    }
    setHud('hudWaveLabel', 'Sát thương đã gây');
    setHud('hudWave', fmtNum(Math.round(G.damageDealt || 0)));
  } else if (G.mode === 'tower') {
    setHud('hudCastleLabel', G.bossRef ? 'Máu boss tháp' : 'Tầng tháp');
    if (G.bossRef && !G.bossRef.dead) {
      setBar('hudCastleFill', G.bossRef.hp / G.bossRef.maxHp);
      setHud('hudCastleText', Math.ceil(G.bossRef.hp) + ' / ' + Math.round(G.bossRef.maxHp));
    } else {
      setBar('hudCastleFill', (G.wave % 5) / 5);
      setHud('hudCastleText', 'Tầng ' + (G.wave || '—') + ' · boss ở tầng ' +
        (Math.ceil(((G.wave || 1)) / 5) * 5));
    }
    setHud('hudWaveLabel', 'Tầng');
    setHud('hudWave', G.wave ? String(G.wave) : '—');
  } else if (G.mode === 'hunt') {
    setHud('hudCastleLabel', G.bossRef ? 'Máu boss' : 'Khu vực');
    if (G.bossRef && !G.bossRef.dead) {
      setBar('hudCastleFill', G.bossRef.hp / G.bossRef.maxHp);
      setHud('hudCastleText', Math.ceil(G.bossRef.hp) + ' / ' + Math.round(G.bossRef.maxHp));
    } else {
      setBar('hudCastleFill', (G.hunt.zone || 0) / 3);
      setHud('hudCastleText', 'Khu ' + (G.hunt.zone || '—') + ' / 3' + (G.hunt.gateOpen ? ' · cổng mở' : ''));
    }
    setHud('hudWaveLabel', 'Khu vực');
    setHud('hudWave', G.hunt.zone ? G.hunt.zone + ' / 3' : '—');
  } else {
    setHud('hudCastleLabel', 'Máu thành');
    setBar('hudCastleFill', G.castle.hp / G.castle.maxHp);
    setHud('hudCastleText', Math.ceil(G.castle.hp) + ' / ' + Math.round(G.castle.maxHp));
    setHud('hudWaveLabel', 'Wave');
    setHud('hudWave', G.wave ? String(G.wave) + (G.endless ? ' (endless)' : ' / 10') : '—');
  }
  setBar('hudXpFill', p.xp / p.xpNext);
  setHud('hudLevelLabel', 'Cấp ' + p.level);
  setHud('hudXpText', Math.floor(p.xp) + ' / ' + p.xpNext + ' XP');
  setHud('hudEnemies', String(G.enemies.length + G.spawnQueue.length));
  setHud('hudGold', fmtNum(p.gold));
  setHud('hudTime', fmtTime(G.time));
  setHud('hudScore', fmtNum(G.score));
  setHud('hudMapDiff', (G.map ? G.map.name : '—') + ' · ' + (G.diff ? G.diff.name : ''));
  const potionBtn = $('btnPotion');
  if (potionBtn) {
    const total = (G.potions || []).reduce((sum, x) => sum + x.count, 0);
    potionBtn.textContent = 'Bình máu (Q)' + (total ? ' x' + total : '');
    potionBtn.disabled = G.state !== 'playing' || total <= 0;
  }
}
function updateRunSummary() {
  const box = $('runSummary');
  const cls = G.classId ? CLASS_INFO[G.classId] : null;
  const weaponLine = (cls ? cls.icon + ' <strong>' + cls.name + '</strong> cấp ' + (G.accountLevel || 1) + ' · ' : '') +
    'Vũ khí: <strong>' + WEAPON_INFO[G.weaponType || 'bow'].name + '</strong>' +
    (G.effect ? ' · Hiệu ứng <strong style="color:' + G.effect.color + '">' + G.effect.name + '</strong>' : '') +
    '<br>' + esc(G.map ? G.map.name : '') + ' · ' + esc(G.diff ? G.diff.name : '') +
    (G.mode === 'hunt' ? ' · Săn Boss' : G.mode === 'tower' ? ' · Tháp vô tận'
      : G.mode === 'arena' ? ' · Đấu trường PvP'
      : G.mode === 'worldboss' ? ' · Boss thế giới'
      : G.mode === 'guildboss' ? ' · Boss bang' : ' · Thủ thành') +
    (G.pet ? '<br>Pet: ' + G.pet.info.icon + ' <strong>' + esc(G.pet.info.name) +
      '</strong> Lv' + G.pet.info.level : '') +
    (G.mount ? ' · Cưỡi: <strong>' + esc(G.mount.name) + '</strong>' : '') +
    (G.wing ? ' · Cánh: <strong>' + esc(G.wing.display_name || G.wing.name) + '</strong>' : '');
  if (!G.wave && !(G.hunt && G.hunt.zone)) {
    box.innerHTML = weaponLine + '<br><span class="muted">Chưa bắt đầu ván nào.</span>';
    return;
  }
  const skills = SKILLS.filter((sk) => G.skillLevels[sk.id] > 0)
    .map((sk) => sk.name + ' Lv' + G.skillLevels[sk.id]).join(' · ');
  box.innerHTML = weaponLine + '<br>' +
    (G.mode === 'hunt'
      ? 'Khu vực <strong>' + G.hunt.zone + '/3</strong> · Boss đã hạ <strong>' + G.bossKills + '</strong>'
      : G.mode === 'tower'
        ? 'Tầng <strong>' + G.wave + '</strong> · Boss tháp đã hạ <strong>' + G.bossKills + '</strong>'
        : G.mode === 'arena'
          ? 'Đối thủ <strong>' + esc(G.opponent ? G.opponent.name : '') + '</strong> · Sát thương <strong>' +
            fmtNum(Math.round(G.damageDealt || 0)) + '</strong>'
          : (G.mode === 'worldboss' || G.mode === 'guildboss')
            ? 'Sát thương lên boss <strong>' + fmtNum(Math.round(G.damageDealt || 0)) + '</strong>'
            : 'Wave <strong>' + G.wave + '</strong> · Boss <strong>' + G.bossKills + '</strong> · Tháp <strong>' + G.towers.length + '</strong>') +
    ' · Hạ <strong>' + G.kills + '</strong> quái<br>Vàng kiếm: <span class="gold-text">' +
    fmtNum(G.goldEarned) + '</span>' +
    (G.gemsCollected ? ' · Kim cương nhặt: <span class="gem-text">◆ ' + G.gemsCollected + '</span>' : '') +
    (G.stonesCollected ? ' · Đá nhặt: <span class="stone-text">⛏ ' + G.stonesCollected + '</span>' : '') +
    (G.lootCollected.length ? '<br>Đồ đã nhặt: ' + esc(G.lootCollected.join(', ')) : '') +
    '<br>Sát thương ' + Math.round(G.player.damage) + ' · Giáp ' + Math.round(G.player.armor || 0) +
    ' · Tầm ' + Math.round(G.player.range) + ' · Phép ' + Math.round(G.player.magic || 0) + ' · ' +
    (G.weaponType === 'sword' ? 'chém vòng cung' : G.player.projectiles + ' đạn/loạt') +
    ' · Chí mạng ' + Math.round(G.player.critChance * 100) + '%' +
    (skills ? '<br><span class="muted">Kỹ năng: ' + esc(skills) + '</span>' : '');
}
function syncControls() {
  const s = G.state;
  $('btnStartBar').disabled = s === 'playing' || s === 'paused' || s === 'levelup';
  $('btnStartBar').textContent = s === 'menu' ? 'Bắt đầu' : 'Ván mới';
  $('btnPause').disabled = !(s === 'playing' || s === 'paused');
  $('btnPause').textContent = s === 'paused' ? 'Tiếp tục (P)' : 'Tạm dừng (P)';
  $('btnBuild').disabled = s !== 'playing' || G.mode !== 'defense';
  $('btnBuild').classList.toggle('hidden', G.mode !== 'defense');
  const retreatBtn = $('btnRetreat');
  if (retreatBtn) {
    const canRetreat = ['tower', 'arena', 'worldboss', 'guildboss'].includes(G.mode);
    retreatBtn.classList.toggle('hidden', !canRetreat);
    retreatBtn.disabled = s !== 'playing';
    retreatBtn.textContent = G.mode === 'tower' ? 'Rút lui / Nộp kết quả tháp'
      : G.mode === 'arena' ? 'Bỏ cuộc (thua)'
      : 'Rút lui / Nộp sát thương';
  }
  $('btnRestart').disabled = s === 'menu';
}
function updateBuildUI() {
  $('btnBuild').classList.toggle('active-toggle', !!G.buildMode);
  $('btnBuild').textContent = G.buildMode ? 'Đang xây… (B để tắt)' : 'Xây tháp (B)';
  $('canvasWrap').classList.toggle('building', !!G.buildMode);
  $('controlsHint').textContent = G.buildMode
    ? 'Chế độ xây: click chỗ trống để đặt tháp (' + towerCost() + ' vàng), click tháp có sẵn để nâng cấp. B/Esc để thoát.'
    : G.mode === 'hunt'
      ? 'Săn Boss: diệt quái gọi boss khu vực, hạ boss nhặt đồ rồi qua cổng phát sáng. Q dùng bình máu.'
      : G.mode === 'tower'
        ? 'Tháp vô tận: leo tầng càng cao càng khó, mỗi 5 tầng có boss. Rút lui để nộp kết quả nhận thưởng.'
        : G.mode === 'arena'
          ? 'Đấu trường 1v1: WASD né đòn, 1–4 kỹ năng lớp, Q bình máu. Hạ đối thủ để thắng điểm ELO!'
          : (G.mode === 'worldboss' || G.mode === 'guildboss')
            ? 'Đánh boss dùng chung: gây càng nhiều sát thương càng tốt, rút lui hoặc chết vẫn nộp được sát thương.'
            : 'Mẹo: đứng gần quái để hút XP/vàng, nhưng đừng để quái vây lâu đài. Q dùng bình máu.';
  syncControls();
}
function setBuildMode(on) {
  G.buildMode = !!on && G.state === 'playing' && G.mode === 'defense';
  updateBuildUI();
}
function usePotion() {
  if (G.state !== 'playing') return;
  const potion = (G.potions || []).find((x) => x.count > 0);
  if (!potion) { toast('Bạn không còn bình máu nào. Mua ở Cửa hàng → Trang bị & vật phẩm.', 'error'); sfx.error(); return; }
  const p = G.player;
  if (p.hp >= p.maxHp) { toast('Máu đang đầy.'); return; }
  potion.count--;
  const heal = Math.round(p.maxHp * potion.healPct / 100);
  p.hp = clamp(p.hp + heal, 0, p.maxHp);
  if (potion.id === 'potion_elixir') p.speedBoostUntil = performance.now() + 8000;
  addFloater(p.x, p.y - 36, '+' + heal + ' máu', '#a5e392', 16);
  burst(p.x, p.y - 10, '#a5e392', 14, 110);
  sfx.pickup();
  updateHUD();
  // Đồng bộ trừ túi đồ phía server (khách dùng bình thử thì bỏ qua).
  if (currentUser && !potion.guest) {
    api('/api/inventory/consume', { method: 'POST', body: { item_id: potion.id } })
      .then((data) => {
        if (data.profile && currentUser) { currentUser.profile = data.profile; renderAuthArea(); }
      })
      .catch((e) => toast('Đồng bộ bình máu thất bại: ' + e.message, 'error'));
  }
}
async function startRun() {
  ensureAudio();
  if (currentUser && !currentClassId()) {
    openClassModal(true);
    toast('Hãy chọn lớp nhân vật trước khi chơi: Đấu sĩ / Cung thủ / Pháp sư.');
    return;
  }
  if (G.won && !G.submitted && currentUser) await submitRunOnce();
  const btn = $('btnStart');
  btn.disabled = true; btn.textContent = 'Đang tải cấu hình…';
  await Promise.allSettled([loadConfig(), loadMaps()]);
  // Map đã chọn bị khóa (vừa đăng nhập) -> quay về map đầu tiên.
  if (currentUser && selectedMap() && !selectedMap().unlocked) {
    selection.mapId = mapsCatalog[0].id;
    saveSelection();
    renderSelection();
  }
  resetRun();
  $('startOverlay').classList.add('hidden');
  $('endOverlay').classList.add('hidden');
  $('pauseOverlay').classList.add('hidden');
  $('levelUpOverlay').classList.add('hidden');
  G.state = 'playing';
  if (G.mode === 'hunt') {
    startHuntZone(1);
    toast('Săn Boss tại ' + G.map.name + ' — diệt quái để gọi boss khu vực 1!');
  } else if (G.mode === 'arena' && G.special && G.special.opponent) {
    G.wave = 1;
    spawnOpponent(G.special.opponent);
    toast('Đấu trường: hạ ' + G.special.opponent.display_name + ' để thắng điểm ELO!');
  } else if ((G.mode === 'worldboss' || G.mode === 'guildboss') && G.special && G.special.boss) {
    spawnSharedBoss(G.special.boss, G.mode);
    toast('Gây càng nhiều sát thương càng tốt — rút lui/chết vẫn nộp được!');
  } else if (G.mode === 'tower') {
    G.intermission = 2.6;
    startWave(1);
    toast('Tháp vô tận tầng 1 — leo càng cao thưởng càng lớn!');
  } else {
    G.intermission = 2.6;
    startWave(1);
    toast('Wave 1 bắt đầu! Nhấn B để xây tháp khi đủ ' + towerCost() + ' vàng.');
  }
  syncControls(); updateHUD(); updateRunSummary();
  btn.disabled = false; btn.textContent = 'Bắt đầu ván';
}
function pauseGame() {
  if (G.state !== 'playing') return;
  G.state = 'paused';
  setBuildMode(false);
  $('pauseOverlay').classList.remove('hidden');
  syncControls();
}
function resumeGame() {
  if (G.state !== 'paused') return;
  G.state = 'playing';
  $('pauseOverlay').classList.add('hidden');
  syncControls();
}
function togglePause() {
  if (G.state === 'playing') pauseGame();
  else if (G.state === 'paused') resumeGame();
}

/* ---- Lên cấp ---- */
let levelChoices = [];
function openLevelUp() {
  if (G.state !== 'playing' && G.state !== 'levelup') return;
  const available = SKILLS.filter((s) => G.skillLevels[s.id] < s.max);
  if (!available.length) {
    G.pendingLevels = 0;
    G.player.hp = clamp(G.player.hp + 50, 0, G.player.maxHp);
    toast('Đã tối đa mọi kỹ năng — hồi 50 máu thay thế.');
    return;
  }
  G.state = 'levelup';
  const pool = [...available];
  levelChoices = [];
  while (levelChoices.length < Math.min(3, pool.length)) {
    levelChoices.push(pool.splice(Math.floor(Math.random() * pool.length), 1)[0]);
  }
  $('skillChoices').innerHTML = levelChoices.map((s, i) =>
    '<button class="skill-card" data-skill="' + i + '"><span class="skill-key">' + (i + 1) + '</span>' +
    '<h4>' + esc(s.name) + '</h4><p>' + esc(s.desc) + '</p>' +
    '<div class="skill-lv">Hiện tại: Lv' + G.skillLevels[s.id] + ' → Lv' + (G.skillLevels[s.id] + 1) + '/' + s.max + '</div></button>'
  ).join('');
  $('skillChoices').querySelectorAll('[data-skill]').forEach((b) => {
    b.onclick = () => chooseSkill(Number(b.dataset.skill));
  });
  $('levelUpOverlay').classList.remove('hidden');
  sfx.levelup();
  syncControls();
}
function chooseSkill(index) {
  if (G.state !== 'levelup' || !levelChoices[index]) return;
  const skill = levelChoices[index];
  G.skillLevels[skill.id]++;
  skill.apply(G);
  G.pendingLevels = Math.max(0, G.pendingLevels - 1);
  burst(G.player.x, G.player.y - 16, '#ffd94d', 26, 170);
  addFloater(G.player.x, G.player.y - 52, skill.name + ' Lv' + G.skillLevels[skill.id], '#ffd94d', 16);
  $('levelUpOverlay').classList.add('hidden');
  updateHUD(); updateRunSummary();
  if (G.pendingLevels > 0) { G.state = 'playing'; openLevelUp(); }
  else { G.state = 'playing'; syncControls(); }
}

/* ---- Thắng / thua / gửi kết quả ---- */
function fillEndOverlay(title, subtitle) {
  computeScore();
  $('endTitle').textContent = title;
  $('endSubtitle').textContent = subtitle;
  const stat = (num, name) => '<div class="stat-box"><span class="stat-num">' + esc(num) + '</span><span class="stat-name">' + esc(name) + '</span></div>';
  $('endStats').innerHTML = G.mode === 'arena'
    ? stat(G.arenaResult && G.arenaResult.won ? 'THẮNG' : 'THUA', 'Kết quả') +
      stat(fmtNum(Math.round(G.damageDealt || 0)), 'Sát thương gây') +
      stat(Math.round(clamp(G.player.hp / G.player.maxHp, 0, 1) * 100) + '%', 'Máu còn lại') +
      stat(fmtTime(G.time), 'Thời gian') + stat(G.player.level, 'Cấp tướng')
    : (G.mode === 'worldboss' || G.mode === 'guildboss')
      ? stat(fmtNum(Math.round(G.damageDealt || 0)), 'Sát thương lên boss') +
        stat(G.bossKills, 'Boss đã hạ') + stat(fmtNum(G.kills), 'Quái đã hạ') +
        stat(fmtTime(G.time), 'Thời gian') + stat(G.player.level, 'Cấp tướng')
      : stat(fmtNum(G.score), 'Điểm') +
        stat(G.mode === 'hunt' ? (G.hunt.zone + '/3') : G.wave,
          G.mode === 'hunt' ? 'Khu vực đạt' : G.mode === 'tower' ? 'Tầng đạt' : 'Wave đạt') +
        stat(fmtNum(G.kills), 'Quái đã hạ') +
        stat(G.bossKills, 'Boss đã hạ') + stat(fmtNum(G.goldEarned), 'Vàng kiếm') +
        stat(G.mode === 'hunt' ? ('◆ ' + G.gemsCollected) : G.towersBuilt,
          G.mode === 'hunt' ? 'Kim cương nhặt' : G.mode === 'tower' ? 'Boss tháp đã hạ' : 'Tháp đã xây') +
        stat(fmtTime(G.time), 'Thời gian') + stat(G.player.level, 'Cấp tướng');
  $('endLoot').innerHTML = G.lootCollected.length
    ? G.lootCollected.map((name) => '<span class="loot-item rarity-border-epic">' + esc(name) + ' (đã nhặt)</span>').join('')
    : '';
  const allocBtn = $('btnAllocatePoints');
  if (allocBtn) allocBtn.classList.add('hidden');
  $('endOverlay').classList.remove('hidden');
  updateHUD(); updateRunSummary(); syncControls();
}
function victory() {
  G.won = true; G.wonShown = true; G.state = 'won';
  setBuildMode(false);
  sfx.victory();
  burst(G.castle.x, G.castle.y - 90, '#ffd94d', 60, 260);
  $('btnEndless').classList.remove('hidden');
  $('endRewards').textContent = currentUser
    ? 'Tiếp tục endless để phá kỷ lục, hoặc kết thúc để nhận thưởng ngay.'
    : 'Bạn chơi với tư cách khách nên kết quả không được lưu. Đăng nhập ở ván sau để nhận thưởng!';
  fillEndOverlay('Chiến thắng!', 'Vương quốc đã an toàn sau wave 10. Hiệp sĩ huyền thoại là bạn!');
}
function huntVictory() {
  if (G.state === 'over') return;
  G.won = true; G.wonShown = true;
  sfx.victory();
  burst(G.player.x, G.player.y - 40, '#ffd94d', 60, 260);
  gameOver(true, 'Đã tiêu diệt ' + G.map.boss_name + ' và phá đảo ' + G.map.name + '!');
}
function gameOver(won, subtitle) {
  if (G.state === 'over') return;
  G.state = 'over';
  setBuildMode(false);
  $('levelUpOverlay').classList.add('hidden');
  $('btnEndless').classList.add('hidden');
  sfx.defeat();
  $('endRewards').textContent = currentUser ? 'Đang lưu kết quả…' : 'Bạn chơi với tư cách khách nên kết quả không được lưu.';
  fillEndOverlay(
    G.mode === 'hunt' ? (G.won ? 'Phá đảo săn boss!' : 'Săn boss thất bại')
      : G.mode === 'tower' ? 'Tháp vô tận — tầng ' + G.wave
      : G.mode === 'arena' ? (G.arenaResult && G.arenaResult.won ? 'Thắng đấu trường!' : 'Thua đấu trường')
      : G.mode === 'worldboss' ? 'Boss thế giới'
      : G.mode === 'guildboss' ? 'Boss bang hội'
      : (G.won ? 'Endless kết thúc' : 'Thất thủ'),
    subtitle);
  if (currentUser) {
    if (G.mode === 'tower') submitTowerOnce();
    else if (G.mode === 'arena') submitArenaOnce();
    else if (G.mode === 'worldboss' || G.mode === 'guildboss') submitSharedBossOnce();
    else submitRunOnce();
  }
  // Trận đặc biệt chỉ chơi 1 lần; ván mới quay về chế độ đã chọn ở màn Chơi.
  specialRun = null;
}
function retreatRun() {
  if (G.state !== 'playing') return;
  if (G.mode === 'tower') {
    gameOver(false, 'Bạn rút lui ở tầng ' + G.wave + ' để nhận thưởng tháp.');
  } else if (G.mode === 'arena') {
    G.arenaResult = { won: false };
    gameOver(false, 'Bạn bỏ cuộc trong đấu trường.');
  } else if (G.mode === 'worldboss' || G.mode === 'guildboss') {
    gameOver(false, 'Bạn rút lui và nộp sát thương đã gây lên boss.');
  }
}
function idempotencyKey() {
  return (typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID()
    : 'ks-' + Date.now() + '-' + Math.random().toString(16).slice(2));
}
async function submitTowerOnce() {
  if (G.submitted || !currentUser) return;
  G.submitted = true;
  try {
    const data = await api('/api/tower/submit', { method: 'POST', body: {
      idempotency_key: idempotencyKey(), floor: G.wave, kills: G.kills,
      duration_seconds: Math.round(G.time), score: Math.round(G.score),
    } });
    if (data.profile) { currentUser.profile = data.profile; renderAuthArea(); }
    const r = data.rewards || {};
    $('endRewards').textContent = 'Thưởng tháp tầng ' + data.floor + ': +' + fmtNum(r.gold) +
      ' vàng · +' + fmtNum(r.xp) + ' XP' + (r.gems ? ' · +◆ ' + r.gems : '') +
      (r.stones ? ' · +⛏ ' + r.stones + ' đá' : '') + (r.eggs ? ' · +🥚 trứng pet' : '') +
      (data.is_record ? ' · 🎉 KỶ LỤC MỚI!' : ' · Kỷ lục: tầng ' + data.tower.best_floor) +
      (data.pet && data.pet.levels_gained ? ' · Pet lên cấp ' + data.pet.level : '');
    toast('Đã nộp kết quả tháp!', 'success');
  } catch (e) {
    G.submitted = false;
    $('endRewards').textContent = 'Chưa nộp được kết quả tháp: ' + e.message;
    toast(e.message, 'error');
  }
}
async function submitArenaOnce() {
  if (G.submitted || !currentUser || !G.special || !G.special.opponent) return;
  G.submitted = true;
  const won = !!(G.arenaResult && G.arenaResult.won);
  try {
    const data = await api('/api/arena/submit', { method: 'POST', body: {
      idempotency_key: idempotencyKey(),
      opponent_id: G.special.opponent.user_id, won,
      duration_seconds: Math.max(3, Math.round(G.time)),
      hp_remaining_pct: Math.round(clamp(G.player.hp / G.player.maxHp, 0, 1) * 100),
      damage_dealt: Math.round(G.damageDealt || 0),
    } });
    if (data.profile) { currentUser.profile = data.profile; renderAuthArea(); }
    const r = data.rewards || {};
    $('endRewards').textContent = (won ? 'Thắng! ' : 'Thua. ') +
      'Điểm đấu trường ' + fmtNum(data.rating_before) + ' → ' + fmtNum(data.rating_after) +
      ' (' + (data.rating_change >= 0 ? '+' : '') + data.rating_change + ')' +
      ' · Thưởng +' + fmtNum(r.gold) + ' vàng' + (r.gems ? ', +◆ ' + r.gems : '') +
      (r.stones ? ', +⛏ ' + r.stones + ' đá' : '') +
      ' · Lượt còn hôm nay: ' + data.matches_left;
    toast(won ? 'Thắng đấu trường!' : 'Thua đấu trường, cố lên!', won ? 'success' : 'error');
  } catch (e) {
    G.submitted = false;
    $('endRewards').textContent = 'Chưa nộp được kết quả đấu trường: ' + e.message;
    toast(e.message, 'error');
  }
}
async function submitSharedBossOnce() {
  if (G.submitted || !currentUser) return;
  G.submitted = true;
  const isWorld = G.mode === 'worldboss';
  try {
    const data = await api(isWorld ? '/api/world-boss/damage' : '/api/guilds/boss/damage',
      { method: 'POST', body: {
        idempotency_key: idempotencyKey(),
        damage: Math.max(1, Math.round(G.damageDealt || 0)),
        duration_seconds: Math.max(3, Math.round(G.time)),
        hp_remaining_pct: Math.round(clamp(G.player.hp / G.player.maxHp, 0, 1) * 100),
      } });
    if (data.profile) { currentUser.profile = data.profile; renderAuthArea(); }
    const boss = data.boss || {};
    $('endRewards').textContent = 'Đã nộp ' + fmtNum(data.damage_applied) +
      ' sát thương lên ' + (boss.boss_name || 'boss') + '. Máu boss còn ' +
      fmtNum(boss.current_hp) + '/' + fmtNum(boss.max_hp) +
      (data.defeated ? ' — BOSS ĐÃ BỊ HẠ! Vào tab ' + (isWorld ? 'Sự kiện' : 'Bang hội') +
        ' nhận thưởng.' : ' — chờ cả server/bang hạ boss rồi nhận thưởng theo đóng góp.');
    toast('Đã nộp sát thương boss!', 'success');
  } catch (e) {
    G.submitted = false;
    $('endRewards').textContent = 'Chưa nộp được sát thương: ' + e.message;
    toast(e.message, 'error');
  }
}
async function submitRunOnce() {
  if (G.submitted || !currentUser || !G.wave) return;
  G.submitted = true;
  computeScore();
  const payload = {
    idempotency_key: idempotencyKey(),
    score: Math.round(G.score),
    wave: Math.max(1, G.wave),
    kills: G.kills,
    duration_seconds: Math.round(G.time),
    gold_earned: Math.round(G.goldEarned),
    towers_built: G.mode === 'hunt' ? 0 : G.towersBuilt,
    boss_kills: G.bossKills,
    won: !!G.won,
    mode: G.mode,
    map_id: G.map ? G.map.id : 'royal_meadow',
    difficulty: G.diff ? G.diff.id : 'normal',
    zones_cleared: G.mode === 'hunt' ? G.bossKills : 0,
  };
  try {
    const data = await api('/api/runs', { method: 'POST', body: payload });
    if (data.profile && currentUser) { currentUser.profile = data.profile; renderAuthArea(); }
    const r = data.rewards || {};
    const ach = (r.achievements_unlocked || []).map(achievementLabel);
    $('endRewards').textContent =
      'Thưởng: +' + fmtNum(r.bank_gold) + ' vàng ngân hàng · +' + fmtNum(r.xp) + ' XP tài khoản (cấp ' + fmtNum(r.level) + ')' +
      (r.levels_gained ? ' · 🎉 LÊN CẤP! +' + fmtNum(r.stat_points_gained) + ' điểm chỉ số' : '') +
      (r.gems ? ' · +◆ ' + fmtNum(r.gems) + ' kim cương' : '') +
      (r.stones ? ' · +⛏ ' + fmtNum(r.stones) + ' đá cường hóa' : '') +
      (ach.length ? ' · Mở khóa thành tựu: ' + ach.join(', ') : '') +
      (r.pet ? ' · Pet +' + fmtNum(r.pet.xp_gained) + ' XP' +
        (r.pet.levels_gained ? ' — LÊN CẤP ' + r.pet.level + (r.pet.evolved ? ' + TIẾN HÓA!' : '') : '') : '') +
      (r.event && (r.event.bonus_stones || r.event.bonus_gems)
        ? ' · 🎉 ' + r.event.name + ': thưởng thêm +' + fmtNum(r.event.bonus_stones) +
          ' đá, +◆ ' + fmtNum(r.event.bonus_gems) : '') +
      (data.duplicate ? ' (kết quả đã được ghi nhận trước đó)' : '');
    const loot = r.loot || [];
    if (loot.length) {
      $('endLoot').innerHTML = '<span class="muted small" style="width:100%">Đồ rơi đã vào túi đồ:</span>' +
        loot.map((entry) => {
          const label = entry.kind === 'gold' ? '+' + fmtNum(entry.amount) + ' vàng'
            : entry.kind === 'gems' ? '+◆ ' + fmtNum(entry.amount) + ' kim cương'
            : entry.kind === 'stones' ? '+⛏ ' + fmtNum(entry.amount) + ' đá cường hóa'
            : entry.kind === 'egg' ? '🥚 Trứng pet bí ẩn x' + fmtNum(entry.amount)
            : entry.kind === 'wing' ? '🪽 Cánh: ' + entry.name + ' · ' + (entry.rarity_label || '')
            : entry.name + (entry.rarity_label ? ' · ' + entry.rarity_label : '') +
              (entry.weapon_type ? ' (' + WEAPON_INFO[entry.weapon_type].name + ')' : '');
          return '<span class="loot-item rarity-border-' + esc(entry.rarity || 'common') + '">' +
            '<span class="rarity-' + esc(entry.rarity || 'common') + '">' + esc(label) + '</span></span>';
        }).join('');
    }
    const chAfter = data.profile && data.profile.character;
    const allocBtn = $('btnAllocatePoints');
    if (allocBtn && chAfter && chAfter.stat_points_available > 0) {
      allocBtn.textContent = 'Cộng ' + chAfter.stat_points_available + ' điểm chỉ số';
      allocBtn.classList.remove('hidden');
    }
    renderSkillBar();
    toast('Đã lưu kết quả ván đấu!', 'success');
  } catch (e) {
    G.submitted = false;   // cho phép thử lại khi bấm chơi ván mới / đóng
    $('endRewards').textContent = 'Chưa lưu được kết quả: ' + e.message;
    toast('Lưu kết quả thất bại: ' + e.message, 'error');
  }
}

/* ---- Xây / nâng cấp tháp ---- */
function tryBuildOrUpgrade(x, y) {
  const p = G.player;
  const existing = towerAt(x, y);
  if (existing) {
    if (existing.level >= 5) { addFloater(existing.x, existing.y - 56, 'Tháp đã tối đa!', '#ff9d99', 15); sfx.error(); return; }
    const cost = upgradeCost(existing);
    if (p.gold < cost) {
      addFloater(existing.x, existing.y - 56, 'Thiếu vàng! Cần ' + cost, '#ff9d99', 15); sfx.error(); return;
    }
    p.gold -= cost;
    existing.level++;
    existing.damage *= 1.65;
    existing.range += 13;
    existing.fireInterval *= 0.92;
    burst(existing.x, existing.y - 30, '#5aa7e8', 22, 150);
    addFloater(existing.x, existing.y - 60, 'Tháp Lv' + existing.level + '!', '#a8d4ff', 16);
    sfx.build(); updateHUD(); updateRunSummary();
    return;
  }
  const err = placementError(x, y);
  if (err) { addFloater(x, y - 30, err, '#ff9d99', 14); sfx.error(); return; }
  if (p.gold < towerCost()) {
    addFloater(x, y - 30, 'Thiếu vàng! Cần ' + towerCost(), '#ff9d99', 15); sfx.error(); return;
  }
  p.gold -= towerCost();
  G.towers.push({
    x, y, level: 1, range: 192, damage: 17, fireInterval: 0.82,
    fireTimer: 0.2, angle: -Math.PI / 2,
  });
  G.towersBuilt++;
  burst(x, y - 24, '#e8b93e', 20, 140);
  addFloater(x, y - 58, 'Đã xây tháp!', '#ffd94d', 15);
  sfx.build(); updateHUD(); updateRunSummary();
}

/* ---- Nhập liệu ---- */
function canvasPos(ev) {
  const rect = canvas.getBoundingClientRect();
  return {
    x: ((ev.clientX - rect.left) / rect.width) * W,
    y: ((ev.clientY - rect.top) / rect.height) * H,
  };
}
canvas.addEventListener('pointermove', (ev) => {
  const pos = canvasPos(ev);
  G.hover = pos;
  if (joystick && ev.pointerId === joystick.id) {
    let dx = (pos.x - joystick.ox) / 46, dy = (pos.y - joystick.oy) / 46;
    const len = Math.hypot(dx, dy);
    if (len > 1) { dx /= len; dy /= len; }
    joystick.dx = dx; joystick.dy = dy;
  }
});
canvas.addEventListener('pointerdown', (ev) => {
  ensureAudio();
  const pos = canvasPos(ev);
  G.hover = pos;
  if (G.state !== 'playing') return;
  if (G.buildMode) { tryBuildOrUpgrade(pos.x, pos.y); return; }
  if (ev.pointerType === 'touch' || ev.pointerType === 'pen') {
    joystick = { id: ev.pointerId, ox: pos.x, oy: pos.y, dx: 0, dy: 0 };
    canvas.setPointerCapture(ev.pointerId);
  } else {
    const t = towerAt(pos.x, pos.y);
    G.selectedTower = t;
    G.selectedUntil = t ? performance.now() + 2600 : 0;
    if (t) addFloater(t.x, t.y - 58, 'Tháp Lv' + t.level + ' · Nhấn B rồi click để nâng cấp (' +
      (t.level >= 5 ? 'tối đa' : upgradeCost(t) + ' vàng') + ')', '#ffe9a8', 13);
  }
});
function endPointer(ev) {
  if (joystick && ev.pointerId === joystick.id) joystick = null;
}
canvas.addEventListener('pointerup', endPointer);
canvas.addEventListener('pointercancel', endPointer);
canvas.addEventListener('pointerleave', () => { G.hover = null; });

window.addEventListener('keydown', (ev) => {
  const target = ev.target;
  const typing = target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.tagName === 'SELECT');
  if (typing) return;
  const key = ev.key.toLowerCase();
  if (['arrowup', 'arrowdown', 'arrowleft', 'arrowright', ' '].includes(key)) ev.preventDefault();
  if (currentView !== 'play') return;
  keys.add(key);
  if (G.state === 'levelup' && ['1', '2', '3'].includes(key)) { chooseSkill(Number(key) - 1); return; }
  if (G.state === 'playing' && ['1', '2', '3', '4'].includes(key)) {
    const loadout = skillLoadout();
    const sid = loadout[Number(key) - 1];
    if (sid) castClassSkill(sid);
    else if (currentUser) toast('Ô kỹ năng ' + key + ' trống — lên cấp hoặc gắn kỹ năng ở tab Nhân vật.');
    return;
  }
  if (key === 'p') togglePause();
  else if ((key === 'q' || key === 'e') && G.state === 'playing') usePotion();
  else if (key === 'b' && G.state === 'playing' && G.mode === 'defense') setBuildMode(!G.buildMode);
  else if (key === 'escape') {
    if (G.buildMode) setBuildMode(false);
    else if (!$('authModal').classList.contains('hidden')) closeAuth();
    else togglePause();
  } else if (key === ' ' && (G.state === 'menu')) startRun();
});
window.addEventListener('keyup', (ev) => keys.delete(ev.key.toLowerCase()));
window.addEventListener('blur', () => keys.clear());
document.addEventListener('visibilitychange', () => {
  if (document.hidden && G.state === 'playing') pauseGame();
});

/* ---- Vòng lặp ---- */
let lastFrame = performance.now();
let summaryTimer = 0;
function loop(now) {
  requestAnimationFrame(loop);
  const dt = clamp((now - lastFrame) / 1000, 0, 0.033);
  lastFrame = now;
  if (currentView !== 'play') return;
  if (G.state === 'playing') {
    update(dt);
    summaryTimer -= dt;
    if (summaryTimer <= 0) { summaryTimer = 0.6; updateRunSummary(); }
  } else {
    updateFx(dt);
  }
  render();
}

/* ---- Gắn sự kiện & khởi tạo ---- */
function bindUI() {
  document.querySelectorAll('.nav-btn').forEach((b) => {
    b.onclick = () => switchView(b.dataset.view);
  });
  $('tabLogin').onclick = () => setAuthMode('login');
  $('tabRegister').onclick = () => setAuthMode('register');
  $('authForm').onsubmit = handleAuthSubmit;
  $('authClose').onclick = closeAuth;
  $('authModal').addEventListener('click', (ev) => { if (ev.target === $('authModal')) closeAuth(); });

  document.querySelectorAll('#lbMetricTabs .seg-btn').forEach((b) => {
    b.onclick = () => {
      lbMetric = b.dataset.metric;
      document.querySelectorAll('#lbMetricTabs .seg-btn').forEach((x) => x.classList.toggle('active', x === b));
      loadLeaderboard();
    };
  });
  $('lbSearch').addEventListener('input', () => {
    clearTimeout(lbTimer);
    lbTimer = setTimeout(loadLeaderboard, 350);
  });
  $('btnLbRefresh').onclick = loadLeaderboard;

  $('btnStart').onclick = startRun;
  $('btnStartBar').onclick = startRun;
  $('btnPause').onclick = togglePause;
  $('btnResume').onclick = resumeGame;
  $('btnRestart').onclick = startRun;
  $('btnRestartPaused').onclick = startRun;
  $('btnBuild').onclick = () => { ensureAudio(); setBuildMode(!G.buildMode); };
  $('btnPotion').onclick = () => { ensureAudio(); usePotion(); };
  $('btnRetreat').onclick = () => { ensureAudio(); retreatRun(); };
  document.querySelectorAll('#modeTabs [data-mode]').forEach((b) => {
    b.onclick = () => { selection.mode = b.dataset.mode; saveSelection(); renderSelection(); };
  });
  document.querySelectorAll('#guestClassTabs [data-class]').forEach((b) => {
    b.onclick = () => { selection.guestClass = b.dataset.class; saveSelection(); renderSelection(); };
  });
  $('classClose').onclick = () => $('classModal').classList.add('hidden');
  $('classModal').addEventListener('click', (ev) => {
    if (ev.target === $('classModal') && !classModalForced) $('classModal').classList.add('hidden');
  });
  $('btnAllocatePoints').onclick = () => {
    $('endOverlay').classList.add('hidden');
    switchView('character');
  };
  $('btnSound').onclick = () => {
    muted = !muted;
    localStorage.setItem('ks_muted', muted ? '1' : '0');
    renderSoundBtn();
    if (!muted) { ensureAudio(); sfx.pickup(); }
  };
  $('btnEndless').onclick = () => {
    G.endless = true;
    G.state = 'playing';
    G.intermission = 1.4;
    $('endOverlay').classList.add('hidden');
    showBanner('ENDLESS — SỐNG CÀNG LÂU CÀNG TỐT!', false);
    syncControls();
  };
  $('btnPlayAgain').onclick = startRun;
  $('btnEndClose').onclick = async () => {
    if (currentUser && !G.submitted && G.wave) {
      if (G.mode === 'tower') await submitTowerOnce();
      else if (G.mode === 'arena') await submitArenaOnce();
      else if (G.mode === 'worldboss' || G.mode === 'guildboss') await submitSharedBossOnce();
      else await submitRunOnce();
    }
    $('endOverlay').classList.add('hidden');
    syncControls();
  };
}
(async function init() {
  renderSoundBtn();
  bindUI();
  resetRun();
  syncControls();
  requestAnimationFrame(loop);
  await Promise.allSettled([loadConfig(), loadAnnouncements(), refreshMe()]);
  await loadMaps();
  if (G.state === 'menu') resetRun();   // áp skin/nâng cấp sau khi biết tài khoản
  syncControls();
})();
