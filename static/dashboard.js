// FrostFlow WMS — Manager & Admin Web Dashboard Logic
let authToken = localStorage.getItem('frostflow_token') || '';
let appData = null;
let heatmapMode = 'load'; // load | temp | group
let idleSecondsLeft = 15 * 60;
let idleTimerHandle = null;

const qrDialog = document.getElementById('qr-dialog');

function escAttr(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function qrPreview(svg, code, detail = '', url = '') {
  const inner = svg ? `${svg}<span>Phóng to QR</span>` : `<span>Xem QR</span>`;
  return `<button type="button" class="qr-preview" data-code="${escAttr(code)}" data-detail="${escAttr(detail || code)}" data-url="${escAttr(url)}">
    ${inner}
  </button>`;
}

async function showQrLabel(svg, code, detail = '', url = '') {
  let finalSvg = svg;
  if (!finalSvg && code) {
    const kind = url.includes('type=bin') ? 'bin' : url.includes('type=order') ? 'order' : 'lot';
    try {
      const r = await fetch(`/api/qr-svg?type=${kind}&code=${encodeURIComponent(code)}`);
      if (r.ok) finalSvg = await r.text();
    } catch (_) {}
  }
  document.getElementById('qr-label-image').innerHTML = finalSvg || '';
  document.getElementById('qr-label-code').textContent = code || '';
  const metaEl = document.getElementById('qr-label-meta');
  if (metaEl) metaEl.textContent = detail || code || '';
  const linkEl = document.getElementById('qr-open-link');
  if (linkEl) {
    if (url) {
      linkEl.href = url;
      linkEl.style.display = 'inline-flex';
    } else {
      linkEl.style.display = 'none';
    }
  }
  qrDialog.showModal();
}

document.addEventListener('click', (event) => {
  const button = event.target.closest('.qr-preview');
  if (button) {
    const svgEl = button.querySelector('svg');
    showQrLabel(svgEl ? svgEl.outerHTML : '', button.dataset.code, button.dataset.detail, button.dataset.url);
  }
});

// NFR-MIS-07: Auto-refresh Dashboard/Heatmap within <=5s without resetting 15-min idle timeout
setInterval(() => {
  if (authToken && !document.hidden && document.getElementById('main-app')?.style.display !== 'none') {
    fetchDashboard(true).catch(() => {});
  }
}, 4000);

document.getElementById('qr-print').addEventListener('click', () => window.print());

// Live Clock (Top-right corner, updates every second)
function updateLiveClock() {
  const el = document.getElementById('live-clock');
  if (!el) return;
  const now = new Date();
  const days = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];
  const dd = String(now.getDate()).padStart(2, '0');
  const mm = String(now.getMonth() + 1).padStart(2, '0');
  const yyyy = now.getFullYear();
  const hh = String(now.getHours()).padStart(2, '0');
  const mi = String(now.getMinutes()).padStart(2, '0');
  const ss = String(now.getSeconds()).padStart(2, '0');
  el.textContent = `${days[now.getDay()]}, ${dd}/${mm}/${yyyy} • ${hh}:${mi}:${ss}`;
}
updateLiveClock();
setInterval(updateLiveClock, 1000);

// ---------------------------------------------------------------------------
// Theme Management (Light / Dark)
// ---------------------------------------------------------------------------
function applyTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme);
  localStorage.setItem('coldchain_theme', theme);
  const btn = document.getElementById('theme-toggle');
  if (btn) btn.textContent = theme === 'dark' ? '☀️ Light' : '🌙 Dark';
}
applyTheme(localStorage.getItem('coldchain_theme') || 'light');
document.getElementById('theme-toggle').addEventListener('click', () => {
  const cur = document.documentElement.getAttribute('data-theme');
  applyTheme(cur === 'dark' ? 'light' : 'dark');
});

// ---------------------------------------------------------------------------
// Audio Beep on FEFO / Scan Error (FR-INV-07)
// ---------------------------------------------------------------------------
function playErrorBeep() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    osc.type = 'square';
    osc.frequency.setValueAtTime(440, ctx.currentTime);
    osc.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.35);
  } catch (_) {}
}

function showToast(msg, isError = false) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = `toast-banner show ${isError ? 'error' : 'ok'}`;
  if (isError) playErrorBeep();
  setTimeout(() => { el.classList.remove('show'); }, 4500);
}

// ---------------------------------------------------------------------------
// API Helper & Idle Timeout (NFR-MIS-04)
// ---------------------------------------------------------------------------
function resetIdleTimer() {
  idleSecondsLeft = (appData?.session_timeout_minutes || 15) * 60;
}
['click', 'keydown', 'mousemove'].forEach(ev => document.addEventListener(ev, resetIdleTimer));

function startIdleCountdown() {
  if (idleTimerHandle) clearInterval(idleTimerHandle);
  idleTimerHandle = setInterval(() => {
    if (!authToken) return;
    idleSecondsLeft -= 1;
    const mm = String(Math.floor(Math.max(0, idleSecondsLeft) / 60)).padStart(2, '0');
    const ss = String(Math.max(0, idleSecondsLeft) % 60).padStart(2, '0');
    const el = document.getElementById('idle-countdown');
    if (el) el.textContent = `${mm}:${ss}`;
    if (idleSecondsLeft <= 0) {
      forceToLogin('Phiên đăng nhập đã hết hạn sau 15 phút không thao tác (NFR-MIS-04).');
    }
  }, 1000);
}

async function api(url, opts = {}) {
  const headers = opts.headers || {};
  if (authToken) headers['Authorization'] = `Bearer ${authToken}`;
  if (opts.body && !(opts.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }
  const res = await fetch(url, { ...opts, headers });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401) {
    forceToLogin(data.message || 'Phiên đăng nhập không hợp lệ hoặc đã bị thu hồi.');
    throw new Error(data.message || 'Unauthorized');
  }
  if (!res.ok) {
    showToast(data.message || 'Thao tác thất bại.', true);
    throw new Error(data.message || 'Error');
  }
  return data;
}

function forceToLogin(msg = '') {
  authToken = '';
  localStorage.removeItem('frostflow_token');
  document.getElementById('main-app').style.display = 'none';
  document.getElementById('auth-overlay').style.display = 'flex';
  if (msg) showToast(msg, true);
}

// ---------------------------------------------------------------------------
// Login & Demo Pills
// ---------------------------------------------------------------------------
async function loadDemoAccounts() {
  const res = await fetch('/api/demo-accounts');
  const { accounts } = await res.json();
  document.getElementById('demo-role-pills').innerHTML = accounts.map(a => `
    <button type="button" class="demo-pill" onclick="quickLogin('${a.username}')">${a.role_label} (${a.username})</button>
  `).join('');
}

window.quickLogin = async function(username) {
  document.getElementById('login-user').value = username;
  document.getElementById('login-pass').value = '123456';
  await doLogin(username, '123456');
};

async function doLogin(username, password) {
  const res = await fetch('/api/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.message, true);
    return;
  }
  authToken = data.token;
  localStorage.setItem('frostflow_token', authToken);
  document.getElementById('auth-overlay').style.display = 'none';
  document.getElementById('main-app').style.display = 'flex';
  startIdleCountdown();
  await fetchDashboard();
}

document.getElementById('login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  await doLogin(document.getElementById('login-user').value, document.getElementById('login-pass').value);
});

document.getElementById('logout-btn').addEventListener('click', async () => {
  await fetch('/api/logout', { method: 'POST', headers: { Authorization: `Bearer ${authToken}` } });
  forceToLogin('Đã đăng xuất an toàn.');
});

// ---------------------------------------------------------------------------
// Navigation
// ---------------------------------------------------------------------------
const tabTitles = {
  overview: 'Tổng quan Kho lạnh (3 Vùng Nhiệt)',
  inbound: 'Quản lý Nhập hàng (ASN → QC → Putaway)',
  inventory: 'Quản lý Tồn kho & Chống lây nhiễm chéo',
  outbound: 'Quản lý Xuất hàng (FEFO)',
  alerts: 'Cảnh báo & Cân bằng tải',
  reports: 'Báo cáo, Truy vết (D7) & Cài đặt',
};

function activateTab(t) {
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === t));
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.toggle('active', p.id === `tab-${t}`));
  document.getElementById('page-title').textContent = tabTitles[t] || 'FrostFlow WMS';
}

document.querySelectorAll('.nav-btn').forEach(btn => {
  btn.addEventListener('click', () => activateTab(btn.dataset.tab));
});

document.querySelectorAll('#inv-subtabs .subtab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('#inv-subtabs .subtab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.inv-subpanel').forEach(p => { p.style.display = 'none'; });
    btn.classList.add('active');
    document.getElementById(btn.dataset.sub).style.display = 'block';
  });
});

document.querySelectorAll('#rep-subtabs .subtab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('#rep-subtabs .subtab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.rep-subpanel').forEach(p => { p.style.display = 'none'; });
    btn.classList.add('active');
    document.getElementById(btn.dataset.sub).style.display = 'flex';
  });
});

// Overview Demo Simulator & Quick Actions
document.getElementById('demo-temp-spike-btn')?.addEventListener('click', async () => {
  await api('/api/mis/temp-sim', { method: 'POST', body: JSON.stringify({ zone_id: 'B', temp_c: 5.8 }) });
  showToast('Đã giả lập Khu B quá nhiệt (+5.8°C) — Kiểm tra cảnh báo!');
  await fetchDashboard();
});
document.getElementById('demo-temp-reset-btn')?.addEventListener('click', async () => {
  await api('/api/mis/temp-sim', { method: 'POST', body: JSON.stringify({ zone_id: 'B', temp_c: 2.0 }) });
  showToast('Đã đưa Khu B về nhiệt độ chuẩn (+2.0°C).');
  await fetchDashboard();
});
document.getElementById('demo-expiry-btn')?.addEventListener('click', async () => {
  await api('/api/inventory/expiry-scan', { method: 'POST', body: JSON.stringify({}) });
  showToast('Đã quét hạn sử dụng toàn kho.');
  await fetchDashboard();
});
document.getElementById('quick-inbound-btn')?.addEventListener('click', () => activateTab('inbound'));
document.getElementById('overview-go-alerts')?.addEventListener('click', () => activateTab('alerts'));

document.querySelectorAll('#heatmap-mode-toggle button').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('#heatmap-mode-toggle button').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    heatmapMode = btn.dataset.mode;
    if (appData) renderHeatmap();
  });
});

// ---------------------------------------------------------------------------
// Fetch & Render All
// ---------------------------------------------------------------------------
async function fetchDashboard(isBackground = false) {
  appData = await api(isBackground ? '/api/dashboard?bg=1' : '/api/dashboard');
  if (!isBackground) resetIdleTimer();
  renderAll();
}

