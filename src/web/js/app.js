/**
 * AC_FS32 Monitor Dashboard — Main Application
 * Pure JS SPA: WebSocket real-time + REST API
 */

'use strict';

// ===================== API Client =====================

class ApiClient {
  constructor(baseUrl = '') {
    this.base = baseUrl;
  }

  async get(path) {
    const resp = await fetch(`${this.base}${path}`);
    if (!resp.ok) throw new Error(`GET ${path}: ${resp.status}`);
    return resp.json();
  }

  async post(path, body = {}) {
    const resp = await fetch(`${this.base}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    return resp.json();
  }
}

// ===================== WebSocket Manager =====================

class WSManager {
  constructor(url) {
    this.url = url;
    this.ws = null;
    this.handlers = {};
    this.reconnectDelay = 1000;
    this.maxReconnectDelay = 30000;
    this.autoReconnect = true;
    this._reconnectTimer = null;
  }

  on(type, fn) {
    if (!this.handlers[type]) this.handlers[type] = [];
    this.handlers[type].push(fn);
  }

  emit(type, data) {
    (this.handlers[type] || []).forEach(fn => fn(data));
  }

  connect() {
    if (this.ws && this.ws.readyState <= 1) return;
    this.emit('status', 'connecting');

    try {
      this.ws = new WebSocket(this.url);
    } catch (e) {
      this.emit('status', 'disconnected');
      this._scheduleReconnect();
      return;
    }

    this.ws.onopen = () => {
      this.reconnectDelay = 1000;
      this.emit('status', 'connected');
    };

    this.ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data);
        this.emit('message', msg);
        if (msg.type) this.emit(msg.type, msg);
      } catch { /* ignore non-JSON */ }
    };

    this.ws.onclose = () => {
      this.emit('status', 'disconnected');
      if (this.autoReconnect) this._scheduleReconnect();
    };

    this.ws.onerror = () => { /* onclose will fire */ };
  }

  send(data) {
    if (this.ws && this.ws.readyState === 1) {
      this.ws.send(JSON.stringify(data));
    }
  }

  disconnect() {
    this.autoReconnect = false;
    clearTimeout(this._reconnectTimer);
    if (this.ws) this.ws.close();
  }

  _scheduleReconnect() {
    clearTimeout(this._reconnectTimer);
    this._reconnectTimer = setTimeout(() => {
      this.reconnectDelay = Math.min(this.reconnectDelay * 1.5, this.maxReconnectDelay);
      this.connect();
    }, this.reconnectDelay);
  }
}

// ===================== Helpers =====================

function $(sel) { return document.querySelector(sel); }
function $$(sel) { return document.querySelectorAll(sel); }

function formatTime(ts) {
  const d = new Date(ts * 1000);
  return d.toLocaleTimeString('zh-CN', { hour12: false });
}

function formatUptime(seconds) {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  if (h > 0) return `${h}h${m}m`;
  if (m > 0) return `${m}m${s}s`;
  return `${s}s`;
}

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

function truncate(str, max = 80) {
  if (!str) return '';
  str = String(str);
  return str.length > max ? str.slice(0, max) + '…' : str;
}

function jsonPreview(obj, maxLen = 120) {
  try {
    const s = JSON.stringify(obj);
    return truncate(s, maxLen);
  } catch { return String(obj); }
}

// ===================== Main Application =====================

const App = {
  api: new ApiClient(''),
  ws: null,
  activeTab: 'dashboard',
  eventStream: [],
  maxStreamEvents: 500,
  eventTypes: [],
  _eventRateCounter: 0,
  _eventRateValue: 0,
  _wsEventsCount: 0,
  // Event filter & aggregation
  _hiddenEventTypes: new Set(),
  _aggregateMode: false,
  _lastAggregateEl: null,
  _lastAggregateType: null,
  _lastAggregateCount: 0,
  _knownEventTypes: {},  // type → count
  _eventAliases: {},     // type → chinese name
  _gamepad: null,
  _gpLogEntries: [],

  // --- Init ---
  init() {
    this._setupNav();
    this._setupSidebar();
    this._setupSearch();
    this._connectWS();
    this._startRateCounter();

    // Initial data fetch
    this.refreshModules();
    this.refreshWorkflows();
    this.refreshConfigs();
    this.refreshModels();
    this.refreshHAL();
    this.refreshRuntime();
    this._loadEventTypes();
    this._loadEventAliases();
    this._initGamepad();
    this._initSimulation();
    this.refreshVolume();
    this.refreshTeleopConfig();
  },

  // --- Navigation ---
  _setupNav() {
    $$('.nav-item').forEach(item => {
      item.addEventListener('click', () => {
        const tab = item.dataset.tab;
        this._switchTab(tab);
      });
    });
  },

  _switchTab(tab) {
    this.activeTab = tab;
    $$('.nav-item').forEach(n => n.classList.toggle('active', n.dataset.tab === tab));
    $$('.tab-panel').forEach(p => p.classList.toggle('active', p.id === `tab-${tab}`));

    const titles = {
      dashboard: '仪表盘', modules: '子模块', events: '事件流', runtime: '运行时',
      states: '状态', hal: '硬件', workflows: '工作流', gamepad: '手柄',
      simulation: '仿真', debug: '调试'
    };
    $('#page-title').textContent = titles[tab] || tab;

    // Simulation lifecycle
    if (tab === 'simulation') {
      if (this._simulation) {
        this._simulation.resize();
        this._simulation.start();
      }
    } else {
      if (this._simulation) this._simulation.stop();
    }
    if (tab === 'runtime') {
      this.refreshRuntime();
    }
    this._prevTab = tab;
  },

  _setupSidebar() {
    $('#sidebar-toggle').addEventListener('click', () => {
      const sb = $('#sidebar');
      if (window.innerWidth <= 768) {
        sb.classList.toggle('open');
      } else {
        sb.classList.toggle('collapsed');
      }
    });
  },

  // --- Search ---
  _setupSearch() {
    $('#module-search').addEventListener('input', (e) => this._filterTable('modules-tbody', e.target.value));
    $('#event-search').addEventListener('input', (e) => this._filterEvents(e.target.value));
    $('#state-search').addEventListener('input', (e) => this._filterTable('states-tbody', e.target.value));
  },

  _filterTable(tbodyId, query) {
    const q = query.toLowerCase();
    $$(`#${tbodyId} tr`).forEach(row => {
      row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
  },

  _filterEvents(query) {
    const q = query.toLowerCase();
    $$('#event-stream .event-item').forEach(item => {
      item.style.display = item.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
  },

  // --- WebSocket ---
  _connectWS() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    this.ws = new WSManager(`${proto}://${location.host}/ws`);

    this.ws.on('status', (status) => {
      const dot = $('#ws-status .ws-dot');
      const label = $('#ws-status span:last-child');
      dot.className = `ws-dot ${status}`;
      const labels = { connected: '已连接', connecting: '连接中...', disconnected: '已断开' };
      label.textContent = labels[status] || status;
    });

    this.ws.on('system_data', (msg) => this._onSystemData(msg));
    this.ws.on('event', (msg) => this._onEvent(msg));
    this.ws.on('ping', () => this.ws.send({ command: 'pong' }));
    this.ws.on('volume_changed', (msg) => this._updateVolumeUI(msg));
    this.ws.on('teleop_config_changed', () => this.refreshTeleopConfig());

    this.ws.connect();
  },

  // --- System Data (periodic WS push) ---
  _onSystemData(data) {
    this._updateDashboardMetrics(data);
    this._updateDashboardModules(data);
    this._updateStreams(data.streams || {});
    this._updateDataBuffer(data.databuffer || {});

    if (this._gamepad) {
      this._gamepad.setPlatform(this._getEffectivePlatformKey(data.states || {}));
    }

    // Auto-refresh states if on states tab
    if (this.activeTab === 'states') {
      this._renderStates(data.states || {});
    }
  },

  _updateDashboardMetrics(data) {
    const perf = data.performance || {};
    const states = data.states || {};

    // Performance
    $('#m-cpu').textContent = perf.cpu_percent != null ? `${perf.cpu_percent}%` : '--%';
    $('#m-mem').textContent = perf.memory_percent != null ? `内存: ${perf.memory_percent}%` : '内存: --%';

    // Uptime
    if (perf.uptime_seconds != null) {
      $('#uptime-badge').textContent = `运行: ${formatUptime(perf.uptime_seconds)}`;
    }

    // Platform
    const platformMap = { 0: '测试', 1: '小车' };
    // Platform — check both key formats
    const ptype = states['system.effective_platform'] ?? states['system.platform'] ?? states['system.platform.type'];
    if (ptype != null) {
      $('#platform-badge').textContent = `平台: ${platformMap[ptype] || ptype}`;
    }

    // Event rate
    $('#dash-event-rate').textContent = `${this._eventRateValue} /s`;
    $('#event-count-badge').textContent = `事件: ${this._wsEventsCount}`;
  },

  _getEffectivePlatformKey(states = {}) {
    const ptype = states['system.effective_platform'] ?? states['system.platform'] ?? 1;
    return ptype === 0 ? 'test' : 'car';
  },

  _updateDashboardModules(data) {
    const states = data.states || {};
    const subStatus = states['internal.submodules_status'];
    const el = $('#dash-modules-list');
    if (!subStatus || typeof subStatus !== 'object') return;

    let html = '';
    const sorted = Object.entries(subStatus).sort(([,a],[,b]) => {
      const order = { running: 0, initialized: 1, stopped: 2, error: 3 };
      return (order[a] ?? 9) - (order[b] ?? 9);
    });
    for (const [name, status] of sorted) {
      const badgeClass = status === 'running' ? 'success' : (status === 'error' ? 'danger' : '');
      html += `<div style="display:flex;justify-content:space-between;align-items:center;padding:4px 0;font-size:12px">
        <span style="font-family:var(--font-mono)">${escapeHtml(name)}</span>
        <span class="badge ${badgeClass}">${escapeHtml(status)}</span>
      </div>`;
    }
    el.innerHTML = html;
  },

  _updateStreams(streams) {
    const el = $('#dash-streams');
    if (!streams || Object.keys(streams).length === 0) {
      el.innerHTML = '<div class="empty-state">无活跃通道</div>';
      return;
    }
    let html = '';
    for (const [name, stats] of Object.entries(streams)) {
      const subs = stats.subscriber_count || stats.subscribers || 0;
      const total = stats.total_published || stats.put_count || 0;
      html += `<div class="stat-row">
        <span class="stat-label" title="${escapeHtml(name)}">${escapeHtml(name)}</span>
        <span class="badge">${subs} 订阅</span>
        <span class="stat-value">${total}</span>
      </div>`;
    }
    el.innerHTML = html;
  },

  _updateDataBuffer(buf) {
    const el = $('#dash-databuffer');
    if (!buf || buf.total_count === 0) {
      el.innerHTML = '<div class="empty-state">缓冲区空</div>';
      return;
    }
    el.innerHTML = `<div class="stat-row"><span class="stat-label">总计条目</span><span class="stat-value">${buf.total_count}</span></div>`;
    (buf.items || []).forEach(item => {
      el.innerHTML += `<div class="stat-row"><span class="stat-label mono">${escapeHtml(item.id)}</span><span class="badge">${item.status}</span></div>`;
    });
  },

  // --- Live Events ---
  _onEvent(msg) {
    const evt = msg.data || msg;
    this._wsEventsCount++;
    this._eventRateCounter++;

    // Track known types for filter panel
    const evtType = evt.type || 'unknown';
    this._knownEventTypes[evtType] = (this._knownEventTypes[evtType] || 0) + 1;

    this.eventStream.push(evt);
    if (this.eventStream.length > this.maxStreamEvents) {
      this.eventStream.splice(0, this.eventStream.length - this.maxStreamEvents);
    }

    // Check if this type is hidden
    const isHidden = this._hiddenEventTypes.has(evtType);

    // Update dashboard mini-list (skip hidden)
    if (!isHidden) {
      this._appendDashEvent(evt);
    }

    // Update events tab if active
    if (this.activeTab === 'events') {
      this._appendStreamEvent(evt, isHidden);
    }
  },

  _appendDashEvent(evt) {
    const el = $('#dash-events-list');
    if (el.querySelector('.empty-state')) el.innerHTML = '';

    const alias = this._eventAliases[evt.type] || '';
    const typeLabel = alias ? `${evt.type} (${alias})` : evt.type;
    const item = document.createElement('div');
    item.className = 'event-item new';
    item.innerHTML = `<span class="event-time">${formatTime(evt.timestamp)}</span>
      <span class="event-type">${escapeHtml(typeLabel)}</span>
      <span class="event-source">${escapeHtml(evt.source || '')}</span>`;
    el.appendChild(item);

    // Keep last 20
    while (el.children.length > 20) el.removeChild(el.firstChild);
    el.scrollTop = el.scrollHeight;
  },

  _appendStreamEvent(evt, isHidden) {
    const el = $('#event-stream');
    if (el.querySelector('.empty-state')) el.innerHTML = '';

    const evtType = evt.type || 'unknown';

    // Aggregate mode: merge consecutive same-type events
    if (this._aggregateMode && !isHidden && this._lastAggregateType === evtType && this._lastAggregateEl) {
      this._lastAggregateCount++;
      let badge = this._lastAggregateEl.querySelector('.event-aggregate-count');
      if (!badge) {
        badge = document.createElement('span');
        badge.className = 'event-aggregate-count';
        this._lastAggregateEl.appendChild(badge);
        this._lastAggregateEl.classList.add('aggregated');
      }
      badge.textContent = `×${this._lastAggregateCount}`;
      // Update timestamp to latest
      const ts = this._lastAggregateEl.querySelector('.event-time');
      if (ts) ts.textContent = formatTime(evt.timestamp);
      if ($('#event-autoscroll').checked) el.scrollTop = el.scrollHeight;
      return;
    }

    const category = this._inferCategory(evtType);
    const detail = this._eventDetail(evt);
    const item = document.createElement('div');
    item.className = 'event-item new';
    item.dataset.category = category;
    item.dataset.eventType = evtType;

    if (isHidden) {
      item.classList.add('filtered-out');
    }

    item.innerHTML = `<span class="event-time">${formatTime(evt.timestamp)}</span>
      <span class="event-type">${escapeHtml(evtType)}</span>
      <span class="event-alias">${escapeHtml(this._eventAliases[evtType] || '')}</span>
      <span class="event-source">${escapeHtml(evt.source || '')}</span>
      <span class="event-detail" title="${escapeHtml(detail)}">${escapeHtml(detail)}</span>`;
    el.appendChild(item);

    // Track for aggregate mode
    if (!isHidden) {
      this._lastAggregateType = evtType;
      this._lastAggregateEl = item;
      this._lastAggregateCount = 1;
    }

    // Limit
    while (el.children.length > this.maxStreamEvents) {
      const removed = el.firstChild;
      if (removed === this._lastAggregateEl) {
        this._lastAggregateEl = null;
        this._lastAggregateType = null;
      }
      el.removeChild(removed);
    }

    // Auto-scroll
    if ($('#event-autoscroll').checked) {
      el.scrollTop = el.scrollHeight;
    }

    // Count (visible only)
    const visible = el.querySelectorAll('.event-item:not(.filtered-out)').length;
    $('#event-stream-count').textContent = visible;
  },

  _inferCategory(typeName) {
    if (!typeName) return '';
    const t = typeName.toLowerCase();
    if (t.includes('error') || t.includes('fatal')) return 'error';
    if (t.includes('start') || t.includes('stop') || t.includes('shutdown') || t.includes('init')) return 'lifecycle';
    if (t.includes('motor') || t.includes('chassis') || t.includes('servo') || t.includes('hal')) return 'hardware';
    if (t.includes('voice') || t.includes('wakeup') || t.includes('tts') || t.includes('asr') || t.includes('whisper')) return 'ai';
    return '';
  },

  _eventDetail(evt) {
    const skip = new Set(['timestamp', 'type', 'source', 'event_id', 'handlers']);
    const parts = [];
    for (const [k, v] of Object.entries(evt)) {
      if (skip.has(k)) continue;
      parts.push(`${k}=${typeof v === 'object' ? JSON.stringify(v) : v}`);
    }
    return parts.join(' ');
  },

  _startRateCounter() {
    setInterval(() => {
      this._eventRateValue = this._eventRateCounter;
      this._eventRateCounter = 0;
    }, 1000);
  },

  // --- Modules ---
  async refreshModules() {
    try {
      const data = await this.api.get('/api/modules');
      const modules = data.modules || {};
      this._moduleAliases = data.module_aliases || {};
      const tbody = $('#modules-tbody');
      let running = 0, total = 0;

      const rows = [];
      for (const [name, info] of Object.entries(modules).sort(([a], [b]) => a.localeCompare(b))) {
        total++;
        if (info.running) running++;
        const statusBadge = info.running
          ? '<span class="badge success">运行中</span>'
          : (info.enabled ? '<span class="badge warning">已停止</span>' : '<span class="badge">已禁用</span>');
        const autoStart = info.auto_start ? '✅' : '—';
        const alias = info.alias || '';
        const displayName = alias ? `${alias} <span class="text-muted" style="font-size:11px">${escapeHtml(name)}</span>` : escapeHtml(name);
        const events = (info.events_subscribed || []).map(e => {
          const ea = this._eventAliases[e];
          return `<span class="badge" style="margin:1px" title="${escapeHtml(e)}">${escapeHtml(ea || e)}</span>`;
        }).join('');

        rows.push(`<tr>
          <td>${displayName}</td>
          <td>${escapeHtml(info.class || '')}</td>
          <td>${statusBadge}</td>
          <td style="text-align:center">${autoStart}</td>
          <td>${events || '<span class="text-muted">—</span>'}</td>
          <td>
            ${info.running
              ? `<button class="btn btn-sm btn-danger" onclick="App.moduleAction('stop','${name}')">停止</button>`
              : `<button class="btn btn-sm btn-success" onclick="App.moduleAction('start','${name}')">启动</button>`}
            <button class="btn btn-sm" onclick="App.moduleAction('reload','${name}')">重载</button>
          </td>
        </tr>`);
      }
      tbody.innerHTML = rows.join('');

      // Update dashboard counters
      $('#m-modules-running').textContent = running;
      $('#m-modules-total').textContent = `/ ${total} 总计`;
    } catch (e) {
      this.toast(`模块加载失败: ${e.message}`, 'error');
    }
  },

  async moduleAction(action, name) {
    try {
      const alias = (this._moduleAliases && this._moduleAliases[name]) || name;
      const result = await this.api.post(`/api/module/${action}/${name}`);
      if (result.error) {
        this.toast(`${action} ${alias}: ${result.error}`, 'error');
      } else {
        this.toast(`${action} ${alias}: 成功`, 'success');
        setTimeout(() => this.refreshModules(), 500);
      }
    } catch (e) {
      this.toast(`操作失败: ${e.message}`, 'error');
    }
  },

  // --- States ---
  async refreshStates() {
    try {
      const data = await this.api.get('/api/states');
      this._renderStates(data);
    } catch (e) {
      this.toast(`状态加载失败: ${e.message}`, 'error');
    }
  },

  _renderStates(states) {
    const tbody = $('#states-tbody');
    const query = ($('#state-search') || {}).value || '';
    const q = query.toLowerCase();

    const rows = [];
    for (const [key, value] of Object.entries(states).sort(([a], [b]) => a.localeCompare(b))) {
      if (q && !key.toLowerCase().includes(q) && !String(value).toLowerCase().includes(q)) continue;
      const typeStr = Array.isArray(value) ? 'array' : typeof value;
      const displayVal = typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value);
      const shortVal = truncate(displayVal, 100);
      rows.push(`<tr>
        <td class="mono">${escapeHtml(key)}</td>
        <td class="mono" title="${escapeHtml(displayVal)}">${escapeHtml(shortVal)}</td>
        <td><span class="badge">${typeStr}</span></td>
      </tr>`);
    }
    tbody.innerHTML = rows.length ? rows.join('') : '<tr><td colspan="3" class="empty-state">无状态数据</td></tr>';
  },

  // --- HAL ---
  async refreshHAL() {
    try {
      const data = await this.api.get('/api/hal');
      const devices = data.devices || {};
      const container = $('#hal-devices');

      const icons = {
        camera: '📷', microphone: '🎤', speaker: '🔊',
        motor_driver: '⚙️', lidar: '📡'
      };
      const labels = {
        camera: '摄像头', microphone: '麦克风', speaker: '扬声器',
        motor_driver: '电机驱动', lidar: '激光雷达'
      };

      let online = 0, total = 0;
      let html = '';

      for (const [name, info] of Object.entries(devices)) {
        total++;
        const avail = info.available;
        if (avail) online++;

        const statusBadge = avail
          ? (info.running || info.connected ? '<span class="badge success">在线</span>' : '<span class="badge warning">就绪</span>')
          : '<span class="badge danger">不可用</span>';

        let props = '';
        for (const [k, v] of Object.entries(info)) {
          if (k === 'available') continue;
          props += `<li><span>${escapeHtml(k)}</span><span>${escapeHtml(String(v))}</span></li>`;
        }

        html += `<div class="card hal-card">
          <div class="hal-card-header">
            <span class="device-icon">${icons[name] || '❓'}</span>
            <span class="device-name">${labels[name] || name}</span>
            ${statusBadge}
          </div>
          <ul class="hal-props">${props}</ul>
        </div>`;
      }
      container.innerHTML = html || '<div class="empty-state">无 HAL 设备信息</div>';

      $('#m-hal-online').textContent = online;
      $('#m-hal-total').textContent = `/ ${total} 总计`;

      this.refreshAudioDevices();
    } catch (e) {
      this.toast(`HAL 加载失败: ${e.message}`, 'error');
    }
  },

  async refreshAudioDevices() {
    try {
      const data = await this.api.get('/api/audio/devices');
      if (data.error) {
        $('#audio-device-selector').style.display = 'none';
        return;
      }
      $('#audio-device-selector').style.display = '';

      // Populate input device dropdown
      const inputSelect = $('#audio-input-select');
      const currentInputId = data.current_input ? data.current_input.id : null;
      inputSelect.innerHTML = data.input_devices.map(d =>
        `<option value="${d.id}" ${d.id === currentInputId ? 'selected' : ''}>${escapeHtml(d.name)} (${d.rate}Hz, ${d.channels}ch)</option>`
      ).join('') || '<option value="">无可用设备</option>';

      // Input info
      const inputInfo = $('#audio-input-info');
      if (data.current_input) {
        inputInfo.textContent = `当前: ID ${data.current_input.id}, ${data.current_input.sample_rate}Hz`;
      } else {
        inputInfo.textContent = '未初始化';
      }

      // Populate output device dropdown
      const outputSelect = $('#audio-output-select');
      const currentOutputId = data.current_output ? data.current_output.id : null;
      outputSelect.innerHTML = data.output_devices.map(d =>
        `<option value="${d.id}" ${d.id === currentOutputId ? 'selected' : ''}>${escapeHtml(d.name)} (${d.rate}Hz, ${d.channels}ch)</option>`
      ).join('') || '<option value="">无可用设备</option>';

      // Output info
      const outputInfo = $('#audio-output-info');
      if (data.current_output) {
        const co = data.current_output;
        let info = `当前: ID ${co.id}, ${co.sample_rate}Hz`;
        if (co.requested_sample_rate && co.requested_sample_rate !== co.sample_rate) {
          info += ` (请求 ${co.requested_sample_rate}Hz, 自动重采样)`;
        }
        outputInfo.textContent = info;
      } else {
        outputInfo.textContent = '未初始化';
      }
    } catch (e) {
      console.warn('Audio devices load failed:', e);
    }
  },

  async changeAudioDevice(type, deviceId) {
    if (!deviceId && deviceId !== 0) return;
    try {
      const id = parseInt(deviceId);
      const result = await this.api.post('/api/audio/device', { type, device_id: id });
      if (result.error) {
        this.toast(`设备切换失败: ${result.error}`, 'error');
      } else if (result.warning) {
        this.toast(`⚠️ ${result.warning}`, 'warning');
      } else {
        this.toast(`✅ ${type === 'input' ? '输入' : '输出'}设备已切换`, 'success');
      }
      // Refresh to show new state
      setTimeout(() => this.refreshAudioDevices(), 500);
    } catch (e) {
      this.toast(`设备切换失败: ${e.message}`, 'error');
    }
  },

  // --- Runtime: event runtime + telemetry + registry ---
  async refreshRuntime() {
    try {
      const [diag, telemetry, caps, registry, trace] = await Promise.all([
        this.api.get('/api/event_runtime/diagnostics'),
        this.api.get('/api/telemetry/summary'),
        this.api.get('/api/capabilities'),
        this.api.get('/api/action_registry'),
        this.api.get('/api/task_trace?limit=80'),
      ]);
      this._renderRuntimeDiagnostics(diag);
      this._renderRuntimeTelemetry(telemetry);
      this._renderRuntimeCapabilities(caps);
      this._renderRuntimeActions(registry);
      this._renderRuntimeTaskTrace(trace);
    } catch (e) {
      this.toast(`运行时数据加载失败: ${e.message}`, 'error');
    }
  },

  _renderRuntimeDiagnostics(data = {}) {
    const el = $('#runtime-diagnostics');
    if (!el) return;

    const runtime = data.event_runtime || {};
    const handlers = data.handler_diagnostics || [];
    const slowHandlers = handlers.filter(h => (h.last_duration_ms || h.max_duration_ms || 0) >= 50);
    const activeCommands = runtime.active_commands || runtime.active || {};
    let html = `
      <div class="stat-row"><span class="stat-label">慢处理器</span><span class="stat-value">${slowHandlers.length}</span></div>
      <div class="stat-row"><span class="stat-label">活动命令域</span><span class="stat-value">${Object.keys(activeCommands).length}</span></div>
      <div class="stat-row"><span class="stat-label">trace</span><span class="stat-value">${escapeHtml(runtime.trace_path || runtime.trace_file || '--')}</span></div>
    `;

    if (slowHandlers.length) {
      html += '<hr style="border-color:var(--border);margin:8px 0">';
      slowHandlers.slice(0, 8).forEach(h => {
        const name = h.handler || h.name || h.handler_name || 'handler';
        const ms = h.last_duration_ms || h.max_duration_ms || 0;
        html += `<div class="runtime-row"><span class="mono">${escapeHtml(name)}</span><span class="badge warning">${Number(ms).toFixed(1)}ms</span></div>`;
      });
    }
    el.innerHTML = html;
  },

  _renderRuntimeTelemetry(data = {}) {
    const el = $('#runtime-telemetry');
    if (!el) return;

    const pose = data.pose || {};
    const battery = data.battery || {};
    const health = data.health || {};
    const lastAction = data.last_action || {};
    const lastControl = data.last_control || {};
    const sourceMode = data.source_mode || '--';
    const productionSource = sourceMode === 'real' ? '是' : '否';

    $('#rt-source-mode').textContent = sourceMode;
    $('#rt-production-source').textContent = `生产验收: ${productionSource}`;
    $('#rt-pose').textContent = pose.x != null && pose.y != null
      ? `${Number(pose.x).toFixed(2)}, ${Number(pose.y).toFixed(2)}`
      : '--';
    $('#rt-pose-source').textContent = `pose: ${pose.source || pose.pose_source || '--'}`;
    $('#rt-battery').textContent = battery.voltage_mv != null
      ? `${battery.voltage_mv} mV`
      : (battery.percent != null ? `${battery.percent}%` : '--');
    $('#rt-health').textContent = `health: ${health.state || health.status || '--'}`;

    el.innerHTML = `
      <div class="stat-row"><span class="stat-label">source_mode</span><span class="stat-value">${escapeHtml(sourceMode)}</span></div>
      <div class="stat-row"><span class="stat-label">camera</span><span class="stat-value">${escapeHtml(jsonPreview(data.camera || {}, 80))}</span></div>
      <div class="stat-row"><span class="stat-label">lidar</span><span class="stat-value">${escapeHtml(jsonPreview(data.lidar || {}, 80))}</span></div>
      <div class="stat-row"><span class="stat-label">map</span><span class="stat-value">${escapeHtml(jsonPreview(data.map || {}, 80))}</span></div>
      <div class="stat-row"><span class="stat-label">last_action</span><span class="stat-value">${escapeHtml(jsonPreview(lastAction, 80))}</span></div>
      <div class="stat-row"><span class="stat-label">last_control</span><span class="stat-value">${escapeHtml(jsonPreview(lastControl, 80))}</span></div>
    `;
  },

  _renderRuntimeCapabilities(data = {}) {
    const el = $('#runtime-capabilities');
    if (!el) return;

    const caps = data.capabilities || {};
    const entries = Object.entries(caps).sort(([a], [b]) => a.localeCompare(b));
    $('#rt-capability-count').textContent = `能力: ${entries.length}`;
    if (!entries.length) {
      el.innerHTML = data.error ? `<div class="empty-state">${escapeHtml(data.error)}</div>` : '<div class="empty-state">无能力数据</div>';
      return;
    }

    el.innerHTML = entries.slice(0, 80).map(([name, info]) => {
      const status = info.status || info.state || (info.available ? 'available' : 'unavailable');
      const badge = status === 'available' ? 'success' : (status === 'degraded' ? 'warning' : 'danger');
      const reason = info.reason || info.unsupported_reason || '';
      return `<div class="runtime-row">
        <span class="mono" title="${escapeHtml(name)}">${escapeHtml(name)}</span>
        <span class="badge ${badge}" title="${escapeHtml(reason)}">${escapeHtml(status)}</span>
      </div>`;
    }).join('');
  },

  _renderRuntimeActions(data = {}) {
    const el = $('#runtime-actions');
    if (!el) return;

    const rawActions = data.actions || {};
    const actions = Array.isArray(rawActions) ? rawActions : Object.values(rawActions);
    $('#rt-action-count').textContent = actions.length || 0;
    if (!actions.length) {
      el.innerHTML = data.error ? `<div class="empty-state">${escapeHtml(data.error)}</div>` : '<div class="empty-state">无动作目录数据</div>';
      return;
    }

    el.innerHTML = actions.slice(0, 80).map(action => {
      const status = action.status || action.availability || action.capability_status?.status || (action.available ? 'available' : 'unavailable');
      const badge = status === 'available' ? 'success' : (status === 'degraded' ? 'warning' : 'danger');
      const op = action.op || action.name || 'unknown';
      const risk = action.risk_level || action.risk || '--';
      return `<div class="runtime-row">
        <span class="mono" title="${escapeHtml(action.description || '')}">${escapeHtml(op)}</span>
        <span style="display:flex;gap:4px">
          <span class="badge">${escapeHtml(risk)}</span>
          <span class="badge ${badge}">${escapeHtml(status)}</span>
        </span>
      </div>`;
    }).join('');
  },

  _renderRuntimeTaskTrace(data = {}) {
    const el = $('#runtime-task-trace');
    if (!el) return;
    const items = data.items || [];
    if (!items.length) {
      el.innerHTML = '<div class="empty-state">暂无任务轨迹</div>';
      return;
    }
    el.innerHTML = items.slice(-30).reverse().map(item => {
      const status = item.status || item.reason || '--';
      const badge = ['succeeded', 'completed', 'REACHED', 'accepted'].includes(status) ? 'success'
        : (['failed', 'timeout', 'rejected', 'FAILED'].includes(status) ? 'danger' : 'warning');
      const title = item.op || item.summary || item.event_type;
      const sub = item.message || item.reason || item.step_id || item.plan_id || item.command_id || '';
      return `<div class="runtime-row" title="${escapeHtml(jsonPreview(item, 240))}">
        <span><span class="mono">${escapeHtml(item.event_type)}</span><br><small>${escapeHtml(title)} ${escapeHtml(sub)}</small></span>
        <span class="badge ${badge}">${escapeHtml(status)}</span>
      </div>`;
    }).join('');
  },

  // --- Workflows ---
  async refreshWorkflows() {
    try {
      const [wfData, runningData] = await Promise.all([
        this.api.get('/api/workflows'),
        this.api.get('/api/workflows/running'),
      ]);

      const list = $('#workflow-list');
      const workflows = wfData.workflows || [];
      if (workflows.length === 0) {
        list.innerHTML = '<div class="empty-state">无已注册工作流</div>';
      } else {
        list.innerHTML = workflows.map(wf => `
          <div class="workflow-item">
            <div>
              <div class="workflow-name">${escapeHtml(wf.name || wf.id || wf)}</div>
              <div class="workflow-desc">${escapeHtml(wf.description || '')}</div>
            </div>
            <button class="btn btn-sm btn-accent" onclick="App.executeWorkflow('${escapeHtml(wf.id || wf.name || wf)}')">▶ 执行</button>
          </div>
        `).join('');
      }

      const runEl = $('#workflow-running');
      if (runningData && (runningData.running || runningData.workflow_id)) {
        runEl.innerHTML = `<div class="workflow-item">
          <div>
            <div class="workflow-name">${escapeHtml(runningData.workflow_id || '')}</div>
            <div class="workflow-desc">状态: ${escapeHtml(runningData.status || 'running')}</div>
          </div>
          <span class="badge success">运行中</span>
        </div>`;
      } else {
        runEl.innerHTML = '<div class="empty-state">无运行中工作流</div>';
      }
    } catch (e) {
      this.toast(`工作流加载失败: ${e.message}`, 'error');
    }
  },

  async executeWorkflow(id) {
    try {
      const result = await this.api.post(`/api/workflows/${id}/execute`);
      if (result.error) {
        this.toast(`工作流执行失败: ${result.error}`, 'error');
      } else {
        this.toast(`工作流 ${id} 已启动`, 'success');
        setTimeout(() => this.refreshWorkflows(), 1000);
      }
    } catch (e) {
      this.toast(`执行失败: ${e.message}`, 'error');
    }
  },

  async abortWorkflow() {
    try {
      const result = await this.api.post('/api/workflows/abort');
      this.toast(result.error ? `中止失败: ${result.error}` : '工作流已中止', result.error ? 'error' : 'success');
      setTimeout(() => this.refreshWorkflows(), 500);
    } catch (e) {
      this.toast(`中止失败: ${e.message}`, 'error');
    }
  },

  // --- Debug: Event Injection ---
  async _loadEventTypes() {
    try {
      const data = await this.api.get('/api/event_types');
      this.eventTypes = data.event_types || [];
      const sel = $('#inject-event-type');
      this.eventTypes.forEach(et => {
        const alias = this._eventAliases[et.name] || '';
        const opt = document.createElement('option');
        opt.value = et.name;
        opt.textContent = alias ? `${et.name} (${alias})` : `${et.name} (${et.category})`;
        sel.appendChild(opt);
      });

      // Update event statistics
      this._updateEventStats();
    } catch (e) {
      console.error('Failed to load event types:', e);
    }
  },

  async _loadEventAliases() {
    try {
      const data = await this.api.get('/api/event_aliases');
      this._eventAliases = data.aliases || {};
    } catch (e) {
      console.error('Failed to load event aliases:', e);
    }
  },

  async _updateEventStats() {
    try {
      const data = await this.api.get('/api/event_statistics');
      const el = $('#event-stats');
      if (!data || (data.total_events == null && data.total_count == null)) {
        el.innerHTML = '<div class="empty-state">无统计数据</div>';
        return;
      }

      const totalEvents = data.total_events || data.total_count || 0;
      const typeCount = data.type_count || 0;
      let html = `
        <div class="stat-row"><span class="stat-label">总事件数</span><span class="stat-value">${totalEvents}</span></div>
        <div class="stat-row"><span class="stat-label">事件类型</span><span class="stat-value">${typeCount}</span></div>
        <div class="stat-row"><span class="stat-label">错误事件</span><span class="stat-value" style="color:var(--danger)">${data.error_count || 0}</span></div>
        <hr style="border-color:var(--border);margin:8px 0">
      `;

      // Top events bar chart — handle both array [{type,count}] and dict formats
      let topEvents = data.top_events || data.events_per_type || {};
      let entries;
      if (Array.isArray(topEvents)) {
        entries = topEvents.map(e => [e.type, e.count]).slice(0, 15);
      } else {
        entries = Object.entries(topEvents).sort((a, b) => b[1] - a[1]).slice(0, 15);
      }
      const maxCount = entries.length > 0 ? entries[0][1] : 1;

      entries.forEach(([name, count]) => {
        const pct = (count / maxCount * 100).toFixed(0);
        html += `<div class="stat-row">
          <span class="stat-label" title="${escapeHtml(name)}">${escapeHtml(name)}</span>
          <div class="stat-bar-bg"><div class="stat-bar" style="width:${pct}%"></div></div>
          <span class="stat-value">${count}</span>
        </div>`;
      });

      el.innerHTML = html;

      // Update dashboard counters
      $('#m-events-total').textContent = totalEvents;
      $('#m-events-types').textContent = `${typeCount} 类型`;
    } catch { /* ignore */ }
  },

  onEventTypeChange() {
    const name = $('#inject-event-type').value;
    const container = $('#inject-event-fields');
    if (!name) { container.innerHTML = ''; return; }

    const et = this.eventTypes.find(t => t.name === name);
    if (!et || !et.fields || et.fields.length === 0) {
      container.innerHTML = '<p class="hint">此事件无额外参数</p>';
      return;
    }

    let html = '';
    et.fields.forEach(f => {
      const id = `field-${f.name}`;
      const defVal = f.default != null ? f.default : '';
      const desc = f.description ? ` <span class="hint">${escapeHtml(f.description)}</span>` : '';

      if (f.type === 'bool' || f.widget === 'toggle') {
        html += `<div class="form-group">
          <label><input type="checkbox" id="${id}" ${defVal ? 'checked' : ''}> ${escapeHtml(f.name)}${desc}</label>
        </div>`;
      } else if (f.type === 'float' || f.type === 'int') {
        const step = f.step || (f.type === 'float' ? 0.1 : 1);
        const min = f.min != null ? `min="${f.min}"` : '';
        const max = f.max != null ? `max="${f.max}"` : '';
        html += `<div class="form-group">
          <label>${escapeHtml(f.name)}${desc}</label>
          <input type="number" class="form-input" id="${id}" value="${defVal}" step="${step}" ${min} ${max}>
        </div>`;
      } else {
        html += `<div class="form-group">
          <label>${escapeHtml(f.name)}${desc}</label>
          <input type="text" class="form-input" id="${id}" value="${escapeHtml(String(defVal))}">
        </div>`;
      }
    });
    container.innerHTML = html;
  },

  async injectEvent() {
    const eventType = $('#inject-event-type').value;
    if (!eventType) { this.toast('请选择事件类型', 'error'); return; }

    const et = this.eventTypes.find(t => t.name === eventType);
    const params = {};
    if (et && et.fields) {
      et.fields.forEach(f => {
        const el = $(`#field-${f.name}`);
        if (!el) return;
        if (f.type === 'bool' || f.widget === 'toggle') {
          params[f.name] = el.checked;
        } else if (f.type === 'float') {
          params[f.name] = parseFloat(el.value) || 0;
        } else if (f.type === 'int') {
          params[f.name] = parseInt(el.value) || 0;
        } else {
          params[f.name] = el.value;
        }
      });
    }

    try {
      const result = await this.api.post('/api/event', { event_type: eventType, params });
      const box = $('#inject-result');
      box.classList.add('show');
      if (result.error) {
        box.className = 'result-box show error';
        box.textContent = `错误: ${result.error}`;
      } else {
        box.className = 'result-box show success';
        box.textContent = `已发布: ${eventType}`;
      }
    } catch (e) {
      this.toast(`事件注入失败: ${e.message}`, 'error');
    }
  },

  // --- Debug: Configs ---
  async refreshConfigs() {
    try {
      const data = await this.api.get('/api/configs');
      const el = $('#config-list');
      const configs = data.configs || data;

      if (typeof configs === 'object' && !Array.isArray(configs)) {
        let html = '';
        for (const [name, content] of Object.entries(configs).sort(([a], [b]) => a.localeCompare(b))) {
          const preview = typeof content === 'object' ? JSON.stringify(content, null, 2) : String(content);
          html += `<div class="config-item" onclick="this.classList.toggle('expanded')">
            <div class="config-name">📄 ${escapeHtml(name)}</div>
            <div class="config-detail">${escapeHtml(preview)}</div>
          </div>`;
        }
        el.innerHTML = html || '<div class="empty-state">无配置文件</div>';
      } else {
        el.innerHTML = `<pre style="font-size:12px;color:var(--text-secondary)">${escapeHtml(JSON.stringify(configs, null, 2))}</pre>`;
      }
    } catch (e) {
      this.toast(`配置加载失败: ${e.message}`, 'error');
    }
  },

  // --- Debug: Models ---
  async refreshModels() {
    try {
      const data = await this.api.get('/api/models');
      const el = $('#model-list');
      const models = data.models || data;

      if (typeof models === 'object') {
        let html = '';
        const entries = Array.isArray(models) ? models : Object.entries(models);
        if (entries.length === 0) {
          el.innerHTML = '<div class="empty-state">无注册模型</div>';
          return;
        }

        for (const item of entries) {
          if (Array.isArray(item)) {
            const [name, info] = item;
            html += `<div class="config-item" onclick="this.classList.toggle('expanded')">
              <div class="config-name">🧠 ${escapeHtml(name)}</div>
              <div class="config-detail">${escapeHtml(JSON.stringify(info, null, 2))}</div>
            </div>`;
          } else if (typeof item === 'object') {
            html += `<div class="config-item" onclick="this.classList.toggle('expanded')">
              <div class="config-name">🧠 ${escapeHtml(item.name || item.id || 'unknown')}</div>
              <div class="config-detail">${escapeHtml(JSON.stringify(item, null, 2))}</div>
            </div>`;
          }
        }
        el.innerHTML = html;
      } else {
        el.innerHTML = `<pre>${escapeHtml(String(models))}</pre>`;
      }
    } catch (e) {
      this.toast(`模型加载失败: ${e.message}`, 'error');
    }
  },

  // --- Events ---
  clearEvents() {
    this.eventStream = [];
    this._wsEventsCount = 0;
    this._lastAggregateEl = null;
    this._lastAggregateType = null;
    this._lastAggregateCount = 0;
    $('#event-stream').innerHTML = '<div class="empty-state">已清空</div>';
    $('#event-stream-count').textContent = '0';
  },

  // --- Event Filter ---
  toggleFilterPanel() {
    const panel = $('#event-filter-panel');
    const isOpen = panel.classList.toggle('open');
    if (isOpen) this._buildFilterList();
    // Close on outside click
    if (isOpen) {
      const closer = (e) => {
        if (!$('#event-filter-dropdown').contains(e.target)) {
          panel.classList.remove('open');
          document.removeEventListener('click', closer);
        }
      };
      setTimeout(() => document.addEventListener('click', closer), 0);
    }
  },

  _buildFilterList() {
    const list = $('#event-filter-list');
    // Sort by count descending
    const sorted = Object.entries(this._knownEventTypes).sort((a, b) => b[1] - a[1]);
    if (sorted.length === 0) {
      list.innerHTML = '<div style="padding:12px;color:var(--text-muted);font-size:12px">暂无事件类型</div>';
      return;
    }
    list.innerHTML = sorted.map(([type, count]) => {
      const checked = this._hiddenEventTypes.has(type) ? '' : 'checked';
      return `<label class="filter-item">
        <input type="checkbox" ${checked} onchange="App.toggleEventType('${type}', this.checked)">
        <span class="filter-name">${escapeHtml(type)}</span>
        <span class="filter-count">${count}</span>
      </label>`;
    }).join('');
  },

  toggleEventType(type, show) {
    if (show) {
      this._hiddenEventTypes.delete(type);
    } else {
      this._hiddenEventTypes.add(type);
    }
    this._applyEventFilters();
    this._updateFilterBadge();
  },

  clearAllFilters() {
    this._hiddenEventTypes.clear();
    this._applyEventFilters();
    this._updateFilterBadge();
    this._buildFilterList();
  },

  _applyEventFilters() {
    $$('#event-stream .event-item').forEach(item => {
      const type = item.dataset.eventType;
      if (type && this._hiddenEventTypes.has(type)) {
        item.classList.add('filtered-out');
      } else {
        item.classList.remove('filtered-out');
      }
    });
    const el = $('#event-stream');
    const visible = el.querySelectorAll('.event-item:not(.filtered-out)').length;
    $('#event-stream-count').textContent = visible;

    const hint = $('#event-filtered-hint');
    if (this._hiddenEventTypes.size > 0) {
      hint.style.display = '';
      hint.textContent = `已隐藏 ${this._hiddenEventTypes.size} 类`;
    } else {
      hint.style.display = 'none';
    }
  },

  _updateFilterBadge() {
    const badge = $('#filter-active-count');
    if (this._hiddenEventTypes.size > 0) {
      badge.textContent = this._hiddenEventTypes.size;
      badge.style.display = '';
    } else {
      badge.style.display = 'none';
    }
  },

  toggleAggregate() {
    this._aggregateMode = $('#event-aggregate').checked;
    // Reset aggregate tracking
    this._lastAggregateEl = null;
    this._lastAggregateType = null;
    this._lastAggregateCount = 0;
  },

  async exportEvents() {
    try {
      const data = await this.api.get('/api/export/events');
      this._downloadJSON(data, 'events_export.json');
      this.toast('事件数据已导出', 'success');
    } catch (e) {
      this.toast(`导出失败: ${e.message}`, 'error');
    }
  },

  async exportStates() {
    try {
      const data = await this.api.get('/api/export/state');
      this._downloadJSON(data, 'states_export.json');
      this.toast('状态数据已导出', 'success');
    } catch (e) {
      this.toast(`导出失败: ${e.message}`, 'error');
    }
  },

  // --- System ---
  // --- Volume Control ---

  _volumeDebounce: null,

  async refreshVolume() {
    try {
      const data = await this.api.get('/api/audio/volume');
      this._updateVolumeUI(data);
    } catch (e) {
      const slider = $('#volume-slider');
      const label = $('#volume-value');
      if (slider) slider.disabled = true;
      if (label) label.textContent = 'N/A';
    }
  },

  _updateVolumeUI(data) {
    const slider = $('#volume-slider');
    const label = $('#volume-value');
    const muteBtn = $('#volume-mute-btn');
    if (!slider || !label) return;

    if (!data.supported) {
      slider.disabled = true;
      label.textContent = 'N/A';
      return;
    }

    slider.disabled = false;
    slider.value = data.volume;
    label.textContent = data.muted ? '🔇' : `${data.volume}%`;
    if (muteBtn) muteBtn.textContent = data.muted ? '🔇' : '🔊';
  },

  onVolumeSlide(val) {
    const label = $('#volume-value');
    if (label) label.textContent = `${val}%`;
    clearTimeout(this._volumeDebounce);
    this._volumeDebounce = setTimeout(() => this._setVolume(parseInt(val)), 200);
  },

  async _setVolume(vol) {
    try {
      const data = await this.api.post('/api/audio/volume', { volume: vol });
      this._updateVolumeUI(data);
    } catch (e) {
      this.toast(`音量设置失败: ${e.message}`, 'error');
    }
  },

  async toggleMute() {
    const muteBtn = $('#volume-mute-btn');
    const isMuted = muteBtn && muteBtn.textContent === '🔇';
    try {
      const data = await this.api.post('/api/audio/volume', { mute: !isMuted });
      this._updateVolumeUI(data);
    } catch (e) {
      this.toast(`静音切换失败: ${e.message}`, 'error');
    }
  },

  async systemShutdown() {
    if (!confirm('确定要关闭系统吗？这将触发优雅关闭流程。')) return;
    try {
      const result = await this.api.post('/api/system/shutdown', { graceful: true, timeout: 5 });
      this.toast('系统关闭请求已发送', 'info');
    } catch (e) {
      this.toast(`关闭失败: ${e.message}`, 'error');
    }
  },

  // ===================== Server Teleop Config =====================
  
  _svTeleopConfig: null,
  _svTeleopMeta: null,
  _svPendingChanges: {},
  _saveTimer: null,

  async refreshTeleopConfig() {
    try {
      const data = await this.api.get('/api/teleop/config');
      this._svTeleopConfig = data.config || {};
      this._svTeleopMeta = data;
      this._svPendingChanges = {};
      const mappingKey = 'button_mapping';

      // 1. Update GamepadManager
      if (this._gamepad) {
        this._gamepad.setPlatform(this._getEffectivePlatformKey({
          'system.effective_platform': data.status?.effective_platform
        }));
        this._gamepad.setConfig(this._svTeleopConfig);
      }

      // 2. Update Drive Mode UI
      const mode = this._svTeleopConfig.drive_mode || 'stick';
      const cards = document.querySelectorAll('.drive-mode-card');
      cards.forEach(c => c.classList.remove('active'));
      const activeCard = document.getElementById(`dm-${mode}`);
      if (activeCard) activeCard.classList.add('active');

      // 3. Render Presets
      this._renderPresets(data.presets || {});

      // 4. Render Mapping
      this._renderMappingUI(
        this._svTeleopConfig[mappingKey] || {},
        data.available_buttons || [],
        data.available_actions || []
      );

      // 5. Update Sliders
      this._renderSliders(this._svTeleopConfig);

    } catch (e) {
      console.warn('[Teleop] Failed to load config:', e);
      this.toast('无法加载手柄配置', 'error');
    }
  },

  async setDriveMode(mode) {
    try {
      await this.api.post('/api/teleop/config', { drive_mode: mode });
      this.toast(`切换模式: ${mode === 'trigger' ? '竞速' : '摇杆'}`, 'success');
      this.refreshTeleopConfig();
    } catch (e) {
      this.toast('切换模式失败: ' + e.message, 'error');
    }
  },

  _renderPresets(presets) {
    const container = document.getElementById('gp-preset-container');
    if (!container) return;
    container.innerHTML = '';
    
    const currentMode = this._svTeleopConfig?.drive_mode;
    const currentMapping = JSON.stringify(this._svTeleopConfig?.button_mapping || {});

    for (const [key, preset] of Object.entries(presets)) {
      // Simple equality check for active state
      const isMatch = preset.drive_mode === currentMode && 
                      JSON.stringify(preset.button_mapping) === currentMapping;
      
      const card = document.createElement('div');
      card.className = `preset-card ${isMatch ? 'active' : ''}`;
      card.onclick = () => this.applyPreset(key, preset);
      
      const badge = preset.drive_mode === 'trigger' ? '🏎️ 竞速' : '🎮 摇杆';
      
      card.innerHTML = `
        <div class="preset-header">
          <span class="preset-title">${preset.label}</span>
          <span class="preset-badge">${badge}</span>
        </div>
        <div class="preset-desc">${preset.desc || '无描述'}</div>
        <button class="preset-apply-btn btn btn-xs ${isMatch ? 'btn-primary' : ''}">
          ${isMatch ? '当前使用' : '应用'}
        </button>
      `;
      container.appendChild(card);
    }
  },

  async applyPreset(key, preset) {
    if (!confirm(`应用预设 "${preset.label}"？`)) return;
    try {
      await this.api.post('/api/teleop/config', {
        drive_mode: preset.drive_mode,
        button_mapping: preset.button_mapping
      });
      this.toast('已应用预设', 'success');
      this.refreshTeleopConfig();
    } catch (e) {
      this.toast('应用预设失败: ' + e.message, 'error');
    }
  },

  _renderMappingUI(mapping, availButtons, availActions) {
    const container = document.getElementById('gp-mapping-container');
    if (!container) return;
    container.innerHTML = '';
    
    const getBtnLabel = (code) => {
      const b = availButtons.find(x => x.code === code);
      return b ? b.label : (code || '未绑定');
    };

    for (const action of availActions) {
      const row = document.createElement('div');
      row.className = 'mapping-row';
      const currentCode = mapping[action.id];
      
      row.innerHTML = `
        <div class="mapping-info">
          <div class="mapping-icon">${action.icon || '⚙️'}</div>
          <div class="mapping-text">
            <span class="mapping-name">${action.label}</span>
            <span class="mapping-desc">${action.desc}</span>
          </div>
        </div>
        <div class="mapping-control">
          <span class="mapping-value">${getBtnLabel(currentCode)}</span>
          <button class="btn btn-xs" onclick="App.startMappingLearning('${action.id}', '${action.label}')">更改</button>
        </div>
      `;
      container.appendChild(row);
    }
  },

  startMappingLearning(actionId, actionLabel) {
    const overlay = document.getElementById('gp-learning-overlay');
    const title = document.getElementById('gp-learning-title');
    if (overlay) {
      overlay.classList.add('active');
      if (title) title.textContent = `绑定 "${actionLabel}"`;
    }
    
    if (this._gamepad) {
      this._gamepad.startLearning((type, name, index) => {
        const code = this._getBtnCodeFromIndex(index);
        this._finishMappingLearning(actionId, code);
      });
      this._gamepad.learnButton(actionId);
    }
  },

  cancelLearning() {
    const overlay = document.getElementById('gp-learning-overlay');
    if (overlay) overlay.classList.remove('active');
    if (this._gamepad) this._gamepad.stopLearning();
  },
  
  async _finishMappingLearning(actionId, btnCode) {
    this.cancelLearning();
    if (!btnCode) return;

    const mappingKey = 'button_mapping';
    const newMapping = { ...(this._svTeleopConfig?.[mappingKey] || {}) };
    newMapping[actionId] = btnCode;
    this._svTeleopConfig[mappingKey] = newMapping;
    if (this._gamepad) this._gamepad.setConfig(this._svTeleopConfig);
    
    if (this._svTeleopMeta) {
        this._renderMappingUI(newMapping, this._svTeleopMeta.available_buttons, this._svTeleopMeta.available_actions);
    }

    try {
      await this.api.post('/api/teleop/config', { [mappingKey]: newMapping });
      this.toast('映射已更新', 'success');
    } catch (e) {
      this.toast('保存映射失败: ' + e.message, 'error');
      this.refreshTeleopConfig();
    }
  },

  _getBtnCodeFromIndex(index) {
     const codes = GamepadManager.STANDARD_BTN_CODES;
     const preferred = ['BTN_SOUTH', 'BTN_EAST', 'BTN_WEST', 'BTN_NORTH', 'BTN_TL', 'BTN_TR', 'BTN_TL2', 'BTN_TR2', 'BTN_SELECT', 'BTN_START', 'BTN_THUMBL', 'BTN_THUMBR', 'DPAD_UP', 'DPAD_DOWN', 'DPAD_LEFT', 'DPAD_RIGHT', 'BTN_MODE'];
     for (const p of preferred) {
       if (codes[p] === index) return p;
     }
     return null;
  },

  _renderSliders(config) {
     const set = (id, val) => { const el = document.getElementById(id); if (el) el.value = val; };
     const txt = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
     
     if (config.max_linear_speed !== undefined) {
        set('gp-max-linear', config.max_linear_speed);
        txt('gp-maxlin-val', config.max_linear_speed.toFixed(2));
     }
     if (config.max_angular_speed !== undefined) {
        set('gp-max-angular', config.max_angular_speed);
        txt('gp-maxang-val', config.max_angular_speed.toFixed(2));
     }
     if (config.deadzone !== undefined) {
        set('gp-deadzone', config.deadzone);
        txt('gp-deadzone-val', config.deadzone.toFixed(2));
     }
     if (config.poll_rate !== undefined) {
        set('gp-poll-rate', config.poll_rate);
        txt('gp-poll-val', config.poll_rate);
     }
  },

  async updateGamepadSetting(key, value) {
    const val = parseFloat(value);
    const keyMap = {
      'maxLinearSpeed': 'max_linear_speed',
      'maxAngularSpeed': 'max_angular_speed',
      'deadzone': 'deadzone',
      'pollRate': 'poll_rate'
    };
    
    if (this._gamepad) {
       if (key === 'speedScale') {
           this._gamepad.speedScale = val;
           $('#gp-speed-val').textContent = val.toFixed(2);
       } else if (key === 'vibration') {
           this._gamepad.vibrationEnabled = !!value;
       }
    }
    
    const backendKey = keyMap[key];
    if (backendKey) {
       this._renderSliders({ [backendKey]: val });
       if (this._saveTimer) clearTimeout(this._saveTimer);
       this._saveTimer = setTimeout(async () => {
          await this.api.post('/api/teleop/config', { [backendKey]: val });
          this.toast('设置已保存', 'success');
       }, 500);
    }
  },

  async saveTeleopConfig() {
    const resultEl = document.getElementById('sv-save-result');
    if (Object.keys(this._svPendingChanges).length === 0) {
      if (resultEl) { resultEl.textContent = '⚠️ 无修改'; resultEl.className = 'result-box warn'; }
      return;
    }
    try {
      if (resultEl) { resultEl.textContent = '⏳ 保存中...'; resultEl.className = 'result-box'; }
      const data = await this.api.post('/api/teleop/config', this._svPendingChanges);
      if (data.error) {
        if (resultEl) { resultEl.textContent = `❌ ${data.error}`; resultEl.className = 'result-box error'; }
        return;
      }
      this._svPendingChanges = {};
      if (resultEl) {
        resultEl.textContent = `✅ 已保存 (${data.updated_keys?.join(', ')})，模块已重载`;
        resultEl.className = 'result-box success';
      }
      this.toast('Teleop 配置已保存并重载', 'success');
      // Refresh to get latest
      setTimeout(() => this.refreshTeleopConfig(), 500);
    } catch (e) {
      if (resultEl) { resultEl.textContent = `❌ ${e.message}`; resultEl.className = 'result-box error'; }
    }
  },

  resetTeleopConfig() {
    const defaults = {
      max_linear_speed: 0.35,
      max_angular_speed: 1.5,
      deadzone: 0.1,
      initial_speed_scale: 0.5,
      speed_scale_step: 0.1,
      poll_rate: 20,
      button_mapping: {
        emergency_stop: 'BTN_SOUTH',
        buzzer: 'BTN_EAST',
        led_toggle: 'BTN_WEST',
        rgb_toggle: 'BTN_NORTH',
        speed_down: 'BTN_TL',
        speed_up: 'BTN_TR',
      },
    };
    this._svPendingChanges = { ...defaults };
    this._renderSvSliders(defaults);
    const meta = this._svTeleopMeta;
    this._renderSvButtonMapping(
      defaults.button_mapping,
      meta?.available_buttons || [],
      meta?.available_actions || []
    );
    this.toast('已恢复默认配置（点击保存生效）', 'info');
  },

  // --- Utilities ---
  _downloadJSON(data, filename) {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  },

  toast(message, type = 'info') {
    const container = $('#toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transition = 'opacity 0.3s';
      setTimeout(() => toast.remove(), 300);
    }, 3000);
  },

