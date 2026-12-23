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
  $('startMeta').textContent = 'Độ khó: ' + difficultyLabel(gameConfig.difficulty) +
    ' · Giá tháp: ' + fmtNum(gameConfig.tower_cost) + ' vàng · Boss mỗi ' + (gameConfig.boss_every || 5) +
    ' wave. Đăng nhập để lưu điểm và nhận thưởng.';
  return gameConfig;
}
function difficultyLabel(d) {
  return { easy: 'dễ', normal: 'thường', hard: 'khó', nightmare: 'ác mộng' }[String(d || 'normal').toLowerCase()] || String(d);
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
    return;
  }
  const p = currentUser.profile || {};
  area.innerHTML =
    '<span class="user-chip"><span class="avatar-dot" style="background:' + esc(currentUser.avatar_color || '#e8b93e') + '">' +
    avatarInitial(currentUser) + '</span><span>' + esc(currentUser.display_name || currentUser.username) + '</span>' +
    (currentUser.role === 'admin' ? '<span class="role-badge">Admin</span>' : '') +
    (currentUser.is_demo ? '<span class="role-badge demo">Demo</span>' : '') + '</span>' +
    '<button class="btn btn-ghost btn-sm" id="btnLogout">Đăng xuất</button>';
  $('btnLogout').onclick = () => {
    token = null; currentUser = null; localStorage.removeItem(TOKEN_KEY);
    renderAuthArea(); toast('Đã đăng xuất.'); switchView('play');
  };
  $('accountSummary').innerHTML =
    'Cấp tài khoản <strong>' + fmtNum(p.level || 1) + '</strong> · Vàng ngân hàng <span class="gold-text">' +
    fmtNum(p.bank_gold || 0) + '</span> · Kỷ lục <strong>' + fmtNum(p.best_score || 0) + '</strong> điểm (wave ' +
    fmtNum(p.best_wave || 0) + ').';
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
  if (view === 'profile') loadProfileView();
  else if (view === 'leaderboard') loadLeaderboard();
  else if (view === 'shop') loadShopView();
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
    stat(fmtNum(p.bank_gold || 0), 'Vàng ngân hàng') + stat(fmtNum(p.best_score || 0), 'Điểm kỷ lục') +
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
async function loadShopView() {
  const box = $('shopContent');
  if (!currentUser) { box.innerHTML = loginPromptHtml('Đăng nhập để dùng vàng ngân hàng mua nâng cấp vĩnh viễn và skin.'); return; }
  box.innerHTML = '<p class="muted">Đang tải cửa hàng…</p>';
  try {
    const shop = await api('/api/shop');
    renderShop(shop);
  } catch (e) { box.innerHTML = '<p class="form-error">' + esc(e.message) + '</p>'; }
}
function renderShop(shop) {
  const upgrades = shop.upgrades || {};
  const ownedSkins = shop.owned_skins || [];
  const catalog = shop.catalog || [];
  const card = (item) => {
    const prices = item.prices || [];
    const isSkin = item.kind === 'skin';
    const level = isSkin ? (ownedSkins.includes(item.id) ? 1 : 0) : (upgrades[item.id] || 0);
    const maxLevel = item.max_level || prices.length || 1;
    const maxed = level >= maxLevel;
    const selected = isSkin && shop.selected_skin === item.id;
    const price = maxed ? null : prices[level];
    let btn;
    if (selected) btn = '<button class="btn" disabled>Đang sử dụng</button>';
    else if (isSkin && level > 0) btn = '<button class="btn btn-primary" data-buy="' + esc(item.id) + '">Chọn skin này</button>';
    else if (maxed) btn = '<button class="btn" disabled>Đã tối đa</button>';
    else btn = '<button class="btn btn-primary" data-buy="' + esc(item.id) + '"' +
      (price != null && shop.bank_gold < price ? ' disabled title="Không đủ vàng"' : '') +
      '>Mua · ' + fmtNum(price) + ' vàng</button>';
    const visual = isSkin
      ? '<div class="skin-swatch" style="background:' + esc(skinColor(item.id)) + '"></div>'
      : '<div class="pips">' + Array.from({ length: maxLevel }, (_, i) =>
          '<span class="pip' + (i < level ? ' on' : '') + '"></span>').join('') + '</div>';
    return '<div class="shop-card">' + visual + '<h4>' + esc(item.name) + '</h4><p>' + esc(item.description) + '</p>' +
      '<span class="badge ' + (selected ? 'gold' : '') + '">' +
      (isSkin ? (selected ? 'Skin đang dùng' : level ? 'Đã sở hữu' : 'Skin') : 'Cấp ' + level + '/' + maxLevel) +
      '</span>' + btn + '</div>';
  };
  const upgradeItems = catalog.filter((i) => i.kind !== 'skin');
  const skinItems = catalog.filter((i) => i.kind === 'skin');
  $('shopContent').innerHTML =
    '<div class="panel"><div class="panel-head"><h2>Cửa hàng vương quốc</h2>' +
    '<span>Vàng ngân hàng: <span class="gold-text" style="font-size:1.2rem">' + fmtNum(shop.bank_gold) + '</span></span></div>' +
    '<p class="muted small">Nâng cấp vĩnh viễn áp dụng từ ván sau: sinh lực +30 máu/cấp, sức mạnh +12% sát thương/cấp, ' +
    'may mắn +25 vàng khởi đầu/cấp, nhanh nhẹn +4% tốc chạy/cấp. Kiếm vàng ngân hàng bằng cách hoàn thành các ván đấu.</p></div>' +
    (upgradeItems.length ? '<div class="panel"><h3>Nâng cấp vĩnh viễn</h3><div class="cards-grid">' + upgradeItems.map(card).join('') + '</div></div>' : '') +
    (skinItems.length ? '<div class="panel"><h3>Skin hiệp sĩ</h3><div class="cards-grid">' + skinItems.map(card).join('') + '</div></div>' : '') +
    (!catalog.length ? '<div class="panel"><p class="empty-note">Cửa hàng hiện chưa có vật phẩm nào.</p></div>' : '');
  $('shopContent').querySelectorAll('[data-buy]').forEach((b) => {
    b.onclick = async () => {
      b.disabled = true; const old = b.textContent; b.textContent = 'Đang xử lý…';
      try {
        const data = await api('/api/shop/purchase', { method: 'POST', body: { item_id: b.dataset.buy } });
        if (data.profile && currentUser) { currentUser.profile = data.profile; renderAuthArea(); }
        toast('Mua thành công!', 'success');
        if (data.shop) renderShop(data.shop); else loadShopView();
      } catch (e) { toast(e.message, 'error'); b.disabled = false; b.textContent = old; }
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
  loadAdminAnnouncements(); loadAdminRuns(); loadAdminAudit();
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
  { id: 'damage', name: 'Cung cường lực', max: 8, desc: '+18% sát thương cung và tháp.', apply(g) { g.player.damage *= 1.18; } },
  { id: 'firerate', name: 'Tay nhanh như gió', max: 8, desc: '+15% tốc độ bắn của tướng.', apply(g) { g.player.fireInterval *= 0.87; } },
  { id: 'multishot', name: 'Mưa tên phụ', max: 4, desc: '+1 mũi tên mỗi loạt bắn.', apply(g) { g.player.projectiles += 1; } },
  { id: 'crit', name: 'Mắt ưng', max: 6, desc: '+12% tỉ lệ chí mạng (gấp đôi sát thương).', apply(g) { g.player.critChance = clamp(g.player.critChance + 0.12, 0, 0.85); } },
  { id: 'vitality', name: 'Thể chất hiệp sĩ', max: 8, desc: '+25 máu tối đa và hồi 40 máu.', apply(g) { g.player.maxHp += 25; g.player.hp = clamp(g.player.hp + 40, 0, g.player.maxHp); } },
  { id: 'speed', name: 'Giày gió', max: 6, desc: '+10% tốc độ chạy.', apply(g) { g.player.speed *= 1.10; } },
  { id: 'arrowRain', name: 'Mưa tên trời giáng', max: 5, desc: 'Định kỳ trút mưa tên lên đám quái đông nhất.', apply() {} },
  { id: 'chain', name: 'Sét chuỗi', max: 5, desc: 'Định kỳ sét đánh lan qua nhiều quái.', apply() {} },
  { id: 'fireRing', name: 'Vòng lửa hộ thân', max: 5, desc: 'Vòng lửa quanh tướng thiêu đốt quái áp sát.', apply() {} },
  { id: 'castle', name: 'Gia cố lâu đài', max: 6, desc: '+40 máu tối đa cho thành và sửa 140 máu thành.', apply(g) { g.castle.maxHp += 40; g.castle.hp = clamp(g.castle.hp + 140, 0, g.castle.maxHp); } },
  { id: 'greed', name: 'Chiến lợi phẩm', max: 5, desc: '+18% XP và vàng nhặt được.', apply(g) { g.gainMul *= 1.18; } },
];

/* ---- Trạng thái ván ---- */
const G = {};
function permanentUpgrades() {
  const save = (currentUser && currentUser.profile && currentUser.profile.save_data) || {};
  return { upgrades: save.upgrades || {}, skin: save.selected_skin || null };
}
function resetRun() {
  const { upgrades, skin } = permanentUpgrades();
  const cfg = gameConfig;
  G.state = 'menu';           // menu | playing | paused | levelup | won | over
  G.cfg = { ...cfg };
  G.time = 0; G.wave = 0; G.kills = 0; G.bossKills = 0;
  G.goldEarned = 0; G.towersBuilt = 0; G.score = 0;
  G.won = false; G.wonShown = false; G.submitted = false; G.endless = false;
  G.gainMul = 1;
  G.player = {
    x: W / 2, y: H / 2 + 110, r: 16, angle: -Math.PI / 2, walkPhase: 0, moving: false,
    maxHp: 120 + 30 * (upgrades.vitality || 0),
    damage: 15 * (1 + 0.12 * (upgrades.power || 0)),
    speed: 218 * (1 + 0.04 * (upgrades.swiftness || 0)),
    fireInterval: 0.45, fireTimer: 0, range: 355, projectiles: 1,
    critChance: 0.05, level: 1, xp: 0, xpNext: 6,
    gold: 60 + 25 * (upgrades.fortune || 0),
    color: skinColor(skin), hurtFlash: 0,
  };
  G.player.hp = G.player.maxHp;
  G.castle = { x: W / 2, y: H / 2, r: 48, maxHp: 650, hp: 650, hurtFlash: 0 };
  G.enemies = []; G.arrows = []; G.enemyShots = []; G.towers = [];
  G.pickups = []; G.particles = []; G.floaters = []; G.effects = [];
  G.spawnQueue = []; G.spawnTimer = 0; G.spawnInterval = 1;
  G.intermission = 0; G.pendingLevels = 0;
  G.skillLevels = {}; SKILLS.forEach((s) => { G.skillLevels[s.id] = 0; });
  G.specialTimers = { arrowRain: 3, chain: 2.2 };
  G.buildMode = false; G.hover = null; G.selectedTower = null; G.selectedUntil = 0;
  G.shake = 0; G.bossRef = null;
  updateBuildUI(); updateHUD(true); updateRunSummary();
}
function computeScore() {
  G.score = G.kills * 15 + G.bossKills * 400 + Math.max(0, G.wave - 1) * 120 +
    G.goldEarned + Math.floor(G.time) * 2 + (G.won ? 1000 : 0);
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
function spawnEnemy(type) {
  if (G.enemies.length >= 75) return false;
  const base = ENEMY_TYPES[type];
  const side = Math.floor(rand(0, 4));
  let x, y;
  if (side === 0) { x = rand(30, W - 30); y = -30; }
  else if (side === 1) { x = rand(30, W - 30); y = H + 30; }
  else if (side === 2) { x = -30; y = rand(30, H - 30); }
  else { x = W + 30; y = rand(30, H - 30); }
  const diffMult = { easy: 0.8, normal: 1, hard: 1.3 }[String(G.cfg.difficulty || 'normal').toLowerCase()] || 1;
  const hpScale = (1 + (G.wave - 1) * 0.21) * (Number(G.cfg.monster_hp) || 1) * diffMult;
  const dmgScale = (1 + (G.wave - 1) * 0.07) * (Number(G.cfg.monster_damage) || 1) * diffMult;
  const hp = type === 'boss'
    ? (base.hp + G.wave * 65) * (Number(G.cfg.monster_hp) || 1) * diffMult
    : base.hp * hpScale * rand(0.9, 1.1);
  const e = {
    type, x, y, r: base.r, hp, maxHp: hp,
    speed: base.speed * rand(0.9, 1.08) * (1 + Math.min(0.25, G.wave * 0.012)),
    damage: base.damage * dmgScale,
    gold: Math.round(base.gold * (Number(G.cfg.gold_reward) || 1)),
    xp: Math.max(1, Math.round(base.xp * (Number(G.cfg.xp_reward) || 1))),
    attackTimer: rand(0.2, 0.7), shootTimer: rand(1.2, 2.2),
    radialTimer: 3.2, summonTimer: 6, flash: 0, walkPhase: rand(0, 6),
    slow: 0, dead: false,
  };
  G.enemies.push(e);
  if (type === 'boss') { G.bossRef = e; addFloater(W / 2, 90, 'Chúa tể Goblin trỗi dậy!', '#ff9d99', 20); }
  return true;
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
function damageEnemy(e, dmg, isCrit) {
  if (e.dead) return;
  e.hp -= dmg; e.flash = 0.12;
  if (isCrit) addFloater(e.x, e.y - e.r - 6, Math.round(dmg) + '!', '#ffd94d', 17);
  if (e.hp <= 0) killEnemy(e);
}
function killEnemy(e) {
  e.dead = true;
  G.kills++;
  burst(e.x, e.y, e.type === 'boss' ? '#e0524d' : '#8fce6a', e.type === 'boss' ? 42 : 12, e.type === 'boss' ? 220 : 140);
  sfx.hit();
  const xpVal = Math.max(1, Math.round(e.xp * G.gainMul));
  dropPickup(e.x, e.y, 'xp', xpVal);
  if (e.type === 'boss') {
    G.bossKills++;
    G.bossRef = null;
    G.shake = 10;
    dropPickup(e.x - 24, e.y + 10, 'gold', Math.round(e.gold * 0.6 * G.gainMul));
    dropPickup(e.x + 24, e.y + 10, 'gold', Math.round(e.gold * 0.4 * G.gainMul));
    addFloater(e.x, e.y - 60, 'HẠ BOSS! +' + e.gold + ' vàng', '#ffd94d', 20);
    toast('Đã hạ boss wave ' + G.wave + '!', 'success');
  } else if (Math.random() < 0.68) {
    dropPickup(e.x + rand(-12, 12), e.y + rand(-12, 12), 'gold', Math.max(1, Math.round(e.gold * G.gainMul)));
  }
}
function dropPickup(x, y, kind, value) {
  if (G.pickups.length > 130) {
    const same = G.pickups.find((p) => p.kind === kind);
    if (same) { same.value += value; return; }
  }
  G.pickups.push({ x: clamp(x, 14, W - 14), y: clamp(y, 14, H - 14), kind, value, vx: rand(-26, 26), vy: rand(-26, 26), bob: rand(0, 6) });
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
  p.hp -= dmg; p.hurtFlash = 0.25;
  sfx.hurt();
  if (p.hp <= 0) { p.hp = 0; gameOver(false, 'Hiệp sĩ đã ngã xuống trước cổng thành.'); }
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
    const sp = p.speed * Math.min(1, mLen);
    p.x = clamp(p.x + (mx / (mLen || 1)) * sp * dt, p.r, W - p.r);
    p.y = clamp(p.y + (my / (mLen || 1)) * sp * dt, p.r, H - p.r);
    p.walkPhase += dt * 11;
    // Không đi xuyên lâu đài
    const dC = Math.hypot(p.x - castle.x, p.y - castle.y);
    const minD = castle.r + p.r - 6;
    if (dC < minD && dC > 0.01) {
      p.x = castle.x + ((p.x - castle.x) / dC) * minD;
      p.y = castle.y + ((p.y - castle.y) / dC) * minD;
    }
  }

  /* Sinh quái / chuyển wave */
  if (G.spawnQueue.length) {
    G.spawnTimer -= dt;
    if (G.spawnTimer <= 0) {
      if (spawnEnemy(G.spawnQueue[0])) G.spawnQueue.shift();
      G.spawnTimer = G.spawnInterval;
    }
  } else if (!G.enemies.length && G.state === 'playing') {
    if (G.wave >= 10 && !G.wonShown) { victory(); return; }
    G.intermission -= dt;
    if (G.intermission <= 0) {
      const bonus = 10 + G.wave * 2;
      if (G.wave > 0) {
        p.gold += bonus; G.goldEarned += bonus;
        p.hp = clamp(p.hp + p.maxHp * 0.08, 0, p.maxHp);
        addFloater(castle.x, castle.y - 78, 'Qua wave! +' + bonus + ' vàng', '#ffd94d', 16);
      }
      startWave(G.wave + 1);
      G.intermission = 2.6;
    }
  }

  /* Tướng tự bắn quái gần nhất */
  let nearest = null, nd = p.range * p.range;
  const inRange = [];
  for (const e of G.enemies) {
    const d = dist2(p.x, p.y, e.x, e.y);
    if (d <= p.range * p.range) inRange.push([d, e]);
    if (d < nd) { nd = d; nearest = e; }
  }
  if (nearest) p.angle = Math.atan2(nearest.y - p.y, nearest.x - p.x);
  else if (p.moving) p.angle = Math.atan2(my, mx);
  p.fireTimer -= dt;
  if (nearest && p.fireTimer <= 0) {
    p.fireTimer = p.fireInterval;
    inRange.sort((a, b) => a[0] - b[0]);
    for (let i = 0; i < p.projectiles; i++) {
      const target = inRange[Math.min(i, inRange.length - 1)][1];
      const spread = inRange.length > i ? 0 : (i - (p.projectiles - 1) / 2) * 0.13;
      const ang = Math.atan2(target.y - p.y, target.x - p.x) + spread;
      const crit = Math.random() < p.critChance;
      G.arrows.push({
        x: p.x + Math.cos(ang) * 20, y: p.y + Math.sin(ang) * 20,
        vx: Math.cos(ang) * 540, vy: Math.sin(ang) * 540,
        dmg: p.damage * (crit ? 2 : 1), crit, ttl: 0.85, fromTower: false,
      });
    }
    sfx.shoot();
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
  for (const e of G.enemies) {
    e.flash = Math.max(0, e.flash - dt);
    e.walkPhase += dt * (e.type === 'goblin' ? 13 : 8);
    const dPlayer = Math.hypot(p.x - e.x, p.y - e.y);
    const dCastle = Math.hypot(castle.x - e.x, castle.y - e.y);
    const chasePlayer = e.type !== 'boss' && dPlayer < 150;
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

  /* Tên của tướng/tháp */
  for (const a of G.arrows) {
    a.x += a.vx * dt; a.y += a.vy * dt; a.ttl -= dt;
    for (const e of G.enemies) {
      if (!e.dead && dist2(a.x, a.y, e.x, e.y) <= (e.r + 5) * (e.r + 5)) {
        damageEnemy(e, a.dmg, a.crit);
        burst(a.x, a.y, a.crit ? '#ffd94d' : '#f3e7cf', 3, 80);
        a.ttl = 0;
        break;
      }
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
    } else if (s.kind === 'poison' && dist2(s.x, s.y, castle.x, castle.y) <= (castle.r + s.r) * (castle.r + s.r)) {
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
    if (d < p.r + 12) {
      pk.collected = true;
      if (pk.kind === 'xp') { gainXp(pk.value); }
      else {
        p.gold += pk.value; G.goldEarned += pk.value;
        addFloater(p.x, p.y - 30, '+' + pk.value + ' vàng', '#ffd94d', 13);
        sfx.gold();
      }
      if (pk.kind === 'xp') sfx.pickup();
    }
  }
  G.pickups = G.pickups.filter((pk) => !pk.collected);

  updateFx(dt);
  computeScore();
  updateHUD(false);
}
function moveEnemy(e, tx, ty, dt) {
  const dx = tx - e.x, dy = ty - e.y;
  const d = Math.hypot(dx, dy) || 1;
  e.x += (dx / d) * e.speed * dt;
  e.y += (dy / d) * e.speed * dt;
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

  /* Nền cỏ + đường mòn */
  const grad = ctx.createRadialGradient(W / 2, H / 2, 60, W / 2, H / 2, 640);
  grad.addColorStop(0, '#476b34'); grad.addColorStop(0.55, '#38592a'); grad.addColorStop(1, '#27431f');
  ctx.fillStyle = grad; ctx.fillRect(-20, -20, W + 40, H + 40);
  ctx.strokeStyle = 'rgba(0,0,0,.07)'; ctx.lineWidth = 1;
  for (let x = 0; x <= W; x += 60) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
  for (let y = 0; y <= H; y += 60) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }
  ctx.fillStyle = 'rgba(190,160,105,.20)';
  ctx.beginPath(); ctx.ellipse(castle.x, castle.y, 128, 104, 0, 0, Math.PI * 2); ctx.fill();
  ctx.fillRect(castle.x - 26, castle.y, 52, H - castle.y);
  ctx.fillRect(0, castle.y - 22, castle.x, 44);
  ctx.fillRect(castle.x, castle.y - 22, W - castle.x, 44);

  for (const d of decor) {
    if (d.kind === 'tree') {
      ellipse(d.x, d.y + 12 * d.s, 17 * d.s, 6 * d.s, 'rgba(0,0,0,.22)');
      ctx.fillStyle = '#5a4023'; ctx.fillRect(d.x - 3 * d.s, d.y, 6 * d.s, 15 * d.s);
      circle(d.x, d.y - 12 * d.s, 16 * d.s, '#2e5a26');
      circle(d.x - 10 * d.s, d.y - 4 * d.s, 11 * d.s, '#38682e');
      circle(d.x + 10 * d.s, d.y - 5 * d.s, 12 * d.s, '#31602a');
    } else if (d.kind === 'rock') {
      ellipse(d.x, d.y, 13 * d.s, 9 * d.s, '#7c7f7a');
      ellipse(d.x - 4 * d.s, d.y - 3 * d.s, 8 * d.s, 5 * d.s, '#969a93');
    } else {
      ctx.strokeStyle = 'rgba(140,200,105,.55)'; ctx.lineWidth = 2;
      for (let i = -1; i <= 1; i++) {
        ctx.beginPath(); ctx.moveTo(d.x + i * 5, d.y);
        ctx.quadraticCurveTo(d.x + i * 7, d.y - 9 * d.s, d.x + i * 9, d.y - 13 * d.s); ctx.stroke();
      }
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

  drawCastle(castle);
  const sorted = [...G.enemies].sort((a, b) => a.y - b.y);
  for (const e of sorted) drawEnemy(e);
  drawPlayer(p);

  /* Tên */
  ctx.lineCap = 'round';
  for (const a of G.arrows) {
    const ang = Math.atan2(a.vy, a.vx);
    ctx.strokeStyle = a.crit ? '#ffd94d' : (a.fromTower ? '#c9e4ff' : '#f3e7cf');
    ctx.lineWidth = a.crit ? 3.4 : 2.6;
    ctx.beginPath();
    ctx.moveTo(a.x - Math.cos(ang) * 13, a.y - Math.sin(ang) * 13);
    ctx.lineTo(a.x, a.y); ctx.stroke();
    circle(a.x, a.y, 2.2, a.crit ? '#ffd94d' : '#fff');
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
    ctx.fillText('CHÚA TỂ GOBLIN — WAVE ' + G.wave, W / 2, 20);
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
function drawPlayer(p) {
  const bob = p.moving ? Math.abs(Math.sin(p.walkPhase)) * 3.5 : Math.sin(performance.now() / 420) * 1.2;
  ellipse(p.x, p.y + 17, 17, 6, 'rgba(0,0,0,.3)');
  // Chân
  ctx.strokeStyle = '#33383f'; ctx.lineWidth = 6; ctx.lineCap = 'round';
  const legSwing = p.moving ? Math.sin(p.walkPhase) * 7 : 0;
  ctx.beginPath(); ctx.moveTo(p.x - 5, p.y + 8); ctx.lineTo(p.x - 6 + legSwing, p.y + 17); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(p.x + 5, p.y + 8); ctx.lineTo(p.x + 6 - legSwing, p.y + 17); ctx.stroke();
  // Áo choàng + thân giáp (màu skin)
  ctx.fillStyle = p.color;
  ctx.beginPath();
  ctx.moveTo(p.x - 13, p.y + 14 - bob); ctx.lineTo(p.x, p.y - 14 - bob); ctx.lineTo(p.x + 13, p.y + 14 - bob);
  ctx.closePath(); ctx.fill();
  circle(p.x, p.y - 4 - bob, 12.5, p.hurtFlash > 0 ? '#e0524d' : p.color);
  ctx.fillStyle = 'rgba(255,255,255,.28)';
  ctx.beginPath(); ctx.roundRect(p.x - 7, p.y - 10 - bob, 14, 12, 5); ctx.fill();
  ctx.fillStyle = '#e8b93e'; ctx.fillRect(p.x - 8, p.y + 4 - bob, 16, 4);
  // Đầu + mũ giáp + chùm lông
  circle(p.x, p.y - 19 - bob, 9.5, '#e8c39a');
  ctx.fillStyle = '#c7ccd4';
  ctx.beginPath(); ctx.arc(p.x, p.y - 20 - bob, 10, Math.PI * 0.95, Math.PI * 2.05); ctx.fill();
  ctx.fillRect(p.x - 10, p.y - 21 - bob, 20, 3.5);
  ctx.strokeStyle = '#e0524d'; ctx.lineWidth = 4;
  ctx.beginPath(); ctx.moveTo(p.x, p.y - 30 - bob);
  ctx.quadraticCurveTo(p.x - 9, p.y - 36 - bob, p.x - 13, p.y - 28 - bob); ctx.stroke();
  // Cung hướng theo mục tiêu
  ctx.save(); ctx.translate(p.x, p.y - 6 - bob); ctx.rotate(p.angle);
  ctx.strokeStyle = '#6b4a21'; ctx.lineWidth = 3.6;
  ctx.beginPath(); ctx.arc(13, 0, 15, -1.2, 1.2); ctx.stroke();
  ctx.strokeStyle = 'rgba(255,255,255,.8)'; ctx.lineWidth = 1.3;
  const bx = 13 + Math.cos(1.2) * 15, by = Math.sin(1.2) * 15;
  ctx.beginPath(); ctx.moveTo(bx, -by); ctx.lineTo(9, 0); ctx.lineTo(bx, by); ctx.stroke();
  ctx.restore();
  if (p.hp < p.maxHp) hpBar(p.x, p.y - 42 - bob, 44, p.hp / p.maxHp, '#6fbf5a');
}
function drawEnemy(e) {
  const bob = Math.abs(Math.sin(e.walkPhase)) * 2.6;
  const flash = e.flash > 0;
  ellipse(e.x, e.y + e.r * 0.92, e.r * 0.95, e.r * 0.34, 'rgba(0,0,0,.3)');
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
  setBar('hudCastleFill', G.castle.hp / G.castle.maxHp);
  setHud('hudCastleText', Math.ceil(G.castle.hp) + ' / ' + Math.round(G.castle.maxHp));
  setBar('hudXpFill', p.xp / p.xpNext);
  setHud('hudLevelLabel', 'Cấp ' + p.level);
  setHud('hudXpText', Math.floor(p.xp) + ' / ' + p.xpNext + ' XP');
  setHud('hudWave', G.wave ? String(G.wave) + (G.endless ? ' (endless)' : ' / 10') : '—');
  setHud('hudEnemies', String(G.enemies.length + G.spawnQueue.length));
  setHud('hudGold', fmtNum(p.gold));
  setHud('hudTime', fmtTime(G.time));
  setHud('hudScore', fmtNum(G.score));
}
function updateRunSummary() {
  const box = $('runSummary');
  if (!G.wave) { box.textContent = 'Chưa bắt đầu ván nào.'; return; }
  const skills = SKILLS.filter((s) => G.skillLevels[s.id] > 0)
    .map((s) => s.name + ' Lv' + G.skillLevels[s.id]).join(' · ');
  box.innerHTML = 'Wave <strong>' + G.wave + '</strong> · Hạ <strong>' + G.kills + '</strong> quái · Boss <strong>' +
    G.bossKills + '</strong><br>Tháp: <strong>' + G.towers.length + '</strong> · Vàng kiếm: <span class="gold-text">' +
    fmtNum(G.goldEarned) + '</span><br>Sát thương ' + Math.round(G.player.damage) + ' · ' +
    G.player.projectiles + ' tên/loạt · Chí mạng ' + Math.round(G.player.critChance * 100) + '%' +
    (skills ? '<br><span class="muted">Kỹ năng: ' + esc(skills) + '</span>' : '');
}
function syncControls() {
  const s = G.state;
  $('btnStartBar').disabled = s === 'playing' || s === 'paused' || s === 'levelup';
  $('btnStartBar').textContent = s === 'menu' ? 'Bắt đầu' : 'Ván mới';
  $('btnPause').disabled = !(s === 'playing' || s === 'paused');
  $('btnPause').textContent = s === 'paused' ? 'Tiếp tục (P)' : 'Tạm dừng (P)';
  $('btnBuild').disabled = s !== 'playing';
  $('btnRestart').disabled = s === 'menu';
}
function updateBuildUI() {
  $('btnBuild').classList.toggle('active-toggle', !!G.buildMode);
  $('btnBuild').textContent = G.buildMode ? 'Đang xây… (B để tắt)' : 'Xây tháp (B)';
  $('canvasWrap').classList.toggle('building', !!G.buildMode);
  $('controlsHint').textContent = G.buildMode
    ? 'Chế độ xây: click chỗ trống để đặt tháp (' + towerCost() + ' vàng), click tháp có sẵn để nâng cấp. B/Esc để thoát.'
    : 'Mẹo: đứng gần quái để hút XP/vàng, nhưng đừng để quái vây lâu đài.';
  syncControls();
}
function setBuildMode(on) {
  G.buildMode = !!on && G.state === 'playing';
  updateBuildUI();
}
async function startRun() {
  ensureAudio();
  if (G.won && !G.submitted && currentUser) await submitRunOnce();
  const btn = $('btnStart');
  btn.disabled = true; btn.textContent = 'Đang tải cấu hình…';
  await loadConfig();               // cấu hình mới nhất áp dụng khi bắt đầu ván
  resetRun();
  $('startOverlay').classList.add('hidden');
  $('endOverlay').classList.add('hidden');
  $('pauseOverlay').classList.add('hidden');
  $('levelUpOverlay').classList.add('hidden');
  G.state = 'playing';
  G.intermission = 2.6;
  startWave(1);
  syncControls(); updateHUD(); updateRunSummary();
  btn.disabled = false; btn.textContent = 'Bắt đầu ván';
  toast('Wave 1 bắt đầu! Nhấn B để xây tháp khi đủ ' + towerCost() + ' vàng.');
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
  $('endStats').innerHTML =
    stat(fmtNum(G.score), 'Điểm') + stat(G.wave, 'Wave đạt') + stat(fmtNum(G.kills), 'Quái đã hạ') +
    stat(G.bossKills, 'Boss đã hạ') + stat(fmtNum(G.goldEarned), 'Vàng kiếm') +
    stat(G.towersBuilt, 'Tháp đã xây') + stat(fmtTime(G.time), 'Thời gian') + stat(G.player.level, 'Cấp tướng');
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
function gameOver(won, subtitle) {
  if (G.state === 'over') return;
  G.state = 'over';
  setBuildMode(false);
  $('levelUpOverlay').classList.add('hidden');
  $('btnEndless').classList.add('hidden');
  sfx.defeat();
  $('endRewards').textContent = currentUser ? 'Đang lưu kết quả…' : 'Bạn chơi với tư cách khách nên kết quả không được lưu.';
  fillEndOverlay(G.won ? 'Endless kết thúc' : 'Thất thủ', subtitle);
  if (currentUser) submitRunOnce();
}
async function submitRunOnce() {
  if (G.submitted || !currentUser || !G.wave) return;
  G.submitted = true;
  computeScore();
  const payload = {
    idempotency_key: (typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID()
      : 'ks-' + Date.now() + '-' + Math.random().toString(16).slice(2)),
    score: Math.round(G.score),
    wave: Math.max(1, G.wave),
    kills: G.kills,
    duration_seconds: Math.round(G.time),
    gold_earned: Math.round(G.goldEarned),
    towers_built: G.towersBuilt,
    boss_kills: G.bossKills,
    won: !!G.won,
  };
  try {
    const data = await api('/api/runs', { method: 'POST', body: payload });
    if (data.profile && currentUser) { currentUser.profile = data.profile; renderAuthArea(); }
    const r = data.rewards || {};
    const ach = (r.achievements_unlocked || []).map(achievementLabel);
    $('endRewards').textContent =
      'Thưởng: +' + fmtNum(r.bank_gold) + ' vàng ngân hàng · +' + fmtNum(r.xp) + ' XP tài khoản (cấp ' + fmtNum(r.level) + ')' +
      (ach.length ? ' · Mở khóa thành tựu: ' + ach.join(', ') : '') +
      (data.duplicate ? ' (kết quả đã được ghi nhận trước đó)' : '');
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
  if (key === 'p') togglePause();
  else if (key === 'b' && G.state === 'playing') setBuildMode(!G.buildMode);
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
    if (currentUser && !G.submitted && G.wave) await submitRunOnce();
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
  if (G.state === 'menu') resetRun();   // áp skin/nâng cấp sau khi biết tài khoản
  syncControls();
})();