const ROLE_UI_ACCESS = {
  admin:      { tabs: ['overview', 'inbound', 'inventory', 'outbound', 'alerts', 'reports'], landing: 'overview', adminTab: true,  demoBar: true },
  manager:    { tabs: ['overview', 'inbound', 'inventory', 'outbound', 'alerts', 'reports'], landing: 'overview', adminTab: false, demoBar: true },
  receiver:   { tabs: ['inbound', 'inventory'], landing: 'inbound',  adminTab: false, demoBar: false },
  qc:         { tabs: ['inbound'],              landing: 'inbound',  adminTab: false, demoBar: false },
  putaway:    { tabs: ['overview', 'inbound', 'inventory'], landing: 'inbound', adminTab: false, demoBar: false },
  picker:     { tabs: ['outbound', 'inventory'], landing: 'outbound', adminTab: false, demoBar: false },
  packer:     { tabs: ['outbound'],             landing: 'outbound', adminTab: false, demoBar: false },
  outbound:   { tabs: ['outbound', 'inventory'], landing: 'outbound', adminTab: false, demoBar: false },
  auditor:    { tabs: ['inventory'],            landing: 'inventory', adminTab: false, demoBar: false },
  accountant: { tabs: ['inventory', 'reports'], landing: 'reports',  adminTab: false, demoBar: false },
  director:   { tabs: ['overview', 'alerts', 'reports'], landing: 'overview', adminTab: false, demoBar: false },
};
let lastAppliedRoleUser = '';

function applyRoleVisibility(u) {
  const cfg = ROLE_UI_ACCESS[u.role] || ROLE_UI_ACCESS.admin;
  document.querySelectorAll('.nav-btn[data-tab]').forEach(btn => {
    const tab = btn.dataset.tab;
    btn.style.display = cfg.tabs.includes(tab) ? 'flex' : 'none';
  });

  // Hide "Quản trị" group label if neither alerts nor reports is visible
  const adminGroupLabel = document.querySelectorAll('.nav-group-label')[1];
  if (adminGroupLabel) {
    const hasAdminNav = cfg.tabs.includes('alerts') || cfg.tabs.includes('reports');
    adminGroupLabel.style.display = hasAdminNav ? 'block' : 'none';
  }

  const adminSubBtn = document.querySelector('#rep-subtabs .subtab-btn[data-sub="rep-sub-admin"]');
  if (adminSubBtn) adminSubBtn.style.display = cfg.adminTab ? 'inline-block' : 'none';

  const demoBar = document.querySelector('#tab-overview .demo-bar');
  if (demoBar) demoBar.style.display = cfg.demoBar ? 'flex' : 'none';

  const quickInBtn = document.getElementById('quick-inbound-btn');
  if (quickInBtn) quickInBtn.style.display = cfg.tabs.includes('inbound') ? 'inline-flex' : 'none';

  const goAlertsBtn = document.getElementById('overview-go-alerts');
  if (goAlertsBtn) goAlertsBtn.style.display = cfg.tabs.includes('alerts') ? 'inline-flex' : 'none';

  // Switch to the role's primary landing tab on login / role switch
  const currentActive = document.querySelector('.nav-btn.active')?.dataset.tab;
  if (lastAppliedRoleUser !== u.username || !cfg.tabs.includes(currentActive)) {
    lastAppliedRoleUser = u.username;
    const targetBtn = document.querySelector(`.nav-btn[data-tab="${cfg.landing}"]`);
    if (targetBtn) targetBtn.click();
    if (u.role === 'auditor') {
      const cycBtn = document.querySelector('#inv-subtabs .subtab-btn[data-sub="inv-cycle"]');
      if (cycBtn) cycBtn.click();
    }
  }
}

function renderAll() {
  const u = appData.user;
  const initials = getInitials(u.full_name);
  document.getElementById('user-display').textContent = u.full_name;
  document.getElementById('role-display').textContent = u.role_label;
  const avatarEl = document.getElementById('avatar-initials');
  if (avatarEl) avatarEl.textContent = initials;
  document.getElementById('nav-rebalance-count').textContent = appData.rebalance.length;
  document.getElementById('nav-alert-count').textContent = appData.kpi.active_alerts;
  applyRoleVisibility(u);

  renderKPIs();
  renderHeatmap();
  renderBottlenecks();
  renderAlerts();
  renderInbound();
  renderInventory();
  renderOutbound();
  renderReports();
  renderAdmin();
}

function renderKPIs() {
  const k = appData.kpi;
  const okZones = appData.zones.filter(z => z.in_temp_range).length;
  const badZones = appData.zones.filter(z => !z.in_temp_range).map(z => `Khu ${z.id} ${z.current_temp}°C`).join(', ');
  const cards = [
    {
      label: 'Tổng Tồn kho',
      val: `${k.total_weight_kg.toLocaleString()} kg`,
      badge: `${k.fill_rate_pct}% sức chứa • ${k.total_volume_m3} / ${k.max_volume_m3} m³`,
      cls: 'badge-primary',
    },
    {
      label: 'Trạng thái 3 Vùng Nhiệt',
      val: `${okZones} / ${appData.zones.length} Khu chuẩn`,
      badge: badZones ? `${badZones} (Vượt ngưỡng)` : 'Tất cả đạt chuẩn nhiệt',
      cls: badZones ? 'badge-danger' : 'badge-success',
    },
    {
      label: 'Việc cần xử lý',
      val: `${k.active_alerts} cảnh báo`,
      badge: `${appData.rebalance.length} đề xuất cân bằng • ${k.expiring_lots} lô cận/hết HSD`,
      cls: k.active_alerts > 0 ? 'badge-warning' : 'badge-success',
    },
  ];
  document.getElementById('kpi-grid').innerHTML = cards.map(c => `
    <div class="card">
      <div class="kpi-label">${c.label}</div>
      <div class="kpi-val">${c.val}</div>
      <span class="badge ${c.cls}" style="margin-top:4px;">${c.badge}</span>
    </div>
  `).join('');
}

const HEAT_STATUS_INFO = {
  empty: {
    title: 'Trống (0%) — Ô kệ sẵn sàng tiếp nhận hàng',
    badgeClass: 'rack-empty',
    condition: 'Tải trọng và thể tích đang sử dụng = 0% (đã khai báo sức chứa tối đa).',
    meaning: 'Ô kệ hoàn toàn trống, nhiệt độ bình thường và không bị khóa. Đây là các ô ưu tiên để cất lô hàng mới hoặc nhận hàng điều chuyển từ các ô quá tải.',
    action: 'Có thể chọn ô này khi Gợi ý Putaway hoặc khi thực hiện Cân bằng tải từ ô ≥ 80%.',
  },
  low: {
    title: 'Ổn định (< 60%) — Mức sử dụng nhẹ, còn nhiều chỗ trống',
    badgeClass: 'rack-low',
    condition: 'Max(% Tải trọng, % Thể tích) nằm trong khoảng từ > 0% đến dưới 60%.',
    meaning: 'Ô kệ đang hoạt động thoải mái, luồng khí lạnh lưu thông rất tốt giữa các pallet, chưa có nguy cơ quá tải.',
    action: 'Có thể cất thêm hàng cùng nhóm thực phẩm (hoặc khác nhóm nhưng không tương khắc theo ma trận chống lây nhiễm chéo). Lưu ý nếu dưới 30% lâu ngày, hệ thống có thể gợi ý dồn hàng để tiết kiệm diện tích.',
  },
  optimal: {
    title: 'Tối ưu (60% – 79%) — Mức lấp đầy lý tưởng của kho lạnh',
    badgeClass: 'rack-optimal',
    condition: 'Max(% Tải trọng, % Thể tích) từ 60% đến 79.9%.',
    meaning: 'Tỷ lệ khai thác không gian và tải trọng đạt hiệu quả tối ưu: vừa tận dụng tốt chi phí làm lạnh trên mỗi m³, vừa giữ đủ khoảng hở cho khí lạnh tuần hoàn đều.',
    action: 'Duy trì trạng thái hiện tại, ưu tiên xuất hàng theo nguyên tắc FEFO (hết hạn sớm xuất trước).',
  },
  overload: {
    title: 'Quá tải (≥ 80%) — Điểm nghẽn sức chứa, cần giãn tải ngay',
    badgeClass: 'rack-overload',
    condition: 'Max(% Tải trọng, % Thể tích) đạt từ 80% trở lên (cảnh báo đầy từ 80%, quá tải nghiêm trọng ≥ 90%).',
    meaning: 'Khi tổng hàng vượt quá 80% tải trọng hoặc thể tích thiết kế, luồng khí lạnh dễ bị chắn gây chênh lệch nhiệt độ cục bộ, tăng nguy cơ hư hỏng thực phẩm và gây ùn tắc khi lấy/cất hàng.',
    action: 'Hệ thống sẽ TỰ ĐỘNG chặn gợi ý cất thêm hàng vào ô này và tạo Đề xuất Cân bằng tải. Hãy bấm vào ô hoặc vào mục "Cảnh báo & Tải" để điều chuyển bớt hàng sang ô trống cùng khu/cùng dãy.',
  },
  quarantine: {
    title: 'Cách ly (Khóa) — Ô kệ đang bị niêm phong kiểm dịch / sự cố',
    badgeClass: 'rack-quarantine',
    condition: 'Ô kệ được Quản lý/QC bật chế độ Cách ly (hoặc chứa lô hàng lỗi/chờ hủy).',
    meaning: 'Ngăn hoàn toàn việc nhập thêm hoặc xuất nhầm hàng đang có vấn đề về chất lượng/nhiệt độ ra thị trường. Ô cách ly KHÔNG được tính vào thuật toán cân bằng tải.',
    action: 'Bấm vào ô để xem lý do cách ly. Chỉ Quản lý kho / QC mới có quyền Mở cách ly sau khi xử lý xong hoặc lập phiếu Tiêu hủy.',
  },
  unconfigured: {
    title: 'Chưa cấu hình (Viền nét đứt gạch chéo) — Chưa khai báo sức chứa',
    badgeClass: 'rack-unconfigured',
    condition: 'Tải trọng tối đa (max_weight_kg) hoặc Thể tích tối đa (max_volume_m3) đang bằng 0.',
    meaning: 'Ô kệ mới tạo hoặc chưa được kỹ thuật/Admin nhập thông số chịu tải và thể tích. Hệ thống không thể tính % lấp đầy nên tạm thời khóa không cho xếp hàng vào.',
    action: 'Vào mục "Báo cáo & Cài đặt" → tab "Cấu hình 3 Khu & Tài khoản RBAC" để nhập Tải trọng Max (kg) và Thể tích Max (m³) cho ô này.',
  },
  temp_ok: {
    title: 'Đạt chuẩn nhiệt độ — An toàn bảo quản',
    badgeClass: 'rack-optimal',
    condition: 'Nhiệt độ cảm biến tại ô nằm trong dải chuẩn của Khu (Khu A: -25~-18°C, Khu B: 0~4°C, Khu C: 8~12°C).',
    meaning: 'Môi trường lạnh ổn định, đảm bảo chất lượng và hạn sử dụng của thực phẩm.',
    action: 'Tiếp tục theo dõi định kỳ (hệ thống tự ghi nhận nhiệt độ mỗi 5 phút).',
  },
  temp_bad: {
    title: 'Vượt ngưỡng nhiệt độ — Báo động sự cố làm lạnh',
    badgeClass: 'rack-overload',
    condition: 'Nhiệt độ đo được vượt ra ngoài dải Min–Max chuẩn của khu vực.',
    meaning: 'Nguy cơ rã đông, tăng sinh vi khuẩn hoặc hư hỏng thực phẩm rất cao. Hệ thống sẽ chặn cất hàng mới vào khu/ô này cho đến khi nhiệt độ ổn định lại.',
    action: 'Kiểm tra ngay cửa kho, dàn lạnh hoặc dùng thanh Demo Simulator để đưa nhiệt độ về mức chuẩn sau khi khắc phục.',
  },
};