  // ===================== Gamepad =====================

  _initGamepad() {
    if (!navigator.getGamepads) return;  // Gamepad API not supported
    this._gamepad = new GamepadManager();

    this._gamepad.onConnect = (info) => {
      this.toast(`🎮 手柄已连接: ${info.id}`, 'success');
      this._updateGamepadConnectionUI();
      this._buildGamepadSelect();
      this._buildMappingTable();
    };

    this._gamepad.onDisconnect = (index) => {
      this.toast(`🎮 手柄已断开 (#${index})`, 'warning');
      this._updateGamepadConnectionUI();
      this._buildGamepadSelect();
    };

    this._gamepad.onStateUpdate = () => {
      if (this.activeTab === 'gamepad') this._renderGamepadState();
    };

    this._gamepad.onCommand = (eventType, params) => {
      if (this.ws && this.ws.ws && this.ws.ws.readyState === 1) {
        this.ws.send({ command: 'publish_event', event_type: eventType, params });
      }
    };

    this._gamepad.onButtonAction = (action, btnIndex) => {
      this._appendGamepadLog(action, GamepadManager.BUTTON_NAMES[btnIndex] || `btn${btnIndex}`);
    };

    // Sync UI with loaded settings
    this._syncGamepadSettingsUI();
    this._buildMappingTable();

    // Start rate counter
    setInterval(() => {
      this._gamepad._sendRate = this._gamepad._sendRateCounter;
      this._gamepad._sendRateCounter = 0;
    }, 1000);

    this._gamepad.start();
  },

