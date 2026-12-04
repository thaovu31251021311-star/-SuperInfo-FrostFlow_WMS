// FrostFlow Mobile Staff App Logic
let mToken = localStorage.getItem('frostflow_token') || '';
let mData = null;
let isOffline = false;

function applyMobileTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme);
  localStorage.setItem('coldchain_theme', theme);
  document.getElementById('m-theme-toggle').textContent = theme === 'dark' ? 'Light' : 'Dark';
}
applyMobileTheme(localStorage.getItem('coldchain_theme') || 'light');
document.getElementById('m-theme-toggle').addEventListener('click', () => {
  applyMobileTheme(document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark');
});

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

function mToast(msg, isError = false) {
  const el = document.getElementById('m-toast');
  el.textContent = msg;
  el.className = `toast-banner show ${isError ? 'error' : 'ok'}`;
  if (isError) playErrorBeep();
  setTimeout(() => el.classList.remove('show'), 4500);
}

async function mApi(url, opts = {}) {
  const headers = opts.headers || {};
  if (mToken) headers['Authorization'] = `Bearer ${mToken}`;
  if (opts.body) headers['Content-Type'] = 'application/json';
  const res = await fetch(url, { ...opts, headers });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401) {
    mToken = '';
    localStorage.removeItem('frostflow_token');
    document.getElementById('m-app').style.display = 'none';
    document.getElementById('m-auth-overlay').style.display = 'flex';
    throw new Error(data.message || 'Unauthorized');
  }
  if (!res.ok) {
    mToast(data.message || 'Lỗi thao tác', true);
    throw new Error(data.message);
  }
  return data;
}

// Offline Toggle & Queue (NFR-MIS-09)
document.getElementById('m-offline-toggle').addEventListener('click', async () => {
  isOffline = !isOffline;
  document.getElementById('m-offline-toggle').textContent = isOffline ? 'Offline' : 'Online';
  document.getElementById('m-offline-banner').style.display = isOffline ? 'block' : 'none';
  if (!isOffline) await syncOfflineQueue();
  renderOfflineQueue();
});

function getOfflineQueue() {
  return JSON.parse(localStorage.getItem('frostflow_offline_queue') || '[]');
}

function renderOfflineQueue() {
  const q = getOfflineQueue();
  const box = document.getElementById('m-offline-queue-box');
  if (!q.length) { box.innerHTML = ''; return; }
  box.innerHTML = `
    <div class="alert-item warning">
      <div><strong>${q.length} lượt quét chờ đồng bộ (NFR-MIS-09)</strong></div>
      ${!isOffline ? `<button class="btn btn-primary btn-sm" onclick="syncOfflineQueue()">Đồng bộ ngay</button>` : ''}
    </div>
  `;
}

window.syncOfflineQueue = async function() {
  const q = getOfflineQueue();
  if (!q.length) return;
  let synced = 0;
  const remaining = [];
  for (const item of q) {
    try {
      await mApi('/api/asn/match', { method: 'POST', body: JSON.stringify(item) });
      synced++;
    } catch (err) {
      remaining.push({ ...item, error_reason: err?.message || 'Lỗi đồng bộ' });
    }
  }
  if (remaining.length) {
    localStorage.setItem('frostflow_offline_queue', JSON.stringify(remaining));
    mToast(`Đã đồng bộ ${synced} bản ghi, còn ${remaining.length} bản ghi lỗi được giữ lại!`, true);
  } else {
    localStorage.removeItem('frostflow_offline_queue');
    mToast(`Đã đồng bộ ${synced} bản ghi quét nhận hàng ngoại tuyến!`);
  }
  renderOfflineQueue();
  await loadMobileData();
};

window.addEventListener('online', async () => {
  if (isOffline) {
    isOffline = false;
    document.getElementById('m-offline-toggle').textContent = 'Online';
    document.getElementById('m-offline-banner').style.display = 'none';
    await syncOfflineQueue();
  }
});

window.addEventListener('offline', () => {
  isOffline = true;
  document.getElementById('m-offline-toggle').textContent = 'Offline';
  document.getElementById('m-offline-banner').style.display = 'block';
  renderOfflineQueue();
});

// Bottom Nav
document.querySelectorAll('.mobile-nav-item').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.mobile-nav-item').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(`mtab-${btn.dataset.mtab}`).classList.add('active');
  });
});

// Login
async function loadMobileDemo() {
  const res = await fetch('/api/demo-accounts');
  const { accounts } = await res.json();
  document.getElementById('m-demo-pills').innerHTML = accounts.map(a =>
    `<button type="button" class="demo-pill" onclick="mQuickLogin('${a.username}')">${a.role_label}</button>`
  ).join('');
}