window.showHeatLegendDetail = function(key) {
  const info = HEAT_STATUS_INFO[key];
  if (!info) return;
  document.getElementById('modal-title').textContent = 'Giải thích Trạng thái Heatmap';
  document.getElementById('modal-body').innerHTML = `
    <div style="display:flex;flex-direction:column;gap:12px;">
      <div><span class="legend-pill ${info.badgeClass}" style="cursor:default;font-size:13px;">${info.title}</span></div>
      <div class="zone-card">
        <div class="kpi-label">Điều kiện hiển thị</div>
        <div style="font-size:13px;margin-top:4px;font-weight:600;">${info.condition}</div>
      </div>
      <div class="zone-card">
        <div class="kpi-label">Ý nghĩa &amp; Tác động thực tế</div>
        <div style="font-size:13px;margin-top:4px;line-height:1.55;">${info.meaning}</div>
      </div>
      <div class="zone-card" style="border-left: 4px solid var(--primary);">
        <div class="kpi-label">Hướng dẫn xử lý cho người dùng</div>
        <div style="font-size:13px;margin-top:4px;line-height:1.55;">${info.action}</div>
      </div>
    </div>
  `;
  document.getElementById('modal-backdrop').classList.add('open');
};

function renderHeatmapLegend() {
  const el = document.getElementById('heatmap-legend');
  if (!el) return;
  if (heatmapMode === 'temp') {
    el.innerHTML = `
      <span style="font-size:12px;font-weight:600;">Chú thích (bấm vào từng ô để xem chi tiết):</span>
      <span class="legend-pill rack-optimal" onclick="showHeatLegendDetail('temp_ok')">Đạt chuẩn nhiệt độ</span>
      <span class="legend-pill rack-overload" onclick="showHeatLegendDetail('temp_bad')">Vượt ngưỡng nhiệt độ (Báo động)</span>
      <span class="legend-pill rack-quarantine" onclick="showHeatLegendDetail('quarantine')">Cách ly</span>
      <span class="legend-pill rack-unconfigured" onclick="showHeatLegendDetail('unconfigured')">Chưa cấu hình</span>
    `;
  } else {
    el.innerHTML = `
      <span style="font-size:12px;font-weight:600;">Chú thích (bấm vào từng màu để xem giải thích chi tiết):</span>
      <span class="legend-pill rack-empty" onclick="showHeatLegendDetail('empty')">Trống (0%)</span>
      <span class="legend-pill rack-low" onclick="showHeatLegendDetail('low')">Ổn định (&lt; 60%)</span>
      <span class="legend-pill rack-optimal" onclick="showHeatLegendDetail('optimal')">Tối ưu (60–79%)</span>
      <span class="legend-pill rack-overload" onclick="showHeatLegendDetail('overload')">Quá tải (≥ 80%)</span>
      <span class="legend-pill rack-quarantine" onclick="showHeatLegendDetail('quarantine')">Cách ly (Khóa)</span>
      <span class="legend-pill rack-unconfigured" onclick="showHeatLegendDetail('unconfigured')">Chưa cấu hình</span>
    `;
  }
}

function renderHeatmap() {
  renderHeatmapLegend();
  const zFilter = document.getElementById('hm-zone-filter').value;
  const lFilter = document.getElementById('hm-level-filter').value;
  // Order zones cleanly: A, C on top row, B (3 aisles) wide on bottom row
  const order = { A: 1, C: 2, B: 3 };
  const zones = appData.zones
    .filter(z => !zFilter || z.id === zFilter)
    .sort((a, b) => (order[a.id] || 9) - (order[b.id] || 9));

  document.getElementById('heatmap-zones').innerHTML = zones.map(z => {
    const bins = z.bins.filter(b => !lFilter || String(b.level_num) === lFilter);
    const rowNums = [...new Set(bins.map(b => b.row_num))].sort((a, b) => a - b);
    const wideCls = (rowNums.length >= 3 && !zFilter) ? 'zone-card-wide' : '';

    const aislesHtml = rowNums.map(rNum => {
      const aisleBins = bins.filter(b => b.row_num === rNum);
      const aisleLabel = (z.aisle_labels && z.aisle_labels[rNum]) || `Dãy ${z.id}${rNum}`;
      return `
        <div class="aisle-col">
          <div class="aisle-title">${aisleLabel}</div>
          <div class="rack-grid">
            ${aisleBins.map(b => {
              let cls = `rack-${b.heat_level}`;
              if (heatmapMode === 'temp' && b.configured) {
                cls = b.temp_ok ? 'rack-optimal' : 'rack-overload';
              }
              const metric = !b.configured
                ? 'Chưa cấu hình'
                : b.status === 'quarantine'
                  ? 'Cách ly'
                  : heatmapMode === 'load'
                    ? `${b.fill_pct}%`
                    : heatmapMode === 'temp'
                      ? `${b.current_temp}°C`
                      : (b.food_groups.length ? b.food_groups.map(g => appData.food_groups[g]?.split(' ')[0]).join(',') : 'Trống');
              const sub = !b.configured
                ? 'Cần khai báo'
                : b.status === 'reserved'
                  ? `Giữ chỗ (${b.reserved_expires})`
                  : b.status === 'quarantine'
                    ? 'Không tính cân bằng'
                    : `T${b.level_num} • ${b.used_weight_kg}kg`;
              return `
                <div class="rack-cell ${cls}" onclick="openBinModal('${b.id}')">
                  <div class="rack-id">${b.id}</div>
                  <div class="rack-metric" style="${!b.configured ? 'font-size:11px;' : ''}">${metric}</div>
                  <div class="rack-sub">${sub}</div>
                </div>
              `;
            }).join('')}
          </div>
        </div>
      `;
    }).join('');

    return `
      <div class="zone-card ${wideCls}">
        <div class="zone-head">
          <div>
            <h4>${z.name}</h4>
            <small>${z.description}</small>
          </div>
          <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
            <span class="badge mono ${z.in_temp_range ? 'badge-success' : 'badge-danger'}">${z.current_temp}°C ${z.in_temp_range ? '' : 'Vượt ngưỡng'}</span>
            <span class="badge mono ${z.fill_pct >= 80 ? 'badge-danger' : 'badge-primary'}">${z.fill_pct}% đầy</span>
          </div>
        </div>
        <div class="aisle-grid">${aislesHtml}</div>
      </div>
    `;
  }).join('');
}

// Bin Inspector Modal
window.openBinModal = function(binId) {
  const b = appData.zones.flatMap(z => z.bins).find(x => x.id === binId);
  if (!b) return;
  document.getElementById('modal-title').textContent = `Chi tiết Vị trí ${b.id} (Khu ${b.zone_id} - Dãy ${b.row_num} - Tầng ${b.level_num})`;
  const allValidTargets = appData.zones.flatMap(z => z.bins).filter(x => x.id !== b.id && x.configured && x.status !== 'quarantine');

  document.getElementById('modal-body').innerHTML = `
    <div style="display: flex; gap: 14px; align-items: center; margin-bottom: 14px; flex-wrap: wrap;">
      ${qrPreview(b.qr_svg, b.qr_code, b.qr_content, b.qr_url)}
      <div style="flex: 1; display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px;">
        <div class="zone-card">
          <div class="kpi-label">Max(Thể tích, KL)</div>
          <div style="font-size: 18px; font-weight: 800;">${b.configured ? b.fill_pct + '%' : 'Chưa cấu hình'}</div>
          <small>KL: ${b.weight_pct}% | TT: ${b.volume_pct}%</small>
        </div>
        <div class="zone-card">
          <div class="kpi-label">Nhiệt độ ô</div>
          <div style="font-size: 18px; font-weight: 800; color: ${b.temp_ok ? 'var(--success)' : 'var(--danger)'}">${b.current_temp}°C</div>
          <small>${b.temp_ok ? 'Đạt chuẩn' : 'Bất thường'}</small>
        </div>
        <div class="zone-card">
          <div class="kpi-label">Ô liền kề</div>
          <div style="font-size: 12px; font-weight: 700;">${b.adjacent_ids.join(', ')}</div>
        </div>
      </div>
    </div>
    <div style="display: flex; gap: 8px; margin-bottom: 14px; flex-wrap: wrap;">
      ${b.status === 'quarantine'
        ? `<button class="btn btn-primary btn-sm" onclick="toggleQuarantine('${b.id}', 'unquarantine')">Mở khóa Cách ly</button>`
        : `<button class="btn btn-danger btn-sm" onclick="toggleQuarantine('${b.id}', 'quarantine')">Khóa Cách ly vị trí (FR-INV-08)</button>`
      }
      ${b.status === 'reserved'
        ? `<button class="btn btn-sm" onclick="releaseBin('${b.id}')">Hủy giữ chỗ 20p</button>`
        : ''
      }
    </div>
    <h4 style="font-size: 14px; margin-bottom: 8px;">Các lô hàng đang lưu (${b.lots.length})</h4>
    ${b.lots.length ? b.lots.map(lt => `
      <div class="suggestion-card">
        <div>
          <strong>${lt.sku_name}</strong> (${lt.lot_code})
          <div style="font-size: 12px; color: var(--text-muted);">${lt.weight_kg}kg • ${lt.volume_m3}m³ • HSD: ${lt.expiry_date} (${lt.days_to_expiry} ngày) • Trạng thái: <strong>${lt.status}</strong></div>
        </div>
        <div style="display: flex; gap: 6px; flex-wrap: wrap;">
          <select id="trf-tgt-${lt.id}" style="padding: 4px 6px; border-radius: 6px; border: 1px solid var(--border); background: var(--surface); color: var(--text); font-size: 12px;">
            ${allValidTargets.map(t => `<option value="${t.id}">${t.id} (${t.fill_pct}%)</option>`).join('')}
          </select>
          <button class="btn btn-sm" onclick="transferLot('${lt.id}')">Luân chuyển</button>
          ${['expired', 'quarantined'].includes(lt.status)
            ? `<button class="btn btn-danger btn-sm" onclick="createDisposal('${lt.id}')">Lập phiếu hủy</button>`
            : ''
          }
        </div>
      </div>
    `).join('') : '<p style="font-size: 13px; color: var(--text-muted);">Ô kệ hiện đang trống.</p>'}
  `;
  document.getElementById('modal-backdrop').classList.add('open');
};

document.getElementById('modal-close').addEventListener('click', () => document.getElementById('modal-backdrop').classList.remove('open'));