  // --- Gamepad UI Updates ---

  _updateGamepadConnectionUI() {
    const gp = this._gamepad;
    const dot = $('#gp-dot');
    const text = $('#gp-status-text');
    const badge = $('#gp-name-badge');

    if (gp.isConnected()) {
      const info = gp.getActiveGamepad();
      dot.className = 'gp-dot connected';
      text.textContent = info ? info.id : '已连接';
      badge.textContent = info ? info.id.split('(')[0].trim() : '已连接';
    } else {
      dot.className = 'gp-dot disconnected';
      text.textContent = '未连接手柄 — 请插入2.4G接收器或连接蓝牙';
      badge.textContent = '--';
    }
  },

  _buildGamepadSelect() {
    const sel = $('#gp-select');
    const gp = this._gamepad;
    sel.innerHTML = '';
    const keys = Object.keys(gp.gamepads);
    if (keys.length === 0) {
      sel.innerHTML = '<option value="">无手柄</option>';
      return;
    }
    for (const k of keys) {
      const info = gp.gamepads[k];
      const opt = document.createElement('option');
      opt.value = k;
      opt.textContent = `#${k}: ${info.id.split('(')[0].trim()}`;
      if (parseInt(k) === gp.activeIndex) opt.selected = true;
      sel.appendChild(opt);
    }
  },

