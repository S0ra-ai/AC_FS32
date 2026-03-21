/**
 * AC_FS32 Monitor — Frontend Application v4.0
 * Premium glassmorphic dashboard with enhanced monitoring
 *
 * v4.0 Changes:
 *   - Toast notification system (replaces console.warn/alert)
 *   - Exponential backoff WebSocket reconnection
 *   - Loading states for API calls
 *   - Confirmation dialogs for destructive actions
 *   - Form validation for event publisher
 *   - WebSocket heartbeat (ping/pong)
 *
 * v3.0 Changes:
 *   - Form-based event publisher (auto-generated fields, no manual JSON)
 *   - Pipeline visualization (DataBuffer + StreamChannel details)
 *   - Enhanced subscriber relationship view
 *   - Fixed D-Pad: steering_angle -> angular_speed
 */
(function () {
    'use strict';

    // ============ Config ============
    const WS_RECONNECT_BASE = 3000;
    const WS_RECONNECT_MAX = 30000;
    const MAX_EVENT_STREAM = 500;

    // ============ State ============
    let ws = null;
    let wsConnected = false;
    let wsReconnectDelay = WS_RECONNECT_BASE;
    let wsReconnectCount = 0;
    let lastData = null;
    let eventTypes = null;
    let eventStream = [];
    let halData = null;

    // ============ DOM Refs ============
    const $ = (sel) => document.querySelector(sel);
    const $$ = (sel) => document.querySelectorAll(sel);

    // ============ Toast Notifications ============

    function showToast(message, type, duration) {
        type = type || 'info';
        duration = duration || 4000;
        const icons = { success: '✓', error: '✗', warning: '⚠', info: 'ℹ' };
        const container = $('#toast-container');
        const toast = document.createElement('div');
        toast.className = 'toast toast-' + type;
        toast.innerHTML = '<span class="toast-icon">' + (icons[type] || '') + '</span>' +
            '<span class="toast-body">' + esc(message) + '</span>';
        toast.addEventListener('click', function () { removeToast(toast); });
        container.appendChild(toast);
        setTimeout(function () { removeToast(toast); }, duration);
    }

    function removeToast(el) {
        if (!el || !el.parentNode) return;
        el.classList.add('toast-removing');
        setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, 250);
    }

    // ============ Confirm Dialog ============

    function showConfirm(title, message) {
        return new Promise(function (resolve) {
            var overlay = document.createElement('div');
            overlay.className = 'confirm-overlay';
            overlay.innerHTML =
                '<div class="confirm-dialog">' +
                '<div class="confirm-title">' + esc(title) + '</div>' +
                '<div class="confirm-message">' + esc(message) + '</div>' +
                '<div class="confirm-actions">' +
                '<button class="btn btn-sm" id="confirm-cancel">取消</button>' +
                '<button class="btn btn-sm btn-danger" id="confirm-ok">确认</button>' +
                '</div></div>';
            document.body.appendChild(overlay);
            overlay.querySelector('#confirm-cancel').addEventListener('click', function () {
                document.body.removeChild(overlay);
                resolve(false);
            });
            overlay.querySelector('#confirm-ok').addEventListener('click', function () {
                document.body.removeChild(overlay);
                resolve(true);
            });
            overlay.addEventListener('click', function (e) {
                if (e.target === overlay) { document.body.removeChild(overlay); resolve(false); }
            });
        });
    }

    // ============ WebSocket ============

    function connectWebSocket() {
        const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
        const url = `${protocol}//${location.host}/ws`;
        setWsStatus('connecting');
        ws = new WebSocket(url);

        ws.onopen = function () {
            setWsStatus('connected');
            wsConnected = true;
            wsReconnectDelay = WS_RECONNECT_BASE;
            wsReconnectCount = 0;
            fetchEventTypes();
            fetchHalStatus();
            showToast('已连接到监控服务', 'success', 2000);
        };

        ws.onmessage = function (evt) {
            try {
                const data = JSON.parse(evt.data);
                if (data.type === 'system_data') {
                    lastData = data;
                    renderSystemData(data);
                } else if (data.type === 'event') {
                    onRealtimeEvent(data.data);
                } else if (data.type === 'ping') {
                    // 心跳响应
                    if (ws && ws.readyState === WebSocket.OPEN) {
                        ws.send(JSON.stringify({ command: 'pong' }));
                    }
                } else if (data.type === 'error') {
                    showToast(data.message || 'WebSocket error', 'error');
                } else if (data.type === 'welcome') {
                    // connected
                }
            } catch (e) {
                showToast('数据解析错误', 'warning', 2000);
            }
        };

        ws.onclose = function () {
            setWsStatus('disconnected');
            wsConnected = false;
            wsReconnectCount++;
            const retryLabel = $('#ws-status');
            if (retryLabel) {
                const badge = retryLabel.querySelector('.ws-retry-badge');
                if (badge) badge.textContent = '(#' + wsReconnectCount + ')';
            }
            setTimeout(connectWebSocket, wsReconnectDelay);
            wsReconnectDelay = Math.min(wsReconnectDelay * 2, WS_RECONNECT_MAX);
        };

        ws.onerror = function () { ws.close(); };
    }

    function setWsStatus(state) {
        const el = $('#ws-status');
        el.className = 'ws-indicator ' + state;
        const labels = { connected: '已连接', disconnected: '未连接', connecting: '连接中...' };
        el.querySelector('.ws-label').textContent = labels[state] || state;
        // 重连次数徽标
        var badge = el.querySelector('.ws-retry-badge');
        if (!badge) {
            badge = document.createElement('span');
            badge.className = 'ws-retry-badge';
            el.appendChild(badge);
        }
        badge.textContent = (state === 'disconnected' && wsReconnectCount > 0) ? '(#' + wsReconnectCount + ')' : '';
    }

    // ============ REST API ============

    function fetchEventTypes() {
        fetch('/api/event_types')
            .then(r => r.json())
            .then(data => {
                eventTypes = data.event_types || [];
                renderEventTypeSelect();
            })
            .catch(e => showToast('获取事件类型失败: ' + e.message, 'warning'));
    }

    function fetchHalStatus() {
        fetch('/api/hal')
            .then(r => r.json())
            .then(data => {
                halData = data;
                renderHardware(data);
            })
            .catch(e => showToast('获取硬件状态失败: ' + e.message, 'warning'));
    }

    function publishEvent(eventType, params) {
        return fetch('/api/event', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ event_type: eventType, params: params })
        }).then(r => r.json());
    }

    function moduleAction(action, moduleName) {
        return fetch(`/api/module/${action}/${moduleName}`, { method: 'POST' })
            .then(r => r.json());
    }

    // ============ Navigation ============

    $$('.nav-item').forEach(function (item) {
        item.addEventListener('click', function () {
            $$('.nav-item').forEach(n => n.classList.remove('active'));
            $$('.page').forEach(p => p.classList.remove('active'));
            item.classList.add('active');
            const page = $('#page-' + item.dataset.page);
            if (page) page.classList.add('active');

            // Refresh HAL data on hardware page
            if (item.dataset.page === 'hardware') fetchHalStatus();
            // Refresh pipeline data
            if (item.dataset.page === 'pipeline') refreshPipeline();
        });
    });

    // ============ Rendering ============

    function renderSystemData(data) {
        // Metrics
        const subs = data.event_subscribers || {};
        const states = data.states || {};
        const db = data.databuffer || {};
        const perf = data.performance || {};

        let eventTypeCount = Object.keys(subs).length;
        let handlerCount = 0;
        for (const k in subs) handlerCount += subs[k].length;

        setText('#m-event-types', eventTypeCount);
        setText('#m-handlers', handlerCount);
        setText('#m-states', Object.keys(states).length);
        setText('#m-databuffer', db.total_count || 0);

        // Performance
        const cpu = perf.cpu_percent;
        const mem = perf.memory_percent;
        setText('#m-cpu', cpu != null ? cpu + '%' : '-%');
        setText('#m-memory', mem != null ? mem + '%' : '-%');
        setBar('#m-cpu-bar', cpu || 0);
        setBar('#m-mem-bar', mem || 0);

        // Uptime
        if (perf.uptime_seconds != null) {
            setText('#uptime-display', '运行时间: ' + formatUptime(perf.uptime_seconds));
        }

        // Platform info
        const platform = states['system.platform.type'];
        if (platform != null) {
            const names = { 0: '测试平台', 1: '小车 (Ackermann)', 2: '小狗 (Quadruped)' };
            setText('#platform-info', names[platform] || 'Type ' + platform);
        }

        // Streams
        renderStreams(data.streams || {});

        // Dashboard recent events
        renderDashEvents(data.event_history || []);

        // Subscribers
        renderSubscribers(subs);

        // States
        renderStates(states);

        // Modules
        renderModules(data);

        // Pipeline (if visible)
        if ($('#page-pipeline').classList.contains('active')) {
            renderStreamDetails(data.streams || {});
            renderDataBufferDetails(db);
        }
    }

    function renderStreams(streams) {
        const container = $('#dash-streams');
        let html = '';
        for (const name in streams) {
            const s = streams[name];
            const statusClass = s.running ? 'stream-status-running' : 'stream-status-stopped';
            const statusText = s.running ? '运行中' : '停止';
            html += `<div class="stream-card">
                <span class="stream-name">${esc(name)}</span>
                <div class="stream-info">
                    <span>订阅: ${s.subscribers}</span>
                    <span class="${statusClass}">${statusText}</span>
                </div>
            </div>`;
        }
        container.innerHTML = html || '<div class="empty-state">无流通道</div>';
    }

    function renderDashEvents(events) {
        const container = $('#dash-events');
        let html = '';
        for (let i = events.length - 1; i >= Math.max(0, events.length - 15); i--) {
            const e = events[i];
            html += `<div class="event-item">
                <span class="event-time">${formatTime(e.timestamp)}</span>
                <span class="event-badge">${esc(e.type)}</span>
                <span class="event-source">${esc(e.source || '')}</span>
            </div>`;
        }
        container.innerHTML = html || '<div class="empty-state">暂无事件</div>';
    }

    // ============ Real-time Event Stream ============

    function onRealtimeEvent(eventData) {
        eventStream.push(eventData);
        if (eventStream.length > MAX_EVENT_STREAM) {
            eventStream = eventStream.slice(-MAX_EVENT_STREAM);
        }
        appendEventToStream(eventData);
    }

    function appendEventToStream(e) {
        const container = $('#event-stream');
        const filter = ($('#event-filter').value || '').toLowerCase();

        if (filter && e.type.toLowerCase().indexOf(filter) === -1) return;

        // Remove empty state
        const empty = container.querySelector('.empty-state');
        if (empty) empty.remove();

        const handlers = (e.handlers || []).join(', ');
        const detail = buildEventDetail(e);

        const div = document.createElement('div');
        div.className = 'event-item';
        div.innerHTML = `
            <span class="event-time">${formatTime(e.timestamp)}</span>
            <div style="flex:1">
                <span class="event-badge">${esc(e.type)}</span>
                <span class="event-source">${esc(e.source || '')}</span>
                ${detail ? `<div class="event-detail">${esc(detail)}</div>` : ''}
                ${handlers ? `<div class="event-handlers">→ ${esc(handlers)}</div>` : ''}
            </div>
        `;
        container.appendChild(div);

        // Auto-scroll
        if ($('#event-autoscroll').checked) {
            container.scrollTop = container.scrollHeight;
        }

        // Limit DOM elements
        while (container.children.length > MAX_EVENT_STREAM) {
            container.removeChild(container.firstChild);
        }
    }

    function buildEventDetail(e) {
        const skip = ['timestamp', 'type', 'source', 'event_id', 'handlers'];
        const parts = [];
        for (const key in e) {
            if (skip.indexOf(key) !== -1) continue;
            parts.push(key + '=' + JSON.stringify(e[key]));
        }
        return parts.join(' ');
    }

    $('#btn-clear-events').addEventListener('click', function () {
        eventStream = [];
        $('#event-stream').innerHTML = '<div class="empty-state">等待事件...</div>';
    });

    $('#event-filter').addEventListener('input', function () {
        const container = $('#event-stream');
        container.innerHTML = '';
        const filter = this.value.toLowerCase();
        const filtered = filter
            ? eventStream.filter(e => e.type.toLowerCase().indexOf(filter) !== -1)
            : eventStream;
        if (filtered.length === 0) {
            container.innerHTML = '<div class="empty-state">无匹配事件</div>';
            return;
        }
        filtered.forEach(e => appendEventToStream(e));
    });

    // ============ Enhanced Subscribers ============

    function renderSubscribers(subs) {
        const container = $('#event-subscribers');
        const countBadge = $('#subscriber-count');
        const sorted = Object.keys(subs).sort();

        if (countBadge) countBadge.textContent = sorted.length;

        let html = '';
        for (const key of sorted) {
            const handlers = subs[key];
            html += `<div class="subscriber-item">
                <div class="subscriber-event">
                    <span class="event-badge">${esc(key)}</span>
                    <span class="handler-count">${handlers.length} 个处理器</span>
                </div>
                <div class="subscriber-handlers">`;
            for (const h of handlers) {
                html += `<span class="handler-tag">${esc(h)}</span>`;
            }
            html += `</div></div>`;
        }
        container.innerHTML = html || '<div class="empty-state">无订阅</div>';
    }

    // ============ States ============

    function renderStates(states) {
        const container = $('#states-list');
        const filter = ($('#state-filter').value || '').toLowerCase();
        const keys = Object.keys(states).sort();
        let html = '';
        for (const k of keys) {
            if (filter && k.toLowerCase().indexOf(filter) === -1) continue;
            const v = states[k];
            const display = typeof v === 'object' ? JSON.stringify(v) : String(v);
            html += `<div class="state-row">
                <span class="state-key">${esc(k)}</span>
                <span class="state-value">${esc(display)}</span>
            </div>`;
        }
        container.innerHTML = html || '<div class="empty-state">无状态数据</div>';
    }

    $('#state-filter').addEventListener('input', function () {
        if (lastData) renderStates(lastData.states || {});
    });

    // ============ Pipeline Visualization ============

    function refreshPipeline() {
        fetch('/api/streams').then(r => r.json()).then(renderStreamDetails).catch(() => {});
        fetch('/api/databuffer').then(r => r.json()).then(renderDataBufferDetails).catch(() => {});
    }

    function renderStreamDetails(streams) {
        const container = $('#stream-detail-grid');
        let html = '';
        for (const name in streams) {
            const s = streams[name];
            const statusClass = s.running ? 'stream-status-running' : 'stream-status-stopped';
            const statusText = s.running ? '● 运行中' : '○ 停止';
            const details = s.subscriber_details || [];

            html += `<div class="panel stream-detail-card">
                <div class="panel-header">
                    <span>${esc(s.name || name)}</span>
                    <span class="${statusClass}">${statusText}</span>
                </div>
                <div class="panel-body">
                    <div class="stream-meta">
                        <span>订阅者: <strong>${s.subscribers || 0}</strong></span>
                    </div>`;

            if (details.length > 0) {
                html += `<div class="sub-queue-list">`;
                for (const d of details) {
                    const fill = d.max_size > 0 ? Math.round((d.queue_size / d.max_size) * 100) : 0;
                    const fillClass = fill > 80 ? 'fill-danger' : fill > 50 ? 'fill-warning' : 'fill-ok';
                    html += `<div class="sub-queue-item">
                        <div class="sub-queue-header">
                            <span class="handler-tag">${esc(d.name)}</span>
                            <span class="queue-stat">${d.queue_size}/${d.max_size}</span>
                        </div>
                        <div class="queue-bar">
                            <div class="queue-bar-fill ${fillClass}" style="width:${fill}%"></div>
                        </div>
                    </div>`;
                }
                html += `</div>`;
            } else {
                html += `<div class="empty-state" style="padding:12px">无订阅者</div>`;
            }

            html += `</div></div>`;
        }
        container.innerHTML = html || '<div class="empty-state">无流通道</div>';
    }

    function renderDataBufferDetails(db) {
        const summary = $('#databuffer-summary');
        const container = $('#databuffer-items');
        const total = db.total_count || 0;
        const items = db.items || [];

        summary.innerHTML = `<div class="db-summary-bar">
            <div class="db-summary-stat">
                <span class="db-stat-label">总数据项</span>
                <span class="db-stat-value">${total}</span>
            </div>
            <div class="db-summary-stat">
                <span class="db-stat-label">可用项</span>
                <span class="db-stat-value">${items.filter(i => i.status === 'available').length}</span>
            </div>
        </div>`;

        if (items.length === 0) {
            container.innerHTML = '<div class="empty-state">无数据项</div>';
            return;
        }

        let html = '<div class="db-item-list">';
        for (const item of items) {
            const statusClass = item.status === 'available' ? 'status-available' : 'status-released';
            const meta = item.metadata || {};
            const metaKeys = Object.keys(meta);
            html += `<div class="db-item">
                <div class="db-item-header">
                    <span class="db-item-id" title="${esc(item.id)}">${esc(item.id.substring(0, 8))}…</span>
                    <span class="db-item-status ${statusClass}">${item.status}</span>
                </div>`;
            if (metaKeys.length > 0) {
                html += '<div class="db-item-meta">';
                for (const k of metaKeys) {
                    const v = typeof meta[k] === 'object' ? JSON.stringify(meta[k]) : String(meta[k]);
                    html += `<span class="meta-tag">${esc(k)}: ${esc(v)}</span>`;
                }
                html += '</div>';
            }
            html += `</div>`;
        }
        html += '</div>';
        container.innerHTML = html;
    }

    // ============ Modules ============

    function renderModules(data) {
        if (!data._modules_fetched) {
            fetch('/api/modules')
                .then(r => r.json())
                .then(mods => {
                    renderModulesGrid(mods);
                })
                .catch(() => {});
        }
    }

    function renderModulesGrid(data) {
        const container = $('#modules-grid');
        const modules = data.modules || {};
        const disabled = data.disabled || [];
        let html = '';

        for (const name in modules) {
            const m = modules[name];
            const running = m.running;
            const statusClass = running ? 'running' : 'stopped';
            const statusText = running ? '运行中' : '已停止';
            html += `<div class="module-card">
                <div class="module-card-header">
                    <span class="module-name">${esc(name)}</span>
                    <span class="module-status ${statusClass}">${statusText}</span>
                </div>
                <div class="module-class">${esc(m.class || '')}</div>
                <div class="module-actions">
                    <button class="btn btn-sm btn-success" onclick="AC.moduleCtl('start','${esc(name)}')" ${running ? 'disabled' : ''}>启动</button>
                    <button class="btn btn-sm btn-danger" onclick="AC.moduleCtl('stop','${esc(name)}')" ${!running ? 'disabled' : ''}>停止</button>
                    <button class="btn btn-sm btn-warning" onclick="AC.moduleCtl('reload','${esc(name)}')">重载</button>
                </div>
            </div>`;
        }

        for (const name of disabled) {
            html += `<div class="module-card" style="opacity:0.5">
                <div class="module-card-header">
                    <span class="module-name">${esc(name)}</span>
                    <span class="module-status disabled">已禁用</span>
                </div>
                <div class="module-class">—</div>
            </div>`;
        }

        container.innerHTML = html || '<div class="empty-state">无模块数据</div>';
    }

    // ============ Hardware ============

    function renderHardware(data) {
        const container = $('#hardware-grid');
        const devices = data.devices || {};
        const icons = {
            camera: '📷', microphone: '🎙️', speaker: '🔊',
            motor_driver: '⚙️', lidar: '📡'
        };
        const labels = {
            camera: '摄像头', microphone: '麦克风', speaker: '扬声器',
            motor_driver: '电机驱动', lidar: '激光雷达'
        };

        let html = '';
        for (const name in devices) {
            const d = devices[name];
            const available = d.available;
            const dotClass = available ? 'online' : 'offline';
            html += `<div class="hw-card">
                <div class="hw-card-header">
                    <span class="hw-name">${icons[name] || '📟'} ${labels[name] || name}</span>
                    <span class="hw-status-dot ${dotClass}"></span>
                </div>
                <div class="hw-detail">`;

            if (available) {
                for (const key in d) {
                    if (key === 'available') continue;
                    html += `<div class="hw-detail-row">
                        <span class="hw-detail-key">${esc(key)}</span>
                        <span class="hw-detail-val">${esc(String(d[key]))}</span>
                    </div>`;
                }
            } else {
                html += '<div class="empty-state" style="padding:8px">不可用</div>';
            }

            html += '</div></div>';
        }
        container.innerHTML = html || '<div class="empty-state">无硬件数据</div>';
    }

    // ============ Form-Based Event Publisher ============

    function renderEventTypeSelect() {
        const select = $('#event-type-select');
        if (!eventTypes || eventTypes.length === 0) {
            select.innerHTML = '<option value="">无可用事件类型</option>';
            return;
        }
        let html = '<option value="">选择事件类型...</option>';
        for (const et of eventTypes) {
            const sub = et.has_subscribers ? '' : ' (无订阅者)';
            html += `<option value="${esc(et.name)}">${esc(et.name)}${sub}</option>`;
        }
        select.innerHTML = html;
    }

    $('#event-type-select').addEventListener('change', function () {
        const name = this.value;
        const container = $('#event-fields-container');

        if (!name || !eventTypes) {
            container.innerHTML = '';
            return;
        }

        const et = eventTypes.find(t => t.name === name);
        if (!et || et.fields.length === 0) {
            container.innerHTML = '<div class="empty-state" style="padding:8px;font-size:12px">此事件无参数字段</div>';
            return;
        }

        // Build form fields
        let html = '';
        for (const f of et.fields) {
            const id = `field-${f.name}`;
            const defaultVal = f.default !== undefined ? f.default : getTypeDefault(f.type);

            html += `<div class="form-group">
                <label>${esc(f.name)} <span class="field-type">${esc(f.type)}</span></label>`;

            if (f.type === 'bool') {
                html += `<label class="toggle-label compact">
                    <input type="checkbox" id="${id}" data-field="${esc(f.name)}" data-type="bool" ${defaultVal ? 'checked' : ''}>
                    <span>${defaultVal ? '开启' : '关闭'}</span>
                </label>`;
            } else if (f.type === 'float' || f.type === 'int') {
                const step = f.type === 'float' ? '0.01' : '1';
                html += `<input type="number" id="${id}" class="form-input" step="${step}"
                    data-field="${esc(f.name)}" data-type="${f.type}"
                    value="${defaultVal}" placeholder="${f.type}">`;
            } else if (f.type === 'list' || f.type === 'dict') {
                const displayVal = typeof defaultVal === 'object' ? JSON.stringify(defaultVal, null, 2) : String(defaultVal);
                html += `<textarea id="${id}" class="form-textarea" rows="2"
                    data-field="${esc(f.name)}" data-type="${f.type}"
                    placeholder="${f.type} (JSON)">${esc(displayVal)}</textarea>`;
            } else {
                html += `<input type="text" id="${id}" class="form-input"
                    data-field="${esc(f.name)}" data-type="${f.type}"
                    value="${esc(String(defaultVal))}" placeholder="${f.type}">`;
            }

            html += '</div>';
        }
        container.innerHTML = html;

        // Wire up checkbox label toggling
        container.querySelectorAll('input[type="checkbox"]').forEach(cb => {
            cb.addEventListener('change', function () {
                const label = this.parentElement.querySelector('span');
                if (label) label.textContent = this.checked ? '开启' : '关闭';
            });
        });
    });

    function getTypeDefault(type) {
        const defaults = { float: 0.0, int: 0, bool: false, str: '', list: [], dict: {} };
        return defaults[type] !== undefined ? defaults[type] : '';
    }

    function collectFormParams() {
        const container = $('#event-fields-container');
        const inputs = container.querySelectorAll('[data-field]');
        const params = {};

        for (const input of inputs) {
            const name = input.dataset.field;
            const type = input.dataset.type;

            if (type === 'bool') {
                params[name] = input.checked;
            } else if (type === 'float') {
                params[name] = parseFloat(input.value) || 0.0;
            } else if (type === 'int') {
                params[name] = parseInt(input.value) || 0;
            } else if (type === 'list' || type === 'dict') {
                try {
                    params[name] = JSON.parse(input.value);
                } catch (e) {
                    params[name] = type === 'list' ? [] : {};
                }
            } else {
                params[name] = input.value;
            }
        }
        return params;
    }

    $('#btn-publish').addEventListener('click', function () {
        const btn = this;
        const eventType = $('#event-type-select').value;
        const resultEl = $('#publish-result');

        if (!eventType) {
            resultEl.textContent = '请选择事件类型';
            resultEl.className = 'publish-result error';
            return;
        }

        // 表单校验
        const container = $('#event-fields-container');
        const inputs = container.querySelectorAll('[data-field]');
        let valid = true;
        for (const input of inputs) {
            const type = input.dataset.type;
            // 清除旧的错误状态
            input.classList.remove('invalid');
            var errEl = input.parentElement.querySelector('.field-error');
            if (errEl) errEl.remove();
            
            if ((type === 'list' || type === 'dict') && input.value.trim()) {
                try { JSON.parse(input.value); }
                catch (e) {
                    input.classList.add('invalid');
                    var err = document.createElement('div');
                    err.className = 'field-error';
                    err.textContent = 'JSON 格式无效';
                    input.parentElement.appendChild(err);
                    valid = false;
                }
            }
            if ((type === 'float' || type === 'int') && input.value !== '' && isNaN(Number(input.value))) {
                input.classList.add('invalid');
                var err2 = document.createElement('div');
                err2.className = 'field-error';
                err2.textContent = '请输入有效数字';
                input.parentElement.appendChild(err2);
                valid = false;
            }
        }
        if (!valid) {
            resultEl.textContent = '请修正表单错误';
            resultEl.className = 'publish-result error';
            return;
        }

        const params = collectFormParams();

        // Loading state
        btn.classList.add('btn-loading');
        btn.disabled = true;

        publishEvent(eventType, params)
            .then(d => {
                if (d.status === 'ok') {
                    resultEl.textContent = '✓ 发布成功: ' + eventType;
                    resultEl.className = 'publish-result success';
                    showToast('事件发布成功: ' + eventType, 'success', 2000);
                } else {
                    resultEl.textContent = '✗ ' + (d.error || '未知错误');
                    resultEl.className = 'publish-result error';
                    showToast('事件发布失败: ' + (d.error || ''), 'error');
                }
            })
            .catch(e => {
                resultEl.textContent = '请求失败: ' + e.message;
                resultEl.className = 'publish-result error';
                showToast('请求失败: ' + e.message, 'error');
            })
            .finally(() => {
                btn.classList.remove('btn-loading');
                btn.disabled = false;
            });
    });

    // ============ Chassis Control (FIXED) ============

    const speedSlider = $('#speed-slider');
    const savedSpeed = localStorage.getItem('ac_fs32_speed');
    if (savedSpeed) {
        speedSlider.value = savedSpeed;
        setText('#speed-val', parseFloat(savedSpeed).toFixed(2));
    } else {
        setText('#speed-val', parseFloat(speedSlider.value).toFixed(2));
    }

    speedSlider.addEventListener('input', function () {
        setText('#speed-val', parseFloat(this.value).toFixed(2));
        localStorage.setItem('ac_fs32_speed', this.value);
    });

    function getSpeed() { return parseFloat(speedSlider.value); }

    // FIX: Use angular_speed (not steering_angle) to match ChassisMoveEvent definition
    $('#btn-forward').addEventListener('click', () =>
        publishEvent('ChassisMoveEvent', { linear_speed: getSpeed(), angular_speed: 0 }));
    $('#btn-backward').addEventListener('click', () =>
        publishEvent('ChassisMoveEvent', { linear_speed: -getSpeed(), angular_speed: 0 }));
    $('#btn-left').addEventListener('click', () =>
        publishEvent('ChassisMoveEvent', { linear_speed: getSpeed() * 0.5, angular_speed: 0.5 }));
    $('#btn-right').addEventListener('click', () =>
        publishEvent('ChassisMoveEvent', { linear_speed: getSpeed() * 0.5, angular_speed: -0.5 }));
    $('#btn-stop').addEventListener('click', () => {
        showConfirm('紧急停止', '确定要发送紧急停止指令吗？').then(function (ok) {
            if (ok) publishEvent('ChassisStopEvent', {});
        });
    });

    // Peripherals
    $('#btn-buzzer').addEventListener('click', () =>
        publishEvent('BuzzerEvent', { frequency: 1000, duration: 0.5 }));
    $('#btn-led-on').addEventListener('click', () =>
        publishEvent('LEDEvent', { on: true }));
    $('#btn-led-off').addEventListener('click', () =>
        publishEvent('LEDEvent', { on: false }));
    $('#btn-rgb-red').addEventListener('click', () =>
        publishEvent('RGBEvent', { colors: [[1, 255, 0, 0]] }));
    $('#btn-rgb-green').addEventListener('click', () =>
        publishEvent('RGBEvent', { colors: [[1, 0, 255, 0]] }));
    $('#btn-rgb-off').addEventListener('click', () =>
        publishEvent('RGBEvent', { colors: [[1, 0, 0, 0]] }));

    // ============ Presets ============

    const PRESETS = {
        emergency_stop: { event_type: 'ChassisStopEvent', params: { emergency: true } },
        follow_person: { event_type: 'FollowStartEvent', params: { target_type: 'person' } },
        stop_follow: { event_type: 'FollowStopEvent', params: { reason: 'manual' } },
        track_red: { event_type: 'TrackingStartEvent', params: { color: 'red' } },
        track_green: { event_type: 'TrackingStartEvent', params: { color: 'green' } },
        stop_track: { event_type: 'TrackingStopEvent', params: {} },
    };

    // ============ Module Control ============

    function moduleCtl(action, name) {
        // 破坏性操作需要确认
        if (action === 'stop' || action === 'reload') {
            var actionLabel = action === 'stop' ? '停止' : '重载';
            showConfirm('确认操作', '确定要' + actionLabel + '模块 "' + name + '" 吗？').then(function (ok) {
                if (ok) doModuleAction(action, name);
            });
        } else {
            doModuleAction(action, name);
        }
    }

    function doModuleAction(action, name) {
        moduleAction(action, name).then(d => {
            if (d.status === 'ok') {
                showToast('模块 ' + name + ' ' + action + ' 成功', 'success');
                setTimeout(() => {
                    fetch('/api/modules').then(r => r.json()).then(renderModulesGrid).catch(() => {});
                }, 500);
            } else {
                showToast('操作失败: ' + (d.error || '未知错误'), 'error');
            }
        }).catch(e => showToast('请求失败: ' + e.message, 'error'));
    }

    // ============ Utilities ============

    function setText(sel, text) {
        const el = $(sel);
        if (el) el.textContent = text;
    }

    function setBar(sel, percent) {
        const el = $(sel);
        if (el) el.style.width = Math.min(100, Math.max(0, percent)) + '%';
    }

    function formatTime(ts) {
        const d = new Date(ts * 1000);
        return d.toLocaleTimeString('zh-CN', { hour12: false }) + '.' +
            String(d.getMilliseconds()).padStart(3, '0');
    }

    function formatUptime(seconds) {
        const h = Math.floor(seconds / 3600);
        const m = Math.floor((seconds % 3600) / 60);
        const s = seconds % 60;
        return String(h).padStart(2, '0') + ':' +
            String(m).padStart(2, '0') + ':' +
            String(s).padStart(2, '0');
    }

    function esc(str) {
        if (typeof str !== 'string') str = String(str);
        const div = document.createElement('div');
        div.appendChild(document.createTextNode(str));
        return div.innerHTML;
    }

    // ============ Global Exports ============
    window.AC = {
        connectWebSocket: connectWebSocket,
        publishPreset: function (name) {
            const preset = PRESETS[name];
            if (preset) publishEvent(preset.event_type, preset.params);
        },
        moduleCtl: moduleCtl,
        refreshPipeline: refreshPipeline,
    };

    // ============ Start ============
    connectWebSocket();

})();