window.toggleQuarantine = async function(binId, action) {
  const reason = action === 'quarantine' ? (prompt('Nhập lý do khóa cách ly vị trí:', 'Sai lệch nhiệt độ dàn lạnh') || 'Sự cố chất lượng') : '';
  await api('/api/bin/quarantine', { method: 'POST', body: JSON.stringify({ bin_id: binId, action, reason }) });
  showToast(action === 'quarantine' ? `Đã khóa cách ly ô ${binId}.` : `Đã mở khóa ô ${binId}.`);
  document.getElementById('modal-backdrop').classList.remove('open');
  await fetchDashboard();
};

window.releaseBin = async function(binId) {
  await api('/api/putaway/release', { method: 'POST', body: JSON.stringify({ bin_id: binId }) });
  showToast(`Đã nhả giữ chỗ ô ${binId}.`);
  document.getElementById('modal-backdrop').classList.remove('open');
  await fetchDashboard();
};

window.transferLot = async function(lotId) {
  const toBin = document.getElementById(`trf-tgt-${lotId}`).value;
  await api('/api/transfer/create', { method: 'POST', body: JSON.stringify({ lot_id: lotId, to_bin: toBin, execute_now: true }) });
  showToast(`Đã luân chuyển lô sang ô ${toBin} (FR-INV-09).`);
  document.getElementById('modal-backdrop').classList.remove('open');
  await fetchDashboard();
};

window.createDisposal = async function(lotId) {
  const reason = prompt('Lý do tiêu hủy (Quá hạn sử dụng / Hư hỏng nhiệt độ / Hư hỏng bao bì):', 'Quá hạn sử dụng');
  if (!reason) return;
  await api('/api/disposal/create', { method: 'POST', body: JSON.stringify({ lot_id: lotId, reason, witnesses: 'Quản lý kho & NV QC' }) });
  showToast('Đã lập Phiếu đề nghị tiêu hủy (FR-INV-14). Vào mục Tồn kho -> Tiêu hủy để phê duyệt.');
  document.getElementById('modal-backdrop').classList.remove('open');
  await fetchDashboard();
};

// ---------------------------------------------------------------------------
// Inbound Module
// ---------------------------------------------------------------------------
function getCustomSkus() {
  try { return JSON.parse(localStorage.getItem('frostflow_custom_skus') || '[]'); } catch { return []; }
}

function saveCustomSku(skuObj) {
  const list = getCustomSkus().filter(x => x.sku_code !== skuObj.sku_code);
  list.push(skuObj);
  localStorage.setItem('frostflow_custom_skus', JSON.stringify(list));
}

function toggleCustomSkuBox() {
  const sel = document.getElementById('asn-sku');
  const box = document.getElementById('asn-custom-sku-box');
  if (sel && box) box.style.display = sel.value === '__OTHER__' ? 'block' : 'none';
}

function renderInbound() {
  const activeSkus = appData.skus.filter(s => s.active);
  const existingCodes = new Set(activeSkus.map(s => s.sku_code));
  const savedCustoms = getCustomSkus().filter(c => !existingCodes.has(c.sku_code));
  const allSkus = [...activeSkus, ...savedCustoms];

  const skuSel = document.getElementById('asn-sku');
  const prevVal = skuSel.value;
  skuSel.innerHTML = allSkus.map(s =>
    `<option value="${s.sku_code}">${s.sku_code} — ${s.name} (${s.temp_min}~${s.temp_max}°C)</option>`
  ).join('') + `<option value="__OTHER__">+ Khác (Nhập sản phẩm / SKU mới)...</option>`;
  if (prevVal && [...skuSel.options].some(o => o.value === prevVal)) skuSel.value = prevVal;

  const dl = document.getElementById('asn-sku-datalist');
  if (dl) {
    dl.innerHTML = allSkus.map(s =>
      `<option value="${s.sku_code} — ${s.name}"></option><option value="${s.name} (${s.sku_code})"></option>`
    ).join('');
  }

  const grpSel = document.getElementById('asn-new-sku-group');
  if (grpSel && appData.food_groups) {
    grpSel.innerHTML = Object.entries(appData.food_groups).map(([k, v]) => `<option value="${k}">${v}</option>`).join('');
  }
  toggleCustomSkuBox();

  document.getElementById('w-bal').value = appData.putaway_weights.balance;
  document.getElementById('w-door').value = appData.putaway_weights.door;
  document.getElementById('w-lvl').value = appData.putaway_weights.level_weight;
  document.getElementById('w-grp').value = appData.putaway_weights.same_group;

  document.getElementById('asn-tbody').innerHTML = appData.asns.map(a => {
    let actionHtml = '';
    if (a.status === 'pending_receive') {
      actionHtml = `<button class="btn btn-sm" onclick="fillMatch('${a.lot_code}', ${a.expected_weight_kg})">Đối chiếu nhận</button>
                    <button class="btn btn-sm" onclick="reprintQR('${a.id}')">In lại QR (${a.qr_reprint_count})</button>`;
    } else if (a.status === 'matched_wait_qc' || a.status === 'discrepancy_wait_qc') {
      actionHtml = `<button class="btn btn-primary btn-sm" onclick="openQcModal('${a.id}')">Kiểm tra QC (FR-IN-05)</button>`;
    } else if (a.status === 'quarantined') {
      actionHtml = `<button class="btn btn-danger btn-sm" onclick="decideQuarantine('${a.id}', 'tra_ncc')">Trả NCC</button>
                    <button class="btn btn-sm" onclick="decideQuarantine('${a.id}', 'tai_kiem')">Tái kiểm</button>`;
    } else if (a.status === 'qc_passed') {
      actionHtml = `<button class="btn btn-primary btn-sm" onclick="openPutawayModal('${a.id}')">Gợi ý &amp; Cất hàng (FR-IN-09..12)</button>`;
    } else {
      actionHtml = `<span class="badge badge-success">Hoàn tất</span>`;
    }
    return `
      <tr>
        <td><div style="display:flex;align-items:center;gap:8px;">${qrPreview(a.qr_svg, a.lot_code, a.qr_content, a.qr_url)}<div><strong>${a.lot_code}</strong></div></div></td>
        <td><strong>${a.asn_code}</strong><div style="font-size:12px;color:var(--text-muted);">${a.supplier}</div></td>
        <td>${a.sku_code}<div style="font-size:12px;color:var(--text-muted);">${a.received_weight_kg || a.expected_weight_kg} kg • ${a.pallet_volume_m3} m³ • HSD ${a.expiry_date}</div></td>
        <td><span class="badge ${a.status === 'quarantined' || a.status === 'rejected' ? 'badge-danger' : a.status === 'putaway_done' ? 'badge-success' : 'badge-primary'}">${a.status}</span>
            <div style="font-size:11px;color:var(--text-muted);">${a.discrepancy_note || a.defect_note || ''}</div>
        </td>
        <td><div style="display:flex;gap:6px;flex-wrap:wrap;">${actionHtml}</div></td>
      </tr>
    `;
  }).join('');
}

document.getElementById('asn-sku').addEventListener('change', toggleCustomSkuBox);

document.getElementById('asn-sku-search').addEventListener('input', (e) => {
  const q = e.target.value.trim().toLowerCase();
  if (!q) return;
  const sel = document.getElementById('asn-sku');
  const match = [...sel.options].find(o => o.value !== '__OTHER__' && o.textContent.toLowerCase().includes(q));
  if (match) {
    sel.value = match.value;
    toggleCustomSkuBox();
  }
});

document.getElementById('asn-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  let skuCode = document.getElementById('asn-sku').value;

  if (skuCode === '__OTHER__') {
    const newName = document.getElementById('asn-new-sku-name').value.trim();
    if (!newName) return showToast('Vui lòng nhập Tên sản phẩm mới!', true);
    const rawCode = document.getElementById('asn-new-sku-code').value.trim().toUpperCase();
    skuCode = rawCode || ('SKU-NEW-' + Math.random().toString(36).slice(2, 6).toUpperCase());
    const [tmin, tmax] = document.getElementById('asn-new-sku-zone').value.split('|').map(Number);
    const fg = document.getElementById('asn-new-sku-group').value;
    const newSkuPayload = {
      sku_code: skuCode,
      name: newName,
      unit: 'kg',
      food_group: fg,
      temp_min: tmin,
      temp_max: tmax,
      shelf_life_days: 90,
      near_expiry_days: 7,
      safety_stock_kg: 300,
      abc_class: 'B',
      incompatible_groups: [],
    };
    await api('/api/sku/upsert', { method: 'POST', body: JSON.stringify(newSkuPayload) });
    saveCustomSku(newSkuPayload);
    document.getElementById('asn-new-sku-name').value = '';
    document.getElementById('asn-new-sku-code').value = '';
    showToast(`Đã lưu sản phẩm mới ${skuCode} — ${newName} vào danh mục.`);
  } else {
    // If user selected a locally saved custom SKU that isn't on server yet (after server restart)
    const serverHas = appData.skus.some(s => s.sku_code === skuCode);
    if (!serverHas) {
      const localSku = getCustomSkus().find(s => s.sku_code === skuCode);
      if (localSku) await api('/api/sku/upsert', { method: 'POST', body: JSON.stringify(localSku) });
    }
  }

  const data = await api('/api/asn/create', {
    method: 'POST',
    body: JSON.stringify({
      supplier: document.getElementById('asn-supplier').value,
      sku_code: skuCode,
      expected_weight_kg: document.getElementById('asn-weight').value,
      expected_pallets: document.getElementById('asn-pallets').value,
      pallet_volume_m3: document.getElementById('asn-vol').value,
      expiry_date: document.getElementById('asn-exp').value,
    }),
  });
  showToast(`Đã tiếp nhận ${data.asn.asn_code} & sinh tem QR ${data.asn.lot_code}.`);
  await fetchDashboard();
});

document.getElementById('asn-import-file').addEventListener('change', async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const fd = new FormData();
  fd.append('file', file);
  const res = await api('/api/asn/import', { method: 'POST', body: fd });
  showToast(`Import thành công ${res.imported} ASN.`);
  await fetchDashboard();
});

window.fillMatch = function(lotCode, w) {
  document.getElementById('match-ref').value = lotCode;
  document.getElementById('match-weight').value = w;
  document.getElementById('match-ref').focus();
};

window.reprintQR = async function(asnId) {
  const res = await api('/api/asn/reprint', { method: 'POST', body: JSON.stringify({ asn_id: asnId }) });
  showQrLabel(res.qr_svg, res.lot_code, res.qr_content, res.qr_url);
  await fetchDashboard();
};

document.getElementById('match-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const res = await api('/api/asn/match', {
    method: 'POST',
    body: JSON.stringify({
      asn_ref: document.getElementById('match-ref').value,
      actual_sku: document.getElementById('match-sku').value,
      actual_weight: document.getElementById('match-weight').value,
      note: document.getElementById('match-note').value,
    }),
  });
  showToast(`Đối chiếu hoàn tất: ${res.asn.discrepancy_note}`);
  await fetchDashboard();
});