  selectGamepad(index) {
    if (this._gamepad && index !== '') {
      this._gamepad.activeIndex = parseInt(index);
    }
  },

  toggleGamepadEnabled(checked) {
    if (!this._gamepad) return;
    this._gamepad.enabled = checked;
    this._gamepad.saveSettings();
    if (checked) {
      this.toast('🎮 手柄控制已启用', 'success');
      this._appendGamepadLog('enabled', '控制已启用');
    } else {
      // Send stop when disabling
      if (this.ws && this.ws.ws && this.ws.ws.readyState === 1) {
        this.ws.send({ command: 'publish_event', event_type: 'ChassisStopEvent', params: {} });
      }
      this._gamepad.linearSpeed = 0;
      this._gamepad.angularSpeed = 0;
      this.toast('🎮 手柄控制已禁用', 'info');
      this._appendGamepadLog('disabled', '控制已禁用');
    }
  },

  updateGamepadSetting(key, value) {
    if (!this._gamepad) return;
    const gp = this._gamepad;
    const v = parseFloat(value);

    switch (key) {
      case 'speedScale':
        gp.speedScale = v;
        $('#gp-speed-val').textContent = v.toFixed(2);
        break;
      case 'deadzone':
        gp.deadzone = v;
        $('#gp-deadzone-val').textContent = v.toFixed(2);
        break;
      case 'maxLinearSpeed':
        gp.maxLinearSpeed = v;
        $('#gp-maxlin-val').textContent = v.toFixed(2);
        break;
      case 'maxAngularSpeed':
        gp.maxAngularSpeed = v;
        $('#gp-maxang-val').textContent = v.toFixed(2);
        break;
      case 'pollRate':
        gp.pollRate = v;
        $('#gp-poll-val').textContent = v.toFixed(0);
        break;
      case 'vibration':
        gp.vibrationEnabled = !!value;
        break;
    }
    gp.saveSettings();
  },