window.mQuickLogin = async function(u) {
  document.getElementById('m-user').value = u;
  await mDoLogin(u, '123456');
};

async function mDoLogin(username, password) {
  const res = await fetch('/api/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  const data = await res.json();
  if (!res.ok) return mToast(data.message, true);
  mToken = data.token;
  localStorage.setItem('frostflow_token', mToken);
  document.getElementById('m-auth-overlay').style.display = 'none';
  document.getElementById('m-app').style.display = 'flex';
  await loadMobileData();
}

document.getElementById('m-login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  await mDoLogin(document.getElementById('m-user').value, document.getElementById('m-pass').value);
});

async function loadMobileData() {
  mData = await mApi('/api/dashboard');
  renderMobile();
}

function renderMobile() {
  document.getElementById('m-role-info').textContent = `${mData.user.full_name} (${mData.user.role_label})`;
  const kpi = mData.kpi;
  document.getElementById('m-kpi-grid').innerHTML = `
    <div class="card" style="padding: 12px;"><div class="kpi-label">Lấp đầy</div><div class="kpi-val" style="font-size: 21px;">${kpi.fill_rate_pct}%</div></div>
    <div class="card" style="padding: 12px;"><div class="kpi-label">Cảnh báo</div><div class="kpi-val" style="font-size: 21px; color: var(--danger);">${kpi.active_alerts}</div></div>
  `;

  document.getElementById('m-zone-summary').innerHTML = mData.zones.map(z => `
    <div class="suggestion-card" style="margin-top: 0;">
      <div><strong>${z.name}</strong><div style="font-size: 12px; color: var(--text-muted);">Nhiệt: ${z.current_temp}°C</div></div>
      <span class="badge ${z.fill_pct >= 80 ? 'badge-danger' : 'badge-primary'}">${z.fill_pct}%</span>
    </div>
  `).join('');

  const pendingTrf = mData.transfers.filter(t => t.status === 'pending');
  document.getElementById('m-transfer-list').innerHTML = pendingTrf.length
    ? pendingTrf.map(t => `
        <div class="suggestion-card">
          <div><strong>${t.lot_code}</strong>: ${t.from_bin} &rarr; ${t.to_bin}</div>
          <button class="btn btn-primary btn-touch" onclick="mCompleteTrf('${t.id}','${t.from_bin}','${t.to_bin}')">Xác nhận chuyển</button>
        </div>
      `).join('')
    : '<p style="font-size:12px;color:var(--text-muted);">Không có lệnh luân chuyển chờ.</p>';

  // QC List
  const waitQc = mData.asns.filter(a => ['matched_wait_qc', 'discrepancy_wait_qc'].includes(a.status));
  document.getElementById('m-qc-list').innerHTML = waitQc.length
    ? waitQc.map(a => `
        <div class="suggestion-card" style="margin-top:0;">
          <div><strong>${a.lot_code}</strong> (${a.sku_code})<div style="font-size:12px;color:var(--text-muted);">Chuẩn: ${a.req_temp_min}~${a.req_temp_max}°C</div></div>
          <button class="btn btn-primary btn-touch" onclick="mDoQc('${a.id}', ${a.req_temp_min + 1})">Đo QC</button>
        </div>
      `).join('')
    : '<p style="font-size:12px;color:var(--text-muted);">Không có lô chờ QC.</p>';

  // Putaway List
  const waitPut = mData.asns.filter(a => a.status === 'qc_passed');
  document.getElementById('m-putaway-list').innerHTML = waitPut.length
    ? waitPut.map(a => `
        <div class="suggestion-card" style="margin-top:0;">
          <div><strong>${a.lot_code}</strong> (${a.sku_code} • ${a.received_weight_kg || a.expected_weight_kg}kg)</div>
          <button class="btn btn-primary btn-touch" onclick="mSuggestAndPut('${a.id}')">Gợi ý &amp; Cất kệ</button>
        </div>
      `).join('')
    : '<p style="font-size:12px;color:var(--text-muted);">Không có lô Đạt QC chờ cất.</p>';

  // Picking FEFO List (>=48px touch)
  const pickOrders = mData.orders.filter(o => o.status === 'fefo_assigned');
  document.getElementById('m-pick-list').innerHTML = pickOrders.length
    ? pickOrders.map(o => {
        const nx = o.assigned_lots.find(x => !x.picked);
        if (!nx) return '';
        return `
          <div class="suggestion-card" style="margin-top:0;">
            <div>
              <strong>${o.order_code}</strong> — Ô <strong>${nx.bin_id}</strong> (Tầng ${nx.level_num})
              <div style="font-size:12px;color:var(--text-muted);">Lô FEFO: <strong>${nx.lot_code}</strong> (${nx.take_kg}kg)</div>
            </div>
            <button class="btn btn-primary btn-touch" onclick="mPick('${o.id}', '${nx.lot_code}')">Quét Lấy</button>
          </div>
        `;
      }).join('')
    : '<p style="font-size:12px;color:var(--text-muted);">Không có đơn chờ lấy hàng.</p>';

  // Cycle Count
  const ccPending = mData.cycle_counts.filter(c => c.status === 'pending');
  document.getElementById('m-cycle-list').innerHTML = ccPending.length
    ? ccPending.map(c => `
        <div class="suggestion-card" style="margin-top:0;">
          <div><strong>${c.bin_id}</strong> • ${c.lot_code} (Nhóm ${c.abc_class})</div>
          <button class="btn btn-touch" onclick="mCycle('${c.id}','${c.bin_id}')">Nhập SL đếm</button>
        </div>
      `).join('')
    : '<p style="font-size:12px;color:var(--text-muted);">Đã hoàn tất kiểm kê ca này.</p>';

  document.getElementById('m-alerts-list').innerHTML = mData.alerts.filter(a => !a.acknowledged).map(a => `
    <div class="alert-item ${a.severity}"><div><strong>${a.title}</strong><div style="font-size:12px;">${a.message}</div></div></div>
  `).join('');

  renderOfflineQueue();
}