window.openQcModal = function(asnId) {
  const a = appData.asns.find(x => x.id === asnId);
  document.getElementById('modal-title').textContent = `Kiểm tra QC — ${a.lot_code} (${a.sku_code})`;
  document.getElementById('modal-body').innerHTML = `
    <p style="font-size:13px;color:var(--text-muted);margin-bottom:12px;">Ngưỡng nhiệt độ chuẩn SKU: <strong>${a.req_temp_min}°C ~ ${a.req_temp_max}°C</strong></p>
    <form id="qc-modal-form" style="display:flex;flex-direction:column;gap:10px;">
      <div class="form-grid">
        <div class="field"><label>Nhiệt độ lõi đo được (°C)</label><input type="number" step="0.1" id="qc-temp" value="${a.req_temp_min + 1}" required /></div>
        <div class="field"><label>Ngoại quan bao bì</label><select id="qc-pkg"><option value="true">Đạt (Nguyên vẹn)</option><option value="false">Không đạt (Rách/Rã đông)</option></select></div>
        <div class="field"><label>Phạm vi lỗi (nếu có)</label><select id="qc-scope"><option value="toan_phan">Toàn phần</option><option value="cuc_bo">Cục bộ (Tách phần đạt)</option></select></div>
        <div class="field"><label>KL lỗi cục bộ (kg)</label><input type="number" id="qc-def-w" value="0" min="0" /></div>
      </div>
      <div class="field"><label>Ghi chú lỗi (nếu không đạt)</label><input type="text" id="qc-note" placeholder="VD: Rách thùng carton..." /></div>
      <button type="submit" class="btn btn-primary">Ghi nhận kết quả QC (FR-IN-05/06/07/08)</button>
    </form>
  `;
  document.getElementById('modal-backdrop').classList.add('open');
  document.getElementById('qc-modal-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const res = await api('/api/asn/qc', {
      method: 'POST',
      body: JSON.stringify({
        asn_id: asnId,
        core_temp: document.getElementById('qc-temp').value,
        packaging_ok: document.getElementById('qc-pkg').value === 'true',
        defect_scope: document.getElementById('qc-scope').value,
        defect_weight_kg: document.getElementById('qc-def-w').value,
        defect_note: document.getElementById('qc-note').value,
      }),
    });
    showToast(`Kết quả QC: ${res.status}`);
    document.getElementById('modal-backdrop').classList.remove('open');
    await fetchDashboard();
  });
};

window.decideQuarantine = async function(asnId, decision) {
  await api('/api/asn/quarantine-decide', { method: 'POST', body: JSON.stringify({ asn_id: asnId, decision }) });
  showToast(`Quản lý đã chốt xử lý lô cách ly: ${decision}`);
  await fetchDashboard();
};

window.openPutawayModal = async function(asnId) {
  const res = await api('/api/putaway/suggest', { method: 'POST', body: JSON.stringify({ asn_id: asnId, reserve: true }) });
  document.getElementById('modal-title').textContent = 'Gợi ý Vị trí Putaway, Giữ chỗ 20p & Quét QR xác nhận';
  if (res.status === 'no_space') {
    document.getElementById('modal-body').innerHTML = `
      <div class="alert-item critical"><div><strong>Cảnh báo hết chỗ (FR-IN-13)!</strong><div style="font-size:12px;">Lý do loại: ${res.rejected_sample.join(' | ')}</div></div></div>
      <div style="display:flex;gap:8px;margin-top:10px;">
        <button class="btn btn-danger btn-sm" onclick="handlePutawayExc('${asnId}', 'tu_choi')">Từ chối nhận</button>
        <button class="btn btn-sm" onclick="handlePutawayExc('${asnId}', 'cho')">Giữ ở khu chờ</button>
      </div>
    `;
    document.getElementById('modal-backdrop').classList.add('open');
    return;
  }
  document.getElementById('modal-body').innerHTML = `
    ${res.zone_near_full_warning ? `<div class="alert-item warning"><div><strong>Khu vực đang đạt &ge; 80% sức chứa (FR-IN-13)</strong></div></div>` : ''}
    <div style="margin-bottom:10px;font-size:13px;">Đã giữ chỗ thời gian thực ô <strong>${res.reserved.bin_id}</strong> đến <strong>${res.reserved.expires_at}</strong> (20 phút — FR-IN-11).</div>
    ${res.suggestions.map((s, idx) => `
      <div class="suggestion-card ${idx === 0 ? 'best' : ''}">
        <div>
          <strong>${idx === 0 ? '[Tốt nhất] ' : ''}${s.bin_id}</strong> (${s.zone_name} • Tầng ${s.level_num}) — Điểm: <strong>${s.total_score}/100</strong>
          <div style="font-size:12px;color:var(--text-muted);">Tải dự kiến: ${s.projected_fill_pct}% | Cân bằng: ${s.breakdown.balance} • Gần cửa: ${s.breakdown.door} • Tầng: ${s.breakdown.level_weight} • Nhóm: ${s.breakdown.same_group}</div>
        </div>
      </div>
    `).join('')}
    <form id="putaway-confirm-form" style="margin-top:14px;display:flex;gap:8px;">
      <input type="text" id="putaway-scan-bin" aria-label="Mã ô kệ" placeholder="Quét hoặc nhập mã ô kệ" style="flex:1;padding:9px;border-radius:8px;border:1px solid var(--border);background:var(--surface-2);color:var(--text);" required />
      <button type="submit" class="btn btn-primary">Quét QR &amp; Cất hàng (FR-IN-12)</button>
    </form>
  `;
  document.getElementById('modal-backdrop').classList.add('open');
  const binInput = document.getElementById('putaway-scan-bin');
  binInput.focus();
  document.getElementById('putaway-confirm-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    await api('/api/putaway/confirm', {
      method: 'POST',
      body: JSON.stringify({ asn_id: asnId, scanned_bin: binInput.value }),
    });
    showToast('Cất hàng thành công & đã cập nhật Heatmap (FR-INV-04)!');
    document.getElementById('modal-backdrop').classList.remove('open');
    await fetchDashboard();
  });
};

window.handlePutawayExc = async function(asnId, decision) {
  await api('/api/putaway/exception', { method: 'POST', body: JSON.stringify({ asn_id: asnId, decision }) });
  showToast(`Đã áp dụng xử lý ngoại lệ: ${decision}`);
  document.getElementById('modal-backdrop').classList.remove('open');
  await fetchDashboard();
};

document.getElementById('weights-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  await api('/api/mis/weights', {
    method: 'POST',
    body: JSON.stringify({
      balance: document.getElementById('w-bal').value,
      door: document.getElementById('w-door').value,
      level_weight: document.getElementById('w-lvl').value,
      same_group: document.getElementById('w-grp').value,
    }),
  });
  showToast('Đã lưu trọng số xếp hạng Putaway.');
  await fetchDashboard();
});

// ---------------------------------------------------------------------------
// Inventory Module
// ---------------------------------------------------------------------------
function renderInventory() {
  // Safety Stock red banner (FR-INV-06)
  const lowSkus = appData.skus.filter(s => s.below_safety);
  document.getElementById('safety-alert-banner').innerHTML = lowSkus.length
    ? `<div class="alert-item critical"><div><strong>CẢNH BÁO ĐỎ SAFETY STOCK (FR-INV-06):</strong> ${lowSkus.map(s => `${s.name} (${s.available_kg}/${s.safety_stock_kg}kg)`).join(' • ')}</div></div>`
    : '';

  renderInventoryRows(appData.inventory);

  // SKU Form groups & incompatibility checkboxes
  const fgEntries = Object.entries(appData.food_groups);
  document.getElementById('sku-group').innerHTML = fgEntries.map(([k, v]) => `<option value="${k}">${v}</option>`).join('');
  document.getElementById('sku-incompat-boxes').innerHTML = fgEntries.map(([k, v]) => `
    <label style="display:inline-flex;align-items:center;gap:4px;"><input type="checkbox" name="incompat" value="${k}" /> ${v}</label>
  `).join('');

  document.getElementById('sku-tbody').innerHTML = appData.skus.map(s => `
    <tr class="${s.below_safety ? 'row-danger' : ''}">
      <td><strong>${s.sku_code}</strong></td>
      <td>${s.name} <span class="badge badge-primary">ABC: ${s.abc_class}</span></td>
      <td>${s.food_group_label}<div style="font-size:11px;color:var(--text-muted);">Cấm cạnh: ${s.incompatible_groups.join(', ') || 'Không'}</div></td>
      <td>${s.temp_min}°C ~ ${s.temp_max}°C</td>
      <td><strong>${s.available_kg} kg</strong></td>
      <td>${s.safety_stock_kg} kg</td>
      <td><span class="badge ${s.active ? 'badge-success' : 'badge-danger'}">${s.active ? 'Active' : 'Inactive'}</span></td>
      <td><button class="btn btn-sm" onclick="toggleSku('${s.sku_code}')">${s.active ? 'Vô hiệu hóa' : 'Kích hoạt'}</button></td>
    </tr>
  `).join('');

  // Cycle Counts
  document.getElementById('cycle-tbody').innerHTML = appData.cycle_counts.map(t => `
    <tr>
      <td><strong>${t.id}</strong></td>
      <td>${t.bin_id}</td>
      <td>${t.lot_code} (Nhóm ${t.abc_class})</td>
      <td>${t.actual_weight_kg !== null ? t.actual_weight_kg + ' kg' : `<input type="number" id="cc-w-${t.id}" placeholder="Nhập SL đếm" style="width:95px;padding:4px;" />`}</td>
      <td>${t.status === 'pending' ? 'Ẩn (Kiểm mù)' : `${t.diff_kg} kg (${t.diff_pct}%)`}</td>
      <td>${t.status === 'pending' ? `<input type="text" id="cc-r-${t.id}" placeholder="Lý do nếu lệch" style="width:120px;padding:4px;" />` : (t.reason || '-')}</td>
      <td><span class="badge ${t.status === 'pending_approval' ? 'badge-warning' : t.status === 'approved' || t.status === 'matched' ? 'badge-success' : 'badge-primary'}">${t.status}</span></td>
      <td>
        ${t.status === 'pending' ? `<button class="btn btn-primary btn-sm" onclick="submitCycle('${t.id}', '${t.bin_id}')">Gửi đếm</button>` : ''}
        ${t.status === 'pending_approval' ? `
          <button class="btn btn-primary btn-sm" onclick="approveCycle('${t.id}', true)">Duyệt</button>
          <button class="btn btn-danger btn-sm" onclick="approveCycle('${t.id}', false)">Từ chối</button>
        ` : ''}
      </td>
    </tr>
  `).join('');

  // Transfers & Disposals
  document.getElementById('transfers-list').innerHTML = appData.transfers.length
    ? appData.transfers.map(tr => `<div class="suggestion-card" style="margin-top:0;"><div><strong>${tr.id}</strong>: ${tr.lot_code} (${tr.sku_name}) — ${tr.from_bin} &rarr; ${tr.to_bin} (${tr.weight_kg}kg)</div><span class="badge badge-success">${tr.status}</span></div>`).join('')
    : `<p style="font-size:13px;color:var(--text-muted);">Chưa có lệnh luân chuyển nội bộ nào.</p>`;

  document.getElementById('disposal-tbody').innerHTML = appData.disposals.map(d => `
    <tr>
      <td><strong>${d.id}</strong></td>
      <td>${d.lot_code} (${d.sku_name})</td>
      <td>${d.bin_id}</td>
      <td>${d.weight_kg} kg</td>
      <td>${d.reason}</td>
      <td><span class="badge ${d.status === 'approved' ? 'badge-success' : d.status === 'rejected' ? 'badge-danger' : 'badge-warning'}">${d.status}</span></td>
      <td>
        ${d.status === 'pending' ? `
          <button class="btn btn-primary btn-sm" onclick="approveDisposal('${d.id}', true)">Duyệt hủy</button>
          <button class="btn btn-sm" onclick="approveDisposal('${d.id}', false)">Từ chối</button>
        ` : `<button class="btn btn-sm" onclick="downloadReport('disposal', 'pdf', '${d.id}')">Tải PDF</button>`}
      </td>
    </tr>
  `).join('');
}