  _syncGamepadSettingsUI() {
    if (!this._gamepad) return;
    const gp = this._gamepad;
    $('#gp-speed-scale').value = gp.speedScale;
    $('#gp-speed-val').textContent = gp.speedScale.toFixed(2);
    $('#gp-deadzone').value = gp.deadzone;
    $('#gp-deadzone-val').textContent = gp.deadzone.toFixed(2);
    $('#gp-max-linear').value = gp.maxLinearSpeed;
    $('#gp-maxlin-val').textContent = gp.maxLinearSpeed.toFixed(2);
    $('#gp-max-angular').value = gp.maxAngularSpeed;
    $('#gp-maxang-val').textContent = gp.maxAngularSpeed.toFixed(2);
    $('#gp-poll-rate').value = gp.pollRate;
    $('#gp-poll-val').textContent = gp.pollRate;
    $('#gp-vibration').checked = gp.vibrationEnabled;
    $('#gp-enabled').checked = gp.enabled;
  },

  // --- Real-time Render ---

  _renderGamepadState() {
    const gp = this._gamepad;
    if (!gp) return;

    // Compute reverse mapping for labels
    const btnActionMap = {};
    if (gp.mapping && gp.mapping.buttons) {
      for (const [action, cfg] of Object.entries(gp.mapping.buttons)) {
        if (cfg.btn !== undefined) {
             // Use chinese alias if available
             const alias = this._eventAliases ? (this._eventAliases[action] || action) : action;
             // Or better, use the label from available_actions if possible?
             // Since we don't have available_actions easily accessible here (it's in _svTeleopMeta),
             // let's try to use the action key, mapped to short text.
             // Or maybe just show the action key.
             // Let's use a simple mapping or just the key.
             btnActionMap[cfg.btn] = action;
        }
      }
    }
    
    const updateBtn = (el, i) => {
       if (!el) return;
       el.classList.toggle('active', !!gp.buttons[i]);
       
       const action = btnActionMap[i];
       let labelEl = el.querySelector('.gp-btn-label');
       
       if (action) {
         if (!labelEl) {
            labelEl = document.createElement('div');
            labelEl.className = 'gp-btn-label';
            el.appendChild(labelEl);
         }
         // Shorten action name
         const shortName = {
            'emergency_stop': '急停',
            'buzzer': '鸣笛',
            'led_toggle': 'LED',
            'rgb_toggle': 'RGB',
            'speed_up': '加速',
            'speed_down': '减速'
         }[action] || action;
         labelEl.textContent = shortName;
       } else if (labelEl) {
         labelEl.remove();
       }
    };

    // Sticks — move dot within 100x100 area
    const stickL = $('#gp-stick-left');
    const stickR = $('#gp-stick-right');
    if (stickL) {
      const lx = gp.axes[0] * 38;  // max offset px
      const ly = gp.axes[1] * 38;
      stickL.style.transform = `translate(calc(-50% + ${lx}px), calc(-50% + ${ly}px))`;
    }
    if (stickR) {
      const rx = gp.axes[2] * 38;
      const ry = gp.axes[3] * 38;
      stickR.style.transform = `translate(calc(-50% + ${rx}px), calc(-50% + ${ry}px))`;
    }

    // Triggers
    const lt = $('#gp-lt');
    const rt = $('#gp-rt');
    if (lt) lt.style.width = `${(gp.buttonValues[6] || 0) * 100}%`;
    if (rt) rt.style.width = `${(gp.buttonValues[7] || 0) * 100}%`;

    // Bumpers
    updateBtn($('#gp-bumper-4'), 4);
    updateBtn($('#gp-bumper-5'), 5);

    // Face buttons
    for (let i = 0; i < 4; i++) {
      updateBtn($(`#gp-face-${i}`), i);
    }

    // D-pad (buttons 12-15)
    for (const [id, btnIdx] of [['gp-dpad-12', 12], ['gp-dpad-13', 13], ['gp-dpad-14', 14], ['gp-dpad-15', 15]]) {
      updateBtn($(`#${id}`), btnIdx);
    }

    // Center buttons
    for (const [id, btnIdx] of [['gp-btn-8', 8], ['gp-btn-9', 9], ['gp-btn-16', 16]]) {
      updateBtn($(`#${id}`), btnIdx);
    }

    // L3/R3 stick press visual
    const stickLArea = $('#gp-stick-left-area');
    const stickRArea = $('#gp-stick-right-area');
    if (stickLArea) stickLArea.classList.toggle('pressed', !!gp.buttons[10]);
    if (stickRArea) stickRArea.classList.toggle('pressed', !!gp.buttons[11]);

    // Raw axes grid
    const axesGrid = $('#gp-axes-grid');
    if (axesGrid) {
      let html = '';
      for (let i = 0; i < Math.min(gp.axes.length, 6); i++) {
        const v = gp.axes[i];
        const active = Math.abs(v) > 0.01 ? ' active' : '';
        html += `<div class="gp-raw-item${active}"><span class="name">${GamepadManager.AXIS_NAMES[i] || `轴${i}`}</span><span class="val">${v.toFixed(2)}</span></div>`;
      }
      axesGrid.innerHTML = html;
    }

    // Raw buttons grid
    const btnsGrid = $('#gp-buttons-grid');
    if (btnsGrid) {
      let html = '';
      for (let i = 0; i < Math.min(gp.buttons.length, 17); i++) {
        const active = gp.buttons[i] ? ' active' : '';
        html += `<div class="gp-raw-item${active}"><span class="name">${GamepadManager.BUTTON_NAMES[i] || `b${i}`}</span><span class="val">${gp.buttons[i] ? '●' : '○'}</span></div>`;
      }
      btnsGrid.innerHTML = html;
    }

    // Output monitor
    this._renderGamepadOutput();
  },