// Actions
document.getElementById('m-match-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const payload = {
    asn_ref: document.getElementById('m-match-ref').value,
    actual_weight: Number(document.getElementById('m-match-w').value),
  };
  if (isOffline) {
    const q = getOfflineQueue();
    q.push(payload);
    localStorage.setItem('frostflow_offline_queue', JSON.stringify(q));
    mToast('Đang Offline: Đã lưu tạm lượt quét nhận hàng vào máy!');
    renderOfflineQueue();
    return;
  }
  await mApi('/api/asn/match', { method: 'POST', body: JSON.stringify(payload) });
  mToast('Đối chiếu ASN thành công!');
  await loadMobileData();
});

window.mDoQc = async function(asnId, defTemp) {
  const val = prompt('Nhập nhiệt độ lõi đo được (°C):', defTemp);
  if (val === null) return;
  await mApi('/api/asn/qc', { method: 'POST', body: JSON.stringify({ asn_id: asnId, core_temp: Number(val), packaging_ok: true }) });
  mToast('Đã ghi nhận kết quả QC.');
  await loadMobileData();
};

window.mSuggestAndPut = async function(asnId) {
  if (isOffline) return mToast('Thao tác gợi ý & giữ chỗ thời gian thực không hỗ trợ ngoại tuyến (NFR-MIS-09)!', true);
  const res = await mApi('/api/putaway/suggest', { method: 'POST', body: JSON.stringify({ asn_id: asnId, reserve: true }) });
  if (res.status !== 'ok') return mToast('Không còn vị trí phù hợp (FR-IN-13)!', true);
  const top = res.suggestions[0].bin_id;
  const scanned = prompt(`Gợi ý tốt nhất: ${top} (Đã giữ chỗ 20p). Nhập/Quét mã QR ô kệ để xác nhận:`, '');
  if (!scanned) return;
  await mApi('/api/putaway/confirm', { method: 'POST', body: JSON.stringify({ asn_id: asnId, scanned_bin: scanned }) });
  mToast(`Đã cất hàng vào ô ${scanned}!`);
  await loadMobileData();
};

window.mPick = async function(orderId, expectedLot) {
  const scanned = prompt(`Quét mã vạch lô FEFO (Kỳ vọng: ${expectedLot}):`, '');
  if (!scanned) return;
  await mApi('/api/order/pick', { method: 'POST', body: JSON.stringify({ order_id: orderId, scanned_lot: scanned }) });
  mToast('Đã lấy đúng lô FEFO!');
  await loadMobileData();
};

window.mCycle = async function(taskId, binId) {
  const w = prompt(`Kiểm đếm mù tại ô ${binId}. Nhập khối lượng thực tế (kg):`);
  if (!w) return;
  await mApi('/api/cycle/submit', { method: 'POST', body: JSON.stringify({ task_id: taskId, scanned_bin: binId, actual_weight: Number(w) }) });
  mToast('Đã gửi kết quả kiểm kê!');
  await loadMobileData();
};

window.mCompleteTrf = async function(tid, fBin, tBin) {
  await mApi('/api/transfer/complete', { method: 'POST', body: JSON.stringify({ transfer_id: tid, scan_from: fBin, scan_to: tBin }) });
  mToast('Hoàn tất luân chuyển!');
  await loadMobileData();
};

loadMobileDemo();
if (mToken) {
  document.getElementById('m-auth-overlay').style.display = 'none';
  document.getElementById('m-app').style.display = 'flex';
  loadMobileData().catch(() => {});
}