function renderInventoryRows(rows) {
  const q = document.getElementById('inv-search').value.toLowerCase();
  const zf = document.getElementById('inv-zone-filter').value;
  const filtered = rows.filter(r => {
    const matchQ = !q || `${r.lot_code} ${r.sku_code} ${r.sku_name} ${r.bin_id}`.toLowerCase().includes(q);
    const matchZ = !zf || r.zone_id === zf;
    return matchQ && matchZ;
  });

  document.getElementById('inventory-tbody').innerHTML = filtered.map(r => {
    const stBadge = r.status === 'expired' || r.status === 'quarantined'
      ? 'badge-danger'
      : r.status === 'near_expiry'
        ? 'badge-warning'
        : 'badge-success';
    return `
      <tr>
        <td>${qrPreview(r.qr_svg, r.lot_code, r.qr_content, r.qr_url)}</td>
        <td><strong>${r.lot_code}</strong><div style="font-size:11px;color:var(--text-muted);">${r.sku_code} (ABC: ${r.abc_class})</div></td>
        <td>${r.sku_name}<div style="font-size:11px;color:var(--text-muted);">${r.food_group}</div></td>
        <td><span class="badge badge-primary">${r.bin_id}</span><div style="font-size:11px;color:var(--text-muted);">Khu ${r.zone_id} • Dãy ${r.row_num} • Tầng ${r.level_num}</div></td>
        <td><strong>${r.weight_kg} kg</strong><div style="font-size:11px;color:var(--text-muted);">${r.volume_m3} m³ • Lưu ${r.days_in_storage} ngày</div></td>
        <td>${r.expiry_date}<div style="font-size:11px;color:var(--text-muted);">Còn ${r.days_to_expiry} ngày</div></td>
        <td><span class="badge ${stBadge}">${r.status}</span> ${r.bin_quarantined ? '<span class="badge badge-purple">Ô Cách ly</span>' : ''}</td>
        <td><button class="btn btn-sm" onclick="openBinModal('${r.bin_id}')">Chi tiết ô</button></td>
      </tr>
    `;
  }).join('');
}

document.getElementById('inv-search').addEventListener('input', async () => {
  const q = document.getElementById('inv-search').value;
  const z = document.getElementById('inv-zone-filter').value;
  const data = await api(`/api/inventory/search?q=${encodeURIComponent(q)}&zone_id=${encodeURIComponent(z)}`);
  renderInventoryRows(data.rows);
});
document.getElementById('inv-zone-filter').addEventListener('change', () => renderInventoryRows(appData.inventory));

document.getElementById('btn-expiry-scan').addEventListener('click', async () => {
  const res = await api('/api/inventory/expiry-scan', { method: 'POST' });
  showToast(`Đã quét ${res.scanned} lô hàng, cập nhật ${res.changed} lô (FR-INV-03).`);
  await fetchDashboard();
});

document.getElementById('sku-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const incompat = [...document.querySelectorAll('input[name="incompat"]:checked')].map(el => el.value);
  await api('/api/sku/upsert', {
    method: 'POST',
    body: JSON.stringify({
      sku_code: document.getElementById('sku-code').value,
      name: document.getElementById('sku-name').value,
      food_group: document.getElementById('sku-group').value,
      temp_min: document.getElementById('sku-tmin').value,
      temp_max: document.getElementById('sku-tmax').value,
      shelf_life_days: document.getElementById('sku-shelf').value,
      near_expiry_days: document.getElementById('sku-near').value,
      safety_stock_kg: document.getElementById('sku-safety').value,
      abc_class: document.getElementById('sku-abc').value,
      incompatible_groups: incompat,
    }),
  });
  showToast('Đã lưu SKU & Ma trận chống lây nhiễm chéo.');
  await fetchDashboard();
});

window.toggleSku = async function(code) {
  await api('/api/sku/toggle', { method: 'POST', body: JSON.stringify({ sku_code: code }) });
  showToast(`Đã cập nhật trạng thái SKU ${code} (Không xóa vật lý).`);
  await fetchDashboard();
};

document.getElementById('btn-gen-cycle').addEventListener('click', async () => {
  const res = await api('/api/cycle/generate', { method: 'POST' });
  showToast(`Đã tạo ${res.tasks.length} nhiệm vụ kiểm kê luân phiên ABC.`);
  await fetchDashboard();
});

window.submitCycle = async function(taskId, binId) {
  const w = document.getElementById(`cc-w-${taskId}`).value;
  const r = document.getElementById(`cc-r-${taskId}`).value;
  if (!w) return showToast('Vui lòng nhập số lượng thực tế.', true);
  const res = await api('/api/cycle/submit', { method: 'POST', body: JSON.stringify({ task_id: taskId, scanned_bin: binId, actual_weight: w, reason: r }) });
  showToast(`Kiểm kê ${res.task.status}: lệch ${res.task.diff_kg} kg.`);
  await fetchDashboard();
};

window.approveCycle = async function(taskId, approve) {
  await api('/api/cycle/approve', { method: 'POST', body: JSON.stringify({ task_id: taskId, approve }) });
  showToast(approve ? 'Đã duyệt điều chỉnh tồn kho!' : 'Đã từ chối điều chỉnh.');
  await fetchDashboard();
};

window.approveDisposal = async function(did, approve) {
  await api('/api/disposal/approve', { method: 'POST', body: JSON.stringify({ disposal_id: did, approve }) });
  showToast(approve ? 'Đã phê duyệt tiêu hủy & giải phóng ô kệ.' : 'Đã từ chối tiêu hủy.');
  await fetchDashboard();
};

document.getElementById('btn-export-disposal-pdf').addEventListener('click', (e) => {
  e.preventDefault();
  downloadReport('disposal', 'pdf');
});

// ---------------------------------------------------------------------------
// Outbound Module
// ---------------------------------------------------------------------------
function renderOutbound() {
  document.getElementById('ord-sku').innerHTML = appData.skus.filter(s => s.active).map(s =>
    `<option value="${s.sku_code}">${s.sku_code} — ${s.name} (Khả dụng: ${s.available_kg} kg)</option>`
  ).join('');

  document.getElementById('orders-tbody').innerHTML = appData.orders.map(o => {
    const pickHtml = o.assigned_lots.length
      ? o.assigned_lots.map(ln => `
          <div style="font-size:12px;">
            Kệ <strong>${ln.bin_id}</strong> (Tầng ${ln.level_num}) • Lô <strong>${ln.lot_code}</strong> • ${ln.take_kg}kg (HSD ${ln.expiry_date})
            ${ln.picked ? '<span class="badge badge-success">Đã lấy</span>' : '<span class="badge badge-warning">Chờ lấy</span>'}
          </div>
        `).join('')
      : '<span style="color:var(--text-muted);font-size:12px;">Chưa gán FEFO</span>';

    let actHtml = '';
    if (o.status === 'fefo_assigned') {
      actHtml = `<button class="btn btn-primary btn-sm" onclick="openPickModal('${o.id}')">Quét lấy hàng FEFO (FR-OUT-05)</button>`;
    } else if (o.status === 'picked') {
      actHtml = `<button class="btn btn-primary btn-sm" onclick="packOrder('${o.id}')">Đóng gói &amp; Sinh QR (FR-OUT-06)</button>`;
    } else if (o.status === 'packed') {
      actHtml = `<button class="btn btn-primary btn-sm" onclick="handoverOrder('${o.id}', ${o.requested_weight_kg})">Bàn giao Tài xế (FR-OUT-07)</button>
                 <button class="btn btn-sm" onclick="downloadReport('shipping_label','pdf','${o.id}')">In Tem PDF</button>`;
    } else if (o.status === 'handed_over') {
      actHtml = `<button class="btn btn-primary btn-sm" onclick="shipOrder('${o.id}')">Xác nhận Đã xuất kho (FR-OUT-09)</button>`;
    } else if (o.status === 'shipped') {
      actHtml = `<span class="badge badge-success">Đã xuất (${o.tracking_code})</span>`;
    }
    if (o.tracking_qr_svg) {
      actHtml += qrPreview(o.tracking_qr_svg, o.tracking_code, o.tracking_qr_content, o.tracking_qr_url);
    }

    return `
      <tr>
        <td><input type="checkbox" class="wave-chk" value="${o.id}" /></td>
        <td><strong>${o.order_code}</strong>${o.wave_id ? `<div class="badge badge-primary">${o.wave_id}</div>` : ''}</td>
        <td>${o.customer_name}<div style="font-size:11px;color:var(--text-muted);">${o.customer_contact}</div></td>
        <td>${o.sku_name}<div style="font-size:12px;font-weight:700;">${o.requested_weight_kg} kg</div></td>
        <td>${pickHtml}</td>
        <td><span class="badge badge-primary">${o.status}</span></td>
        <td><div style="display:flex;gap:6px;flex-wrap:wrap;">${actHtml}</div></td>
      </tr>
    `;
  }).join('');

  document.getElementById('notif-log-list').innerHTML = appData.notifications_log.length
    ? appData.notifications_log.map(n => `<div class="alert-item"><div><strong>${n.customer}</strong> (${n.timestamp})<div style="font-size:12px;color:var(--text-muted);">${n.message}</div></div></div>`).join('')
    : '<p style="font-size:13px;color:var(--text-muted);">Chưa có thông báo xuất kho nào.</p>';
}

document.getElementById('order-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const res = await api('/api/order/create', {
    method: 'POST',
    body: JSON.stringify({
      customer_name: document.getElementById('ord-cust').value,
      customer_contact: document.getElementById('ord-contact').value,
      sku_code: document.getElementById('ord-sku').value,
      requested_weight_kg: document.getElementById('ord-qty').value,
    }),
  });
  showToast(`Đã tạo đơn ${res.order.order_code} & tự động gán lô FEFO.`);
  await fetchDashboard();
});