  _renderGamepadOutput() {
    const gp = this._gamepad;
    if (!gp) return;

    // Linear speed bar (bidirectional from center)
    const linBar = $('#gp-out-linear');
    const linVal = $('#gp-out-linear-val');
    if (linBar && linVal) {
      const ratio = gp.linearSpeed / gp.maxLinearSpeed;
      const pct = Math.abs(ratio) * 50;
      if (ratio >= 0) {
        linBar.style.left = '50%'; linBar.style.width = `${pct}%`;
        linBar.style.background = 'var(--success)';
      } else {
        linBar.style.left = `${50 - pct}%`; linBar.style.width = `${pct}%`;
        linBar.style.background = 'var(--danger)';
      }
      linVal.textContent = `${gp.linearSpeed.toFixed(2)} m/s`;
    }

    // Angular speed bar
    const angBar = $('#gp-out-angular');
    const angVal = $('#gp-out-angular-val');
    if (angBar && angVal) {
      const ratio = gp.angularSpeed / gp.maxAngularSpeed;
      const pct = Math.abs(ratio) * 50;
      if (ratio >= 0) {
        angBar.style.left = '50%'; angBar.style.width = `${pct}%`;
        angBar.style.background = 'var(--warning)';
      } else {
        angBar.style.left = `${50 - pct}%`; angBar.style.width = `${pct}%`;
        angBar.style.background = 'var(--info)';
      }
      angVal.textContent = `${gp.angularSpeed.toFixed(2)} rad/s`;
    }

    // Stats
    const rateEl = $('#gp-out-rate');
    const countEl = $('#gp-out-count');
    const scaleEl = $('#gp-out-scale');
    if (rateEl) rateEl.textContent = `${gp._sendRate} Hz`;
    if (countEl) countEl.textContent = gp._sendCount;
    if (scaleEl) scaleEl.textContent = `${Math.round(gp.speedScale * 100)}%`;
  },

