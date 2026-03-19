/**
 * AC_FS32 Monitor — Frontend Application v2.0
 * Dark industrial dashboard with real-time event stream
 */
(function () {
    'use strict';

    // ============ Config ============
    const WS_RECONNECT_INTERVAL = 3000;
    const MAX_EVENT_STREAM = 500;

    // ============ State ============
    let ws = null;
    let wsConnected = false;
    let lastData = null;
    let eventTypes = null;
    let eventStream = [];
    let halData = null;

    // ============ DOM Refs ============
    const $ = (sel) => document.querySelector(sel);
    const $$ = (sel) => document.querySelectorAll(sel);

    // ============ WebSocket ============

    function connectWebSocket() {
        const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
        const url = `${protocol}//${location.host}/ws`;
        setWsStatus('connecting');
        ws = new WebSocket(url);

        ws.onopen = function () {
            setWsStatus('connected');
            wsConnected = true;
            fetchEventTypes();
            fetchHalStatus();
        };

        ws.onmessage = function (evt) {
            try {
                const data = JSON.parse(evt.data);
                if (data.type === 'system_data') {
                    lastData = data;
                    renderSystemData(data);
                } else if (data.type === 'event') {
                    onRealtimeEvent(data.data);
                } else if (data.type === 'welcome') {
                    // connected
                }
            } catch (e) {
                console.warn('Parse error:', e);
            }
        };

        ws.onclose = function () {
            setWsStatus('disconnected');
            wsConnected = false;
            setTimeout(connectWebSocket, WS_RECONNECT_INTERVAL);
        };

        ws.onerror = function () { ws.close(); };
    }

    function setWsStatus(state) {
        const el = $('#ws-status');
        el.className = 'ws-indicator ' + state;
        const labels = { connected: '已连接', disconnected: '未连接', connecting: '连接中...' };
        el.querySelector('.ws-label').textContent = labels[state] || state;
    }

    // ============ REST API ============

    function fetchEventTypes() {
        fetch('/api/event_types')
            .then(r => r.json())
            .then(data => {
                eventTypes = data.event_types || [];
                renderEventTypeSelect();
            })
            .catch(e => console.warn('Failed to fetch event types:', e));
    }

    function fetchHalStatus() {
        fetch('/api/hal')
            .then(r => r.json())
            .then(data => {
                halData = data;
                renderHardware(data);
            })
            .catch(e => console.warn('Failed to fetch HAL status:', e));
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
                    <span>队列: ${s.queue_size}/${s.max_size}</span>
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
        // Re-render filtered stream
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

    // ============ Subscribers ============

    function renderSubscribers(subs) {
        const container = $('#event-subscribers');
        const sorted = Object.keys(subs).sort();
        let html = '';
        for (const key of sorted) {
            html += `<div class="subscriber-item">
                <div class="subscriber-event">${esc(key)}</div>
                <div class="subscriber-handlers">${subs[key].map(esc).join(', ')}</div>
            </div>`;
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

    // ============ Modules ============

    function renderModules(data) {
        // Use modules data from system_data or fetch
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

    // ============ Event Publish ============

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
        const textarea = $('#event-params');

        if (!name || !eventTypes) {
            container.innerHTML = '';
            textarea.value = '{}';
            return;
        }

        const et = eventTypes.find(t => t.name === name);
        if (!et || et.fields.length === 0) {
            container.innerHTML = '';
            textarea.value = '{}';
            return;
        }

        // Build default params from field definitions
        const defaults = {};
        for (const f of et.fields) {
            if (f.default !== undefined) {
                defaults[f.name] = f.default;
            } else {
                // Provide sensible defaults based on type
                const typeDefaults = { float: 0.0, int: 0, bool: false, str: '', list: [], dict: {} };
                defaults[f.name] = typeDefaults[f.type] !== undefined ? typeDefaults[f.type] : '';
            }
        }
        textarea.value = JSON.stringify(defaults, null, 2);

        // Build field info display
        let html = '<div style="margin-bottom:8px">';
        for (const f of et.fields) {
            html += `<div style="font-size:11px;color:var(--text-muted);font-family:var(--font-mono)">
                ${esc(f.name)}: <span style="color:var(--secondary)">${esc(f.type)}</span>
                ${f.default !== undefined ? ` = ${JSON.stringify(f.default)}` : ''}
            </div>`;
        }
        html += '</div>';
        container.innerHTML = html;
    });

    $('#btn-publish').addEventListener('click', function () {
        const eventType = $('#event-type-select').value;
        const resultEl = $('#publish-result');

        if (!eventType) {
            resultEl.textContent = '请选择事件类型';
            resultEl.className = 'publish-result error';
            return;
        }

        let params;
        try {
            params = JSON.parse($('#event-params').value);
        } catch (e) {
            resultEl.textContent = 'JSON 解析错误: ' + e.message;
            resultEl.className = 'publish-result error';
            return;
        }

        publishEvent(eventType, params)
            .then(d => {
                if (d.status === 'ok') {
                    resultEl.textContent = '✓ 发布成功: ' + eventType;
                    resultEl.className = 'publish-result success';
                } else {
                    resultEl.textContent = '✗ ' + (d.error || '未知错误');
                    resultEl.className = 'publish-result error';
                }
            })
            .catch(e => {
                resultEl.textContent = '请求失败: ' + e.message;
                resultEl.className = 'publish-result error';
            });
    });

    // ============ Chassis Control ============

    const speedSlider = $('#speed-slider');
    const savedSpeed = localStorage.getItem('ac_fs32_speed');
    if (savedSpeed) {
        speedSlider.value = savedSpeed;
        setText('#speed-val', parseFloat(savedSpeed).toFixed(2));
    }

    speedSlider.addEventListener('input', function () {
        setText('#speed-val', parseFloat(this.value).toFixed(2));
        localStorage.setItem('ac_fs32_speed', this.value);
    });

    function getSpeed() { return parseFloat(speedSlider.value); }

    $('#btn-forward').addEventListener('click', () =>
        publishEvent('ChassisMoveEvent', { linear_speed: getSpeed(), steering_angle: 0 }));
    $('#btn-backward').addEventListener('click', () =>
        publishEvent('ChassisMoveEvent', { linear_speed: -getSpeed(), steering_angle: 0 }));
    $('#btn-left').addEventListener('click', () =>
        publishEvent('ChassisMoveEvent', { linear_speed: getSpeed() * 0.5, steering_angle: 20 }));
    $('#btn-right').addEventListener('click', () =>
        publishEvent('ChassisMoveEvent', { linear_speed: getSpeed() * 0.5, steering_angle: -20 }));
    $('#btn-stop').addEventListener('click', () =>
        publishEvent('ChassisStopEvent', {}));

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
        emergency_stop: { event_type: 'ChassisStopEvent', params: {} },
        follow_person: { event_type: 'FollowStartEvent', params: { target_type: 'person' } },
        stop_follow: { event_type: 'FollowStopEvent', params: { reason: 'manual' } },
        track_red: { event_type: 'TrackingStartEvent', params: { color: 'red' } },
        track_green: { event_type: 'TrackingStartEvent', params: { color: 'green' } },
        stop_track: { event_type: 'TrackingStopEvent', params: {} },
    };

    // ============ Module Control ============

    function moduleCtl(action, name) {
        moduleAction(action, name).then(d => {
            if (d.status === 'ok') {
                // Refresh modules list after short delay
                setTimeout(() => {
                    fetch('/api/modules').then(r => r.json()).then(renderModulesGrid).catch(() => {});
                }, 500);
            } else {
                alert('操作失败: ' + (d.error || d.message || '未知错误'));
            }
        }).catch(e => alert('请求失败: ' + e.message));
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
    };

    // ============ Start ============
    connectWebSocket();

})();