document.getElementById('btn-create-wave').addEventListener('click', async () => {
  const ids = [...document.querySelectorAll('.wave-chk:checked')].map(el => el.value);
  const res = await api('/api/order/wave', { method: 'POST', body: JSON.stringify({ order_ids: ids, criteria: 'sku' }) });
  showToast(`Đã gom Wave ${res.wave.id} cho ${res.wave.order_ids.length} đơn.`);
  await fetchDashboard();
});

window.openPickModal = function(orderId) {
  const o = appData.orders.find(x => x.id === orderId);
  const next = o.assigned_lots.find(x => !x.picked);
  if (!next) return;
  document.getElementById('modal-title').textContent = `Picking List — ${o.order_code} (FR-OUT-05 / FR-INV-07)`;
  document.getElementById('modal-body').innerHTML = `
    <div class="zone-card" style="margin-bottom:12px;">
      <div>Đến: <strong>Khu ${next.zone_id} &rarr; Dãy ${next.row_num} &rarr; Tầng ${next.level_num} &rarr; Ô ${next.bin_id}</strong></div>
      <div>Lô FEFO yêu cầu: <strong>${next.lot_code}</strong> (${next.take_kg} kg • HSD ${next.expiry_date})</div>
    </div>
    <form id="pick-scan-form" style="display:flex;gap:8px;flex-wrap:wrap;">
      <input type="text" id="pick-scan-code" aria-label="Mã lô FEFO" placeholder="Quét hoặc nhập mã lô" style="flex:1;padding:10px;border-radius:8px;border:1px solid var(--border);background:var(--surface-2);color:var(--text);" required />
      <button type="submit" class="btn btn-primary btn-touch">Xác nhận Lấy hàng</button>
    </form>
  `;
  document.getElementById('modal-backdrop').classList.add('open');
  const lotInput = document.getElementById('pick-scan-code');
  lotInput.focus();
  document.getElementById('pick-scan-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    await api('/api/order/pick', { method: 'POST', body: JSON.stringify({ order_id: orderId, scanned_lot: lotInput.value }) });
    showToast('Khớp lô FEFO! Đã lấy hàng thành công.');
    document.getElementById('modal-backdrop').classList.remove('open');
    await fetchDashboard();
  });
};

window.packOrder = async function(oid) {
  const res = await api('/api/order/pack', { method: 'POST', body: JSON.stringify({ order_id: oid }) });
  showToast(`Đã đóng gói & sinh vận đơn ${res.order.tracking_code}.`);
  await fetchDashboard();
};

window.handoverOrder = async function(oid, expectedKg) {
  const driver = prompt('Tên tài xế xe tải nhận hàng:', 'Nguyễn Văn Tài');
  if (!driver) return;
  const sig = prompt('Chữ ký xác nhận điện tử của tài xế:', driver);
  if (!sig) return;
  await api('/api/order/handover', { method: 'POST', body: JSON.stringify({ order_id: oid, driver_name: driver, signature: sig, actual_kg: expectedKg }) });
  showToast('Tài xế đã ký biên bản bàn giao (FR-OUT-07).');
  await fetchDashboard();
};

window.shipOrder = async function(oid) {
  await api('/api/order/ship', { method: 'POST', body: JSON.stringify({ order_id: oid }) });
  showToast('Đã xác nhận xuất kho, trừ tồn & gửi Email/SMS thông báo khách hàng (FR-OUT-08/09)!');
  await fetchDashboard();
};

// ---------------------------------------------------------------------------
// Bottlenecks, Rebalance & Alerts
// ---------------------------------------------------------------------------
function renderBottlenecks() {
  const bn = appData.bottlenecks;
  document.getElementById('dock-time-label').textContent = `Thời gian nhận hàng trung bình toàn kho (Cửa nhận): ${bn.dock_avg_receiving_sec} giây`;

  const bnHtml = bn.zones.map(z => `
    <div class="alert-item ${z.has_bottleneck ? 'critical' : ''}" style="border-left-color: ${z.has_bottleneck ? 'var(--danger)' : 'var(--success)'};">
      <div>
        <strong>${z.zone_name}</strong> — Đầy: ${z.fill_pct}% | TB Cất/Lấy: ${z.avg_ops_sec}s | Lỗi nhiệt: ${z.temp_anomaly_count}
        <div style="margin-top:4px;">
          ${z.bottleneck_types.length
            ? z.bottleneck_types.map(t => `<span class="badge badge-danger" style="margin-right:4px;">${t}</span>`).join('')
            : '<span class="badge badge-success">Vận hành ổn định</span>'}
        </div>
      </div>
    </div>
  `).join('');

  document.getElementById('overview-bottleneck-list').innerHTML = bnHtml;
  document.getElementById('full-bottleneck-table').innerHTML = bnHtml;

  document.getElementById('full-rebalance-list').innerHTML = appData.rebalance.length
    ? appData.rebalance.map(r => `
        <div class="suggestion-card" style="margin-top:0;">
          <div><strong>${r.sku_name}</strong> (${r.lot_code}, ${r.weight_kg}kg)<div style="font-size:12px;color:var(--text-muted);">${r.from_bin} (${r.from_fill}%) &rarr; ${r.to_bin} (${r.to_fill}%)</div></div>
          <button class="btn btn-primary btn-sm" onclick="quickRebalance('${r.lot_id}','${r.to_bin}')">Điều chuyển</button>
        </div>
      `).join('')
    : '<p style="font-size:13px;color:var(--text-muted);">Tải trọng các kệ đang cân bằng.</p>';

  document.getElementById('low-fill-list').innerHTML = appData.low_fill_consolidation.length
    ? appData.low_fill_consolidation.map(c => `
        <div class="suggestion-card" style="margin-top:0;">
          <div><strong>Ô ${c.from_bin} (${c.from_fill}% &lt; 30%)</strong><div style="font-size:12px;color:var(--text-muted);">${c.sku_name} (${c.weight_kg}kg)${c.to_bin ? ` &rarr; Gợi ý dồn sang ${c.to_bin} (${c.to_fill}%)` : ''}</div></div>
          ${c.to_bin ? `<button class="btn btn-sm" onclick="quickRebalance('${c.lot_id}','${c.to_bin}')">Dồn hàng</button>` : ''}
        </div>
      `).join('')
    : '<p style="font-size:13px;color:var(--text-muted);">Không có ô kệ lấp đầy dưới 30%.</p>';
}

window.quickRebalance = async function(lotId, toBin) {
  await api('/api/transfer/create', { method: 'POST', body: JSON.stringify({ lot_id: lotId, to_bin: toBin, execute_now: true }) });
  showToast(`Đã điều chuyển sang ô ${toBin} thành công.`);
  await fetchDashboard();
};

function renderAlerts() {
  const renderList = (list) => list.length
    ? list.map(a => `
        <div class="alert-item ${a.severity} ${a.acknowledged ? 'acked' : ''}">
          <div><strong>${a.title}</strong><div style="font-size:12px;color:var(--text-muted);">${a.message}</div></div>
          ${a.acknowledged ? '<span class="badge badge-success">Đã xử lý</span>' : `<button class="btn btn-sm" onclick="ackAlert('${a.id}')">Xác nhận</button>`}
        </div>
      `).join('')
    : '<p style="font-size:13px;color:var(--text-muted);">Không có cảnh báo.</p>';

  document.getElementById('overview-alerts-list').innerHTML = renderList(appData.alerts.filter(a => !a.acknowledged).slice(0, 4));
  document.getElementById('full-alerts-list').innerHTML = renderList(appData.alerts);
}

window.ackAlert = async function(aid) {
  await api('/api/alerts/ack', { method: 'POST', body: JSON.stringify({ alert_id: aid }) });
  await fetchDashboard();
};

// ---------------------------------------------------------------------------
// Reports & Audit Trail
// ---------------------------------------------------------------------------
function renderReports() {
  const maxVal = Math.max(1, ...appData.monthly_disposal_history.map(m => m.expired + m.temp_damage));
  document.getElementById('disposal-chart').innerHTML = appData.monthly_disposal_history.map(m => {
    const hExp = Math.round((m.expired / maxVal) * 130);
    const hTmp = Math.round((m.temp_damage / maxVal) * 130);
    return `
      <div class="bar-col">
        <div style="font-size:11px;font-weight:700;">${m.expired + m.temp_damage}</div>
        <div class="bar-stack">
          <div class="bar-exp" style="height:${hExp}px;" title="Quá hạn: ${m.expired}"></div>
          <div class="bar-temp" style="height:${hTmp}px;" title="Hư hỏng nhiệt: ${m.temp_damage}"></div>
        </div>
        <div style="font-size:11px;color:var(--text-muted);">${m.month}</div>
      </div>
    `;
  }).join('');

  renderAuditRows(appData.audit_logs);
}

function renderAuditRows(logs) {
  document.getElementById('audit-tbody').innerHTML = logs.map(l => `
    <tr>
      <td>${l.timestamp}</td>
      <td><strong>${l.username}</strong> (${l.role})</td>
      <td><span class="badge badge-primary">${l.module}</span></td>
      <td>${l.action}</td>
      <td><strong>${l.target_id}</strong></td>
      <td style="font-size:12px;color:var(--text-muted);">${l.detail}</td>
    </tr>
  `).join('');
}

document.getElementById('btn-audit-search').addEventListener('click', async () => {
  const q = document.getElementById('audit-q').value;
  const u = document.getElementById('audit-user').value;
  const res = await api(`/api/audit/trace?q=${encodeURIComponent(q)}&user=${encodeURIComponent(u)}`);
  renderAuditRows(res.logs);
});

window.downloadReport = function(kind, fmt, id = '') {
  const days = document.getElementById('aging-days')?.value || 90;
  const url = `/api/export?kind=${encodeURIComponent(kind)}&fmt=${encodeURIComponent(fmt)}&days=${days}&id=${encodeURIComponent(id)}&token=${encodeURIComponent(authToken)}`;
  window.open(url, '_blank');
  showToast(`Đang xuất báo cáo ${kind.toUpperCase()} (${fmt.toUpperCase()}) kèm Timestamp...`);
};

// ---------------------------------------------------------------------------
// Admin Module
// ---------------------------------------------------------------------------
function renderAdmin() {
  const bins = appData.zones.flatMap(z => z.bins);
  document.getElementById('adm-bin-id').innerHTML = bins.map(b =>
    `<option value="${b.id}">${b.id} (${b.configured ? `${b.max_weight_kg}kg / ${b.max_volume_m3}m³` : 'CHƯA KHAI BÁO'})</option>`
  ).join('');

  document.getElementById('usr-role').innerHTML = Object.entries(appData.role_labels).map(([k, v]) =>
    `<option value="${k}">${v}</option>`
  ).join('');

  document.getElementById('users-tbody').innerHTML = appData.users.map(u => `
    <tr>
      <td>${u.id}</td>
      <td><strong>${u.username}</strong></td>
      <td>${u.full_name}</td>
      <td><span class="badge badge-primary">${u.role_label}</span></td>
      <td>${u.active_sessions}</td>
      <td><span class="badge ${u.status === 'active' ? 'badge-success' : 'badge-danger'}">${u.status}</span></td>
      <td><button class="btn btn-sm ${u.status === 'active' ? 'btn-danger' : ''}" onclick="lockUser('${u.id}')">${u.status === 'active' ? 'Khóa & Đăng xuất' : 'Mở khóa'}</button></td>
    </tr>
  `).join('');
}