  // --- Mapping Table ---

  _buildMappingTable() {
    if (!this._gamepad) return;
    const gp = this._gamepad;

    // Button mappings
    const tbody = $('#gp-mapping-tbody');
    if (tbody) {
      let html = '';
      for (const [action, cfg] of Object.entries(gp.mapping.buttons)) {
        const options = GamepadManager.BUTTON_NAMES.map((name, i) =>
          `<option value="${i}" ${i === cfg.btn ? 'selected' : ''}>${name} (${i})</option>`
        ).join('');
        html += `<tr>
          <td>${cfg.label}</td>
          <td><select class="form-select form-select-sm" onchange="App.updateButtonMapping('${action}', parseInt(this.value))">${options}</select></td>
          <td id="gp-map-status-${action}"><span style="color:var(--text-muted)">--</span></td>
        </tr>`;
      }
      tbody.innerHTML = html;
    }

    // Axis mappings
    const atbody = $('#gp-axis-mapping-tbody');
    if (atbody) {
      let html = '';
      for (const [dir, cfg] of Object.entries(gp.mapping.axes)) {
        const options = GamepadManager.AXIS_NAMES.map((name, i) =>
          `<option value="${i}" ${i === cfg.axis ? 'selected' : ''}>${name} (${i})</option>`
        ).join('');
        html += `<tr>
          <td>${cfg.label}</td>
          <td><select class="form-select form-select-sm" onchange="App.updateAxisMapping('${dir}', parseInt(this.value))">${options}</select></td>
          <td><label class="toggle-label"><input type="checkbox" ${cfg.inverted ? 'checked' : ''} onchange="App.updateAxisInvert('${dir}', this.checked)"> 反转</label></td>
          <td id="gp-axis-val-${dir}" style="font-family:var(--font-mono);font-size:11px">0.00</td>
        </tr>`;
      }
      atbody.innerHTML = html;
    }
  },

