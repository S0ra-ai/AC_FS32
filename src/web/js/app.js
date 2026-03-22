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
    this._loadEventTypes();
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
      dashboard: '仪表盘', modules: '子模块', events: '事件流',
      states: '状态', hal: '硬件', workflows: '工作流', debug: '调试'
    };
    $('#page-title').textContent = titles[tab] || tab;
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

    this.ws.connect();
  },

  // --- System Data (periodic WS push) ---
  _onSystemData(data) {
    this._updateDashboardMetrics(data);
    this._updateDashboardModules(data);
    this._updateStreams(data.streams || {});
    this._updateDataBuffer(data.databuffer || {});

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
    const platformMap = { 0: '测试', 1: '小车', 2: '小狗' };
    // Platform — check both key formats
    const ptype = states['system.platform'] ?? states['system.platform.type'];
    if (ptype != null) {
      $('#platform-badge').textContent = `平台: ${platformMap[ptype] || ptype}`;
    }

    // Event rate
    $('#dash-event-rate').textContent = `${this._eventRateValue} /s`;
    $('#event-count-badge').textContent = `事件: ${this._wsEventsCount}`;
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

    const item = document.createElement('div');
    item.className = 'event-item new';
    item.innerHTML = `<span class="event-time">${formatTime(evt.timestamp)}</span>
      <span class="event-type">${escapeHtml(evt.type)}</span>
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
        const events = (info.events_subscribed || []).map(e => `<span class="badge" style="margin:1px">${escapeHtml(e)}</span>`).join('');

        rows.push(`<tr>
          <td class="mono">${escapeHtml(name)}</td>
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
      const result = await this.api.post(`/api/module/${action}/${name}`);
      if (result.error) {
        this.toast(`${action} ${name}: ${result.error}`, 'error');
      } else {
        this.toast(`${action} ${name}: 成功`, 'success');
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
    } catch (e) {
      this.toast(`HAL 加载失败: ${e.message}`, 'error');
    }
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
        const opt = document.createElement('option');
        opt.value = et.name;
        opt.textContent = `${et.name} (${et.category})`;
        sel.appendChild(opt);
      });

      // Update event statistics
      this._updateEventStats();
    } catch (e) {
      console.error('Failed to load event types:', e);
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
  async systemShutdown() {
    if (!confirm('确定要关闭系统吗？这将触发优雅关闭流程。')) return;
    try {
      const result = await this.api.post('/api/system/shutdown', { graceful: true, timeout: 5 });
      this.toast('系统关闭请求已发送', 'info');
    } catch (e) {
      this.toast(`关闭失败: ${e.message}`, 'error');
    }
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