document.getElementById('bin-cap-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  await api('/api/admin/bin-capacity', {
    method: 'POST',
    body: JSON.stringify({
      bin_id: document.getElementById('adm-bin-id').value,
      max_weight_kg: document.getElementById('adm-bin-w').value,
      max_volume_m3: document.getElementById('adm-bin-v').value,
    }),
  });
  showToast('Đã cập nhật giới hạn sức chứa ô kệ (FR-MIS-07).');
  await fetchDashboard();
});

document.getElementById('bin-create-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const res = await api('/api/admin/bin-create', {
    method: 'POST',
    body: JSON.stringify({
      zone_id: document.getElementById('adm-new-z').value,
      row_num: document.getElementById('adm-new-r').value,
      level_num: document.getElementById('adm-new-l').value,
      col_num: document.getElementById('adm-new-c').value,
      max_weight_kg: 2500,
      max_volume_m3: 12,
    }),
  });
  showToast(`Đã tạo ô ${res.bin.id} và sinh mã QR ${res.bin.qr_code}.`);
  await fetchDashboard();
});

document.getElementById('temp-sim-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  await api('/api/mis/temp-sim', {
    method: 'POST',
    body: JSON.stringify({ zone_id: document.getElementById('sim-zone').value, temp_c: document.getElementById('sim-temp').value }),
  });
  showToast('Đã cập nhật nhiệt độ mô phỏng & đối chiếu ngưỡng chuẩn (FR-MIS-09).');
  await fetchDashboard();
});

document.getElementById('zone-range-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  await api('/api/admin/zone-temp', {
    method: 'POST',
    body: JSON.stringify({
      zone_id: document.getElementById('rng-zone').value,
      temp_min: document.getElementById('rng-min').value,
      temp_max: document.getElementById('rng-max').value,
    }),
  });
  showToast('Đã lưu dải nhiệt độ chuẩn cho khu vực (FR-MIS-08).');
  await fetchDashboard();
});

document.getElementById('user-create-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  await api('/api/admin/users', {
    method: 'POST',
    body: JSON.stringify({
      action: 'create',
      username: document.getElementById('usr-name').value,
      full_name: document.getElementById('usr-full').value,
      role: document.getElementById('usr-role').value,
    }),
  });
  showToast('Đã tạo tài khoản nhân sự & gán vai trò RBAC.');
  await fetchDashboard();
});

window.lockUser = async function(uid) {
  await api('/api/admin/users', { method: 'POST', body: JSON.stringify({ action: 'lock', user_id: uid, reason: 'Kiểm soát bảo mật Admin' }) });
  showToast('Đã cập nhật trạng thái khóa tài khoản & thu hồi phiên (FR-MIS-06).');
  await fetchDashboard();
};

// Filters & Refresh
document.getElementById('hm-zone-filter').addEventListener('change', renderHeatmap);
document.getElementById('hm-level-filter').addEventListener('change', renderHeatmap);
document.getElementById('refresh-btn').addEventListener('click', fetchDashboard);

// ---------------------------------------------------------------------------
// Profile Drawer
// ---------------------------------------------------------------------------
const ROLE_PERMS = {
  admin:      ['Toàn quyền hệ thống','Quản lý tài khoản & RBAC','Xuất báo cáo','Cấu hình kho','Nhập/Xuất/Tồn kho','Phân tích MIS'],
  manager:    ['Xem Dashboard & Heatmap','Nhập/Xuất/Tồn kho','Xuất báo cáo','Phân tích MIS','Phân quyền (trừ Admin)'],
  inbound:    ['Tiếp nhận ASN','Kiểm tra QC','Xác nhận Putaway','Xem tồn kho'],
  outbound:   ['Tạo đơn xuất','Picking theo FEFO','Đóng gói & Bàn giao','In tem vận chuyển'],
  accountant: ['Xem Tồn kho','Xuất báo cáo','Lập phiếu hủy hàng','Xem Audit Trail'],
  director:   ['Xem Dashboard toàn bộ','Xuất báo cáo','Phân tích MIS & Heatmap'],
  packer:     ['Đóng gói đơn hàng','In tem nhãn','Xác nhận bàn giao'],
  warehouse:  ['Kiểm kê luân phiên','Điều chuyển hàng hóa','Xem tồn kho'],
};

function getInitials(name) {
  return (name || '?').split(' ').map(w => w[0]).slice(-2).join('').toUpperCase();
}

window.openProfile = async function() {
  const res = await api('/api/profile');
  if (!res || res.error) return showToast('Không tải được thông tin tài khoản.', true);

  // Fill info panel
  document.getElementById('drawer-name').textContent = res.full_name;
  document.getElementById('drawer-role-badge').textContent = res.role_label;
  const initials = getInitials(res.full_name);
  document.getElementById('drawer-avatar').textContent = initials;
  document.getElementById('dp-username').textContent = res.username;
  document.getElementById('dp-fullname').textContent = res.full_name;
  document.getElementById('dp-email').textContent = res.email || '(chưa cập nhật)';
  document.getElementById('dp-role').textContent = res.role_label;
  document.getElementById('dp-status').innerHTML = res.is_locked
    ? '<span class="badge badge-danger">Đã khóa</span>'
    : '<span class="badge" style="background:var(--success);color:#fff">Hoạt động</span>';

  // Fill permissions
  const perms = ROLE_PERMS[res.role] || [];
  document.getElementById('dp-perms-list').innerHTML = perms.map(p =>
    `<li style="display:flex;align-items:center;gap:8px;padding:7px 10px;background:var(--surface-2);border-radius:8px;font-size:13px;">
      <span style="color:var(--success);font-size:16px;">✓</span> ${p}
    </li>`
  ).join('');

  // Fill edit form
  document.getElementById('edit-fullname').value = res.full_name;
  document.getElementById('edit-email').value = res.email || '';

  // Show/hide RBAC tab
  const isAdminOrMgr = ['admin','manager'].includes(res.role);
  document.getElementById('drawer-tab-rbac').style.display = isAdminOrMgr ? '' : 'none';

  // Fill RBAC user list if admin/manager
  if (isAdminOrMgr && appData) {
    const userSel = document.getElementById('rbac-user-select');
    const users = appData.users || [];
    userSel.innerHTML = users.map(u =>
      `<option value="${u.id}">${u.full_name} (${u.username}) — ${u.role_label}</option>`
    ).join('');
    renderRbacUsersList(users, res.role);
  }

  switchDrawerTab('info');
  document.getElementById('profile-drawer').style.display = 'block';
  document.getElementById('profile-backdrop').style.display = 'block';
};

window.closeProfile = function() {
  document.getElementById('profile-drawer').style.display = 'none';
  document.getElementById('profile-backdrop').style.display = 'none';
};

window.switchDrawerTab = function(tab) {
  document.querySelectorAll('.drawer-tab').forEach(t => t.classList.toggle('active', t.dataset.dtab === tab));
  ['info','perms','edit','rbac'].forEach(p => {
    const el = document.getElementById(`dpanel-${p}`);
    if (el) el.style.display = p === tab ? 'block' : 'none';
  });
};

function renderRbacUsersList(users, myRole) {
  document.getElementById('rbac-users-list').innerHTML = users.map(u => `
    <div style="display:flex;align-items:center;gap:10px;background:var(--surface-2);border-radius:10px;padding:10px;">
      <div style="width:36px;height:36px;border-radius:50%;background:var(--primary);display:flex;align-items:center;justify-content:center;font-weight:700;font-size:14px;color:#fff;flex-shrink:0;">${getInitials(u.full_name)}</div>
      <div style="flex:1;">
        <div style="font-weight:700;font-size:13px;">${u.full_name}</div>
        <div style="font-size:11px;color:var(--text-muted);">${u.username} · <span class="badge badge-primary" style="font-size:10px;">${u.role_label}</span></div>
      </div>
      ${u.is_locked ? '<span class="badge badge-danger" style="font-size:10px;">Khóa</span>' : ''}
    </div>
  `).join('');

  // Update rbac-role-select: hide admin option for non-admin
  const adminOpt = document.querySelector('#rbac-role-select option[value="admin"]');
  if (adminOpt) adminOpt.style.display = myRole === 'admin' ? '' : 'none';
}

// Update RBAC permission preview on role change
document.getElementById('rbac-role-select')?.addEventListener('change', function() {
  const perms = ROLE_PERMS[this.value] || [];
  document.getElementById('rbac-perm-preview').textContent = 'Quyền: ' + perms.join(' • ');
});

// Profile edit form
document.getElementById('profile-edit-form')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  const res = await api('/api/profile/update', {
    method: 'POST',
    body: JSON.stringify({
      full_name: document.getElementById('edit-fullname').value,
      email: document.getElementById('edit-email').value,
    }),
  });
  if (res.status === 'ok') {
    showToast(res.message);
    await fetchDashboard();
    openProfile();
  } else {
    showToast(res.message || 'Lỗi cập nhật.', true);
  }
});

// Change password form
document.getElementById('change-pw-form')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  const newPw = document.getElementById('new-pw').value;
  const cfmPw = document.getElementById('confirm-pw').value;
  if (newPw !== cfmPw) return showToast('Mật khẩu xác nhận không khớp.', true);
  const res = await api('/api/profile/change-password', {
    method: 'POST',
    body: JSON.stringify({ old_password: document.getElementById('old-pw').value, new_password: newPw }),
  });
  if (res.status === 'ok') {
    showToast(res.message);
    document.getElementById('change-pw-form').reset();
  } else {
    showToast(res.message || 'Đổi mật khẩu thất bại.', true);
  }
});

// Assign role form
document.getElementById('assign-role-form')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  const res = await api('/api/admin/assign-role', {
    method: 'POST',
    body: JSON.stringify({
      user_id: document.getElementById('rbac-user-select').value,
      role: document.getElementById('rbac-role-select').value,
    }),
  });
  if (res.status === 'ok') {
    showToast(res.message);
    await fetchDashboard();
    openProfile();
  } else {
    showToast(res.message || 'Phân quyền thất bại.', true);
  }
});

// Profile button click
document.getElementById('profile-btn')?.addEventListener('click', openProfile);

// Default ASN expiry date = today + 90 days
const asnExpEl = document.getElementById('asn-exp');
if (asnExpEl) {
  const d = new Date(Date.now() + 90 * 86400000);
  asnExpEl.value = d.toISOString().slice(0, 10);
}

// Init
loadDemoAccounts();
if (authToken) {
  document.getElementById('auth-overlay').style.display = 'none';
  document.getElementById('main-app').style.display = 'flex';
  startIdleCountdown();
  fetchDashboard().catch(() => {});
}