  updateButtonMapping(action, btnIndex) {
    if (!this._gamepad) return;
    this._gamepad.mapping.buttons[action].btn = btnIndex;
  },

  updateAxisMapping(dir, axisIndex) {
    if (!this._gamepad) return;
    this._gamepad.mapping.axes[dir].axis = axisIndex;
  },

  updateAxisInvert(dir, inverted) {
    if (!this._gamepad) return;
    this._gamepad.mapping.axes[dir].inverted = inverted;
  },

  saveGamepadMapping() {
    if (!this._gamepad) return;
    this._gamepad.saveMapping();
    this._gamepad.saveSettings();
    this.toast('🎮 映射配置已保存', 'success');
  },

  resetGamepadMapping() {
    if (!this._gamepad) return;
    this._gamepad.resetMapping();
    this._buildMappingTable();
    this.toast('🎮 已恢复默认映射', 'info');
  },

  // --- Gamepad Learning ---

  toggleLearningMode(show) {
    if (!this._gamepad) return;
    const panel = $('#gp-learning-panel');
    if (show) {
      if (!this._gamepad.isConnected()) {
        this.toast('请先连接手柄！', 'error');
        return;
      }
      this._buildLearningPanel();
      panel.style.display = 'flex';
      this._gamepad.startLearning((type, name, index, value) => {
        this._onLearningSuccess(type, name, index, value);
      });
    } else {
      panel.style.display = 'none';
      this._gamepad.stopLearning();
      this._buildMappingTable();
      this.toast('映射已保存', 'success');
    }
  },

  _buildLearningPanel() {
    if (!this._gamepad) return;
    const btnGrid = $('#gp-learning-buttons');
    const axisGrid = $('#gp-learning-axes');
    const mapping = this._gamepad.mapping;

    // Buttons
    let html = '';
    for (const [action, cfg] of Object.entries(mapping.buttons)) {
       const boundBtn = cfg.btn;
       const btnName = GamepadManager.BUTTON_NAMES[boundBtn] || `B${boundBtn}`;
       html += `<div class="learning-item" onclick="App.startLearningAction('button', '${action}', '${cfg.label}')">
         <span class="label">${cfg.label}</span>
         <span class="value" id="learn-btn-${action}">${btnName}</span>
       </div>`;
    }
    btnGrid.innerHTML = html;

    // Axes
    html = '';
    for (const [name, cfg] of Object.entries(mapping.axes)) {
       const boundAxis = cfg.axis;
       const axisName = GamepadManager.AXIS_NAMES[boundAxis] || `Axis${boundAxis}`;
       html += `<div class="learning-item" onclick="App.startLearningAction('axis', '${name}', '${cfg.label}')">
         <span class="label">${cfg.label}</span>
         <span class="value" id="learn-axis-${name}">${axisName}</span>
       </div>`;
    }
    axisGrid.innerHTML = html;
    
    $('#gp-learning-status').innerHTML = '请选择要绑定的动作...';
    $('#gp-learning-status').className = 'learning-status';
  },

  startLearningAction(type, name, label) {
    if (!this._gamepad) return;
    const status = $('#gp-learning-status');
    status.innerHTML = `请按下/推动 <span style="color:var(--accent)">${label}</span> ...`;
    status.className = 'learning-status active';
    
    // Reset visual active state
    $$('.learning-item').forEach(el => el.classList.remove('active'));
    // We could add active class to clicked item if we passed the element, 
    // but simple status text is enough for now.

    if (type === 'button') {
      this._gamepad.learnButton(name);
    } else {
      this._gamepad.learnAxis(name);
    }
  },

  _onLearningSuccess(type, name, index, value) {
    const status = $('#gp-learning-status');
    const valName = type === 'button' ? 
        (GamepadManager.BUTTON_NAMES[index] || `B${index}`) : 
        (GamepadManager.AXIS_NAMES[index] || `Axis${index}`);
        
    status.innerHTML = `✅ 已绑定: <strong>${valName}</strong>`;
    status.className = 'learning-status success';
    
    const id = type === 'button' ? `learn-btn-${name}` : `learn-axis-${name}`;
    const el = $(`#${id}`);
    if (el) el.innerText = valName;
  },

  // --- Gamepad Log ---

  _appendGamepadLog(action, detail) {
    const log = $('#gp-event-log');
    if (!log) return;
    // Remove empty state
    const empty = log.querySelector('.empty-state');
    if (empty) empty.remove();

    const time = formatTime(Date.now() / 1000);
    const entry = document.createElement('div');
    entry.className = 'gp-log-entry';
    entry.innerHTML = `<span class="time">${time}</span> <span class="action">${escapeHtml(action)}</span> <span class="detail">${escapeHtml(detail)}</span>`;
    log.appendChild(entry);

    // Keep max 50 entries
    while (log.children.length > 50) log.removeChild(log.firstChild);
    log.scrollTop = log.scrollHeight;
  },

  clearGamepadLog() {
    const log = $('#gp-event-log');
    if (log) log.innerHTML = '<div class="empty-state">等待手柄操作...</div>';
  },

  // --- Simulation ---

  _initSimulation() {
    if (typeof SimulationEngine === 'undefined') return;
    this._simulation = new SimulationEngine('sim-canvas');
    this._simulation.init();
  },
};

// --- Periodic Refresh ---
setInterval(() => {
  if (App.activeTab === 'events' || App.activeTab === 'dashboard') App._updateEventStats();
}, 5000);

setInterval(() => {
  App.refreshModules();
  App.refreshHAL();
}, 10000);

// --- Start ---
document.addEventListener('DOMContentLoaded', () => App.init());
