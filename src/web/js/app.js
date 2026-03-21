/**
 * AC_FS32 Monitor -- Frontend Application v7.0
 * Modern light/dark theme with comprehensive system visibility
 *
 * v7.0 Changes:
 *   - Dark theme toggle with localStorage persistence
 *   - Offline banner with reconnect status
 *   - Event stream: pause/resume, filter debounce, source matching, dedup
 *   - Event statistics dashboard with mini bar chart
 *   - Topology: viewBox responsive SVG, hover highlight, tooltip, legend
 *   - States: grouped by module prefix, export/copy, value search
 *   - Keyboard shortcuts (Alt+N pages, Escape close, / focus filter)
 *   - URL hash routing with browser back/forward support
 *   - Hardware page refresh, export events/state functions
 *   - Workflow DAG: viewBox responsive SVG, hover tooltip
 *
 * v6.0 Changes:
 *   - Modern light theme (replaces dark glassmorphic)
 *   - Registry page (ConfigManager + ModelManager)
 *   - Enhanced modules: show all 26 modules (enabled + disabled)
 *   - Subscriber relationships organized by MODULE
 *   - Error event highlighting in event stream
 *   - Dashboard: module count, model count metrics
 *
 * v5.0 Changes:
 *   - Event topology page (SVG module-event flow graph)
 *   - Workflow panel (list, DAG visualization, execute/abort)
 *   - Enhanced event type selector (category groups, search filter)
 *   - Enhanced form fields (descriptions, ranges, required markers)
 *   - Event detail inspector modal (click event -> full details)
 *   - Workflow API integration (REST + WS)
 *
 * v4.0 Changes:
 *   - Toast notification system (replaces console.warn/alert)
 *   - Exponential backoff WebSocket reconnection
 *   - Loading states for API calls
 *   - Confirmation dialogs for destructive actions
 *   - Form validation for event publisher
 *   - WebSocket heartbeat (ping/pong)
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
    let eventFlowData = null;
    let workflowList = [];
    let selectedWorkflowId = null;
    let currentEventDetail = null;
    let subscribersByModule = null;
    let configsData = null;
    let modelsData = null;
    let eventsPaused = false;
    let eventsPausedBuffer = [];
    let seenEventIds = new Set();
    let filterDebounceTimer = null;
    let eventStatsData = null;
    let currentPage = 'dashboard';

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
        toast.className = 'toast ' + type;
        toast.innerHTML = '<span class="toast-icon">' + (icons[type] || '') + '</span>' +
            '<span class="toast-body">' + esc(message) + '</span>';
        toast.addEventListener('click', function () { removeToast(toast); });
        container.appendChild(toast);
        setTimeout(function () { removeToast(toast); }, duration);
    }

    function removeToast(el) {
        if (!el || !el.parentNode) return;
        el.classList.add('removing');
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
            // Show brief reconnected message then hide offline banner
            var banner = $('#offline-banner');
            if (banner && wsReconnectCount > 0) {
                banner.className = 'offline-banner reconnected';
                banner.style.display = 'flex';
                banner.querySelector('#offline-retry').textContent = '已重连';
                setTimeout(function () { banner.style.display = 'none'; banner.className = 'offline-banner'; }, 2000);
            } else if (banner) {
                banner.style.display = 'none';
            }
            wsReconnectCount = 0;
            fetchEventTypes();
            fetchHalStatus();
            fetchWorkflows();
            fetchSubscribersByModule();
            fetchConfigs();
            fetchModels();
            fetchEventStats();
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
            // Show offline banner
            var banner = $('#offline-banner');
            if (banner) {
                banner.className = 'offline-banner';
                banner.style.display = 'flex';
                banner.querySelector('#offline-retry').textContent = '重连中... (#' + wsReconnectCount + ')';
            }
            var retryLabel = $('#ws-status');
            if (retryLabel) {
                var badge = retryLabel.querySelector('.ws-retry-badge');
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

    function fetchSubscribersByModule() {
        fetch('/api/subscribers_by_module')
            .then(r => r.json())
            .then(data => {
                subscribersByModule = data.modules || {};
                renderSubscribersByModule();
            })
            .catch(() => {});
    }

    function fetchConfigs() {
        fetch('/api/configs')
            .then(r => r.json())
            .then(data => {
                configsData = data.configs || [];
                renderConfigs();
            })
            .catch(() => {});
    }

    function fetchModels() {
        fetch('/api/models')
            .then(r => r.json())
            .then(data => {
                modelsData = data.models || [];
                renderModels();
            })
            .catch(() => {});
    }

    // ============ Navigation ============

    function switchPage(name) {
        currentPage = name;
        $$('.nav-item').forEach(n => n.classList.remove('active'));
        $$('.page').forEach(p => p.classList.remove('active'));
        var navItem = document.querySelector('.nav-item[data-page="' + name + '"]');
        if (navItem) navItem.classList.add('active');
        var page = $('#page-' + name);
        if (page) page.classList.add('active');

        // Update hash without triggering hashchange
        if (location.hash !== '#' + name) {
            history.pushState(null, '', '#' + name);
        }

        // Refresh page-specific data
        if (name === 'hardware') fetchHalStatus();
        if (name === 'pipeline') refreshPipeline();
        if (name === 'eventflow') refreshEventFlow();
        if (name === 'workflows') fetchWorkflows();
        if (name === 'registry') { fetchConfigs(); fetchModels(); }
        if (name === 'modules') { fetch('/api/modules').then(r => r.json()).then(renderModulesGrid).catch(() => {}); }
        if (name === 'events') fetchSubscribersByModule();
        if (name === 'dashboard') fetchEventStats();
    }

    $$('.nav-item').forEach(function (item) {
        item.addEventListener('click', function () {
            switchPage(item.dataset.page);
        });
    });

    // Hash routing
    window.addEventListener('hashchange', function () {
        var hash = location.hash.replace('#', '');
        if (hash && hash !== currentPage) {
            switchPage(hash);
        }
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

        // Module and Model counts
        if (modelsData) {
            setText('#m-models', modelsData.length);
        }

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
            const evtType = (e.type || '').toLowerCase();
            let itemClass = 'event-item';
            if (evtType.indexOf('error') !== -1 || evtType.indexOf('fatal') !== -1) {
                itemClass += ' error-event';
            } else if (evtType.indexOf('started') !== -1 || evtType.indexOf('stopped') !== -1) {
                itemClass += ' lifecycle-event';
            }
            html += `<div class="${itemClass}">
                <span class="event-time">${formatTime(e.timestamp)}</span>
                <span class="event-badge">${esc(e.type)}</span>
                <span class="event-source">${esc(e.source || '')}</span>
            </div>`;
        }
        container.innerHTML = html || '<div class="empty-state">暂无事件</div>';
    }

    // ============ Real-time Event Stream ============

    function onRealtimeEvent(eventData) {
        // Dedup by event_id
        if (eventData.event_id && seenEventIds.has(eventData.event_id)) return;
        if (eventData.event_id) {
            seenEventIds.add(eventData.event_id);
            // Limit set size
            if (seenEventIds.size > MAX_EVENT_STREAM * 2) {
                var iter = seenEventIds.values();
                for (var i = 0; i < MAX_EVENT_STREAM; i++) iter.next();
                // Rebuild set with recent half
                var newSet = new Set();
                var val = iter.next();
                while (!val.done) { newSet.add(val.value); val = iter.next(); }
                seenEventIds = newSet;
            }
        }

        eventStream.push(eventData);
        if (eventStream.length > MAX_EVENT_STREAM) {
            eventStream = eventStream.slice(-MAX_EVENT_STREAM);
        }

        if (eventsPaused) {
            eventsPausedBuffer.push(eventData);
        } else {
            appendEventToStream(eventData);
        }
    }

    function appendEventToStream(e) {
        const container = $('#event-stream');
        const filter = ($('#event-filter').value || '').toLowerCase();

        if (filter && e.type.toLowerCase().indexOf(filter) === -1 &&
            (e.source || '').toLowerCase().indexOf(filter) === -1) return;

        // Remove empty state
        const empty = container.querySelector('.empty-state');
        if (empty) empty.remove();

        const handlers = (e.handlers || []).join(', ');
        const detail = buildEventDetail(e);

        const div = document.createElement('div');
        const evtType = (e.type || '').toLowerCase();
        let extraClass = '';
        if (evtType.indexOf('error') !== -1 || evtType.indexOf('fatal') !== -1) {
            extraClass = ' error-event';
        } else if (evtType.indexOf('started') !== -1 || evtType.indexOf('stopped') !== -1 || evtType.indexOf('lifecycle') !== -1) {
            extraClass = ' lifecycle-event';
        }
        div.className = 'event-item clickable' + extraClass;
        div.innerHTML = `
            <span class="event-time">${formatTime(e.timestamp)}</span>
            <div style="flex:1">
                <span class="event-badge">${esc(e.type)}</span>
                <span class="event-source">${esc(e.source || '')}</span>
                ${detail ? `<div class="event-detail">${esc(detail)}</div>` : ''}
                ${handlers ? `<div class="event-handlers">-> ${esc(handlers)}</div>` : ''}
            </div>
        `;
        // Click to open detail modal
        div.addEventListener('click', function () {
            showEventDetail(e);
        });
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
        var self = this;
        clearTimeout(filterDebounceTimer);
        filterDebounceTimer = setTimeout(function () {
            var container = $('#event-stream');
            container.innerHTML = '';
            var filter = self.value.toLowerCase();
            var filtered = filter
                ? eventStream.filter(function (e) {
                    return e.type.toLowerCase().indexOf(filter) !== -1 ||
                        (e.source || '').toLowerCase().indexOf(filter) !== -1;
                })
                : eventStream;
            if (filtered.length === 0) {
                container.innerHTML = '<div class="empty-state">无匹配事件</div>';
                return;
            }
            filtered.forEach(function (e) { appendEventToStream(e); });
        }, 300);
    });

    // Pause/resume event stream
    var pauseBtn = $('#btn-pause-events');
    if (pauseBtn) {
        pauseBtn.addEventListener('click', function () {
            eventsPaused = !eventsPaused;
            pauseBtn.classList.toggle('paused', eventsPaused);
            pauseBtn.textContent = eventsPaused ? '▶ 继续' : '⏸ 暂停';
            if (!eventsPaused) {
                // Flush buffered events
                eventsPausedBuffer.forEach(function (e) { appendEventToStream(e); });
                eventsPausedBuffer = [];
            }
        });
    }

    // ============ Enhanced Subscribers (By Module) ============

    function renderSubscribers(subs) {
        // Keep basic subscriber data for backward compatibility
        // Real rendering is done by renderSubscribersByModule()
        if (!subscribersByModule) {
            fetchSubscribersByModule();
        }
    }

    function renderSubscribersByModule() {
        const container = $('#event-subscribers');
        const countBadge = $('#subscriber-count');

        if (!subscribersByModule || Object.keys(subscribersByModule).length === 0) {
            if (countBadge) countBadge.textContent = '0';
            container.innerHTML = '<div class="empty-state">无订阅数据</div>';
            return;
        }

        const moduleNames = Object.keys(subscribersByModule).sort();
        if (countBadge) countBadge.textContent = moduleNames.length;

        let html = '';
        for (const modName of moduleNames) {
            const mod = subscribersByModule[modName];
            const subs = mod.subscriptions || [];
            html += '<div class="subscriber-group">';
            html += '<div class="subscriber-group-header">';
            html += '<span>' + esc(modName) + '</span>';
            html += '<span class="count">' + subs.length + ' 个事件</span>';
            html += '</div>';
            for (const sub of subs) {
                html += '<div class="subscriber-event">' + esc(sub.event) + '</div>';
            }
            html += '</div>';
        }
        container.innerHTML = html;
    }

    // ============ States ============

    function renderStates(states) {
        const container = $('#states-list');
        const filter = ($('#state-filter').value || '').toLowerCase();
        const keys = Object.keys(states).sort();

        // Group by module prefix
        var groups = {};
        for (var i = 0; i < keys.length; i++) {
            var k = keys[i];
            var v = states[k];
            var display = typeof v === 'object' ? JSON.stringify(v) : String(v);
            // Filter on both key and value
            if (filter && k.toLowerCase().indexOf(filter) === -1 &&
                display.toLowerCase().indexOf(filter) === -1) continue;
            var prefix = k.indexOf('.') !== -1 ? k.substring(0, k.indexOf('.')) : '_ungrouped';
            if (!groups[prefix]) groups[prefix] = [];
            groups[prefix].push({ key: k, value: display });
        }

        var groupNames = Object.keys(groups).sort();
        if (groupNames.length === 0) {
            container.innerHTML = '<div class="empty-state">无状态数据</div>';
            return;
        }

        var html = '';
        for (var g = 0; g < groupNames.length; g++) {
            var gn = groupNames[g];
            var items = groups[gn];
            html += '<div class="state-group">';
            html += '<div class="state-group-header" onclick="this.parentElement.classList.toggle(\'collapsed\')">';
            html += '<span>' + esc(gn) + ' (' + items.length + ')</span>';
            html += '</div>';
            html += '<div class="state-group-items">';
            for (var j = 0; j < items.length; j++) {
                html += '<div class="state-row">';
                html += '<span class="state-key">' + esc(items[j].key) + '</span>';
                html += '<span class="state-value">' + esc(items[j].value) + '</span>';
                html += '</div>';
            }
            html += '</div></div>';
        }
        container.innerHTML = html;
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

    // ============ Modules (Enhanced - All 26 modules) ============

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
        const moduleNames = Object.keys(modules);
        const totalCount = moduleNames.length + disabled.length;
        const enabledCount = moduleNames.length;

        // Update modules summary
        const summary = $('#modules-summary');
        if (summary) {
            summary.textContent = `${enabledCount} 启用 / ${totalCount} 总计`;
        }

        // Update dashboard metric
        setText('#m-modules', enabledCount + '/' + totalCount);

        let html = '';

        // Enabled modules
        for (const name of moduleNames) {
            const m = modules[name];
            const running = m.running;
            const statusClass = running ? 'running' : 'stopped';
            const statusText = running ? '● 运行中' : '○ 已停止';
            const autoStart = m.auto_start ? '自启动' : '';
            const subsEvents = m.events_subscribed || [];

            html += `<div class="module-card">
                <div class="module-card-header">
                    <span class="module-name">${esc(name)}</span>
                    <span class="module-status ${statusClass}">${statusText}</span>
                </div>
                <div class="module-class">${esc(m.class || '')} ${autoStart ? '<span class="auto-start-badge">自启</span>' : ''}</div>`;

            // Subscribed events tags
            if (subsEvents.length > 0) {
                html += '<div class="module-events">';
                const showMax = 5;
                for (let i = 0; i < Math.min(subsEvents.length, showMax); i++) {
                    html += `<span class="event-tag">${esc(subsEvents[i])}</span>`;
                }
                if (subsEvents.length > showMax) {
                    html += `<span class="event-tag more">+${subsEvents.length - showMax}</span>`;
                }
                html += '</div>';
            }

            html += `<div class="module-actions">
                    <button class="btn btn-sm btn-success" onclick="AC.moduleCtl('start','${esc(name)}')" ${running ? 'disabled' : ''}>启动</button>
                    <button class="btn btn-sm btn-danger" onclick="AC.moduleCtl('stop','${esc(name)}')" ${!running ? 'disabled' : ''}>停止</button>
                    <button class="btn btn-sm btn-warning" onclick="AC.moduleCtl('reload','${esc(name)}')">重载</button>
                </div>
            </div>`;
        }

        // Disabled modules
        for (const name of disabled) {
            html += `<div class="module-card disabled">
                <div class="module-card-header">
                    <span class="module-name">${esc(name)}</span>
                    <span class="module-status disabled">◌ 已禁用</span>
                </div>
                <div class="module-class">未加载</div>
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
                var reason = d.error || d.reason || d.message || '不可用';
                html += '<div class="empty-state" style="padding:8px">' + esc(reason) + '</div>';
            }

            html += '</div></div>';
        }
        container.innerHTML = html || '<div class="empty-state">无硬件数据</div>';
    }

    // ============ Registry Page ============

    function renderConfigs() {
        const container = $('#configs-grid');
        if (!container || !configsData) return;

        if (configsData.length === 0) {
            container.innerHTML = '<div class="empty-state">无配置数据</div>';
            return;
        }

        let html = '';
        for (const cfg of configsData) {
            html += `<div class="registry-card">
                <div class="registry-card-header">
                    <span class="registry-card-title">${esc(cfg.name)}</span>
                    <span class="registry-card-badge">${esc(cfg.version || '-')}</span>
                </div>
                <div class="registry-card-body">
                    <div class="registry-stat"><span>字段数</span><span>${cfg.keys || 0}</span></div>
                    <div class="registry-stat"><span>大小</span><span>${cfg.size || '-'}</span></div>
                </div>
            </div>`;
        }
        container.innerHTML = html;
    }

    function renderModels() {
        const container = $('#models-grid');
        if (!container || !modelsData) return;

        if (modelsData.length === 0) {
            container.innerHTML = '<div class="empty-state">无模型数据</div>';
            return;
        }

        let html = '';
        for (const model of modelsData) {
            const verified = model.verified;
            const statusClass = verified ? 'verified' : 'unverified';
            const statusText = verified ? '✓ 已验证' : '✗ 未验证';
            html += `<div class="registry-card">
                <div class="registry-card-header">
                    <span class="registry-card-title">${esc(model.name)}</span>
                    <span class="registry-card-badge ${statusClass}">${statusText}</span>
                </div>
                <div class="registry-card-body">
                    <div class="registry-stat"><span>默认大小</span><span>${esc(model.default_size || '-')}</span></div>
                    <div class="registry-stat"><span>可用大小</span><span>${esc((model.supported_sizes || []).join(', ') || '-')}</span></div>
                    <div class="registry-stat"><span>目录</span><span title="${esc(model.directory || '')}">${esc((model.directory || '').split('/').pop() || '-')}</span></div>
                </div>
            </div>`;
        }
        container.innerHTML = html;
    }

    function refreshRegistry() {
        fetchConfigs();
        fetchModels();
    }

    // Setup registry tab switching
    function initRegistryTabs() {
        const tabBtns = document.querySelectorAll('.registry-tabs .tab-btn');
        tabBtns.forEach(function (btn) {
            btn.addEventListener('click', function () {
                tabBtns.forEach(function (b) { b.classList.remove('active'); });
                btn.classList.add('active');
                const target = btn.dataset.tab;
                document.querySelectorAll('.tab-content').forEach(function (tc) {
                    tc.classList.toggle('active', tc.id === target);
                });
            });
        });
    }

    // ============ Form-Based Event Publisher ============

    function renderEventTypeSelect(filter) {
        const select = $('#event-type-select');
        const countBadge = $('#event-type-count');
        if (!eventTypes || eventTypes.length === 0) {
            select.innerHTML = '<option value="">无可用事件类型</option>';
            if (countBadge) countBadge.textContent = '0';
            return;
        }

        filter = (filter || '').toLowerCase();
        var filtered = eventTypes;
        if (filter) {
            filtered = eventTypes.filter(function (et) {
                return et.name.toLowerCase().indexOf(filter) >= 0 ||
                    (et.category || '').toLowerCase().indexOf(filter) >= 0 ||
                    (et.description || '').toLowerCase().indexOf(filter) >= 0;
            });
        }
        if (countBadge) countBadge.textContent = String(filtered.length);

        // Group by category
        var groups = {};
        var categoryLabels = {
            lifecycle: '生命周期', hardware: '硬件', error: '错误',
            workflow: '工作流', behavior: '行为', ai: 'AI/语音',
            vision: '视觉', navigation: '导航', interaction: '交互',
            general: '通用'
        };
        for (var i = 0; i < filtered.length; i++) {
            var cat = filtered[i].category || 'general';
            if (!groups[cat]) groups[cat] = [];
            groups[cat].push(filtered[i]);
        }

        var html = '<option value="">选择事件类型...</option>';
        var sortedCats = Object.keys(groups).sort();
        for (var c = 0; c < sortedCats.length; c++) {
            var cat = sortedCats[c];
            var label = categoryLabels[cat] || cat;
            html += '<optgroup label="' + esc(label) + '">';
            for (var j = 0; j < groups[cat].length; j++) {
                var et = groups[cat][j];
                var sub = et.has_subscribers ? '' : ' (无订阅者)';
                html += '<option value="' + esc(et.name) + '">' + esc(et.name) + sub + '</option>';
            }
            html += '</optgroup>';
        }
        select.innerHTML = html;
    }

    // Search filter for event types
    var searchEl = $('#event-type-search');
    if (searchEl) {
        searchEl.addEventListener('input', function () {
            renderEventTypeSelect(this.value);
        });
    }

    $('#event-type-select').addEventListener('change', function () {
        const name = this.value;
        const container = $('#event-fields-container');
        const infoEl = $('#event-type-info');

        if (!name || !eventTypes) {
            container.innerHTML = '';
            if (infoEl) infoEl.innerHTML = '';
            return;
        }

        const et = eventTypes.find(t => t.name === name);
        if (!et) {
            container.innerHTML = '';
            if (infoEl) infoEl.innerHTML = '';
            return;
        }

        // Show event type info card
        if (infoEl) {
            var infoHtml = '<div class="event-info-card">';
            infoHtml += '<div class="event-info-name">' + esc(et.name) + '</div>';
            if (et.description) {
                infoHtml += '<div class="event-info-desc">' + esc(et.description) + '</div>';
            }
            infoHtml += '<div class="event-info-meta">';
            infoHtml += '<span class="badge badge-' + (et.category || 'general') + '">' + esc(et.category || 'general') + '</span>';
            if (et.subscriber_count > 0) {
                infoHtml += ' <span class="badge">' + et.subscriber_count + ' 个订阅者</span>';
            }
            if (et.parents && et.parents.length > 0) {
                infoHtml += ' <span class="event-info-parents">继承: ' + et.parents.map(esc).join(' > ') + '</span>';
            }
            infoHtml += '</div></div>';
            infoEl.innerHTML = infoHtml;
        }

        if (et.fields.length === 0) {
            container.innerHTML = '<div class="empty-state" style="padding:8px;font-size:12px">此事件无参数字段</div>';
            return;
        }

        // Build enhanced form fields
        let html = '';
        for (const f of et.fields) {
            const id = `field-${f.name}`;
            const defaultVal = f.default !== undefined ? f.default : getTypeDefault(f.type);
            var reqMark = f.required ? ' <span class="required-mark">*</span>' : '';

            html += '<div class="form-group">';
            html += '<label>' + esc(f.name) + reqMark +
                ' <span class="field-type">' + esc(f.type) + '</span>';
            if (f.raw_type && f.raw_type !== f.type) {
                html += ' <span class="field-raw-type">(' + esc(f.raw_type) + ')</span>';
            }
            html += '</label>';

            if (f.description) {
                html += '<div class="field-description">' + esc(f.description) + '</div>';
            }

            if (f.type === 'bool') {
                html += '<label class="toggle-label compact">' +
                    '<input type="checkbox" id="' + id + '" data-field="' + esc(f.name) +
                    '" data-type="bool"' + (defaultVal ? ' checked' : '') + '>' +
                    '<span>' + (defaultVal ? '开启' : '关闭') + '</span></label>';
            } else if (f.type === 'float' || f.type === 'int') {
                var step = f.step || (f.type === 'float' ? '0.01' : '1');
                var minAttr = f.min !== undefined ? ' min="' + f.min + '"' : '';
                var maxAttr = f.max !== undefined ? ' max="' + f.max + '"' : '';
                html += '<input type="number" id="' + id + '" class="form-input" step="' + step + '"' +
                    minAttr + maxAttr +
                    ' data-field="' + esc(f.name) + '" data-type="' + f.type + '"' +
                    ' value="' + defaultVal + '" placeholder="' + f.type + '">';
                if (f.min !== undefined || f.max !== undefined) {
                    html += '<div class="field-range">范围: ' +
                        (f.min !== undefined ? f.min : '-inf') + ' ~ ' +
                        (f.max !== undefined ? f.max : '+inf') + '</div>';
                }
            } else if (f.type === 'list' || f.type === 'dict') {
                var displayVal = typeof defaultVal === 'object' ? JSON.stringify(defaultVal, null, 2) : String(defaultVal);
                html += '<textarea id="' + id + '" class="form-textarea" rows="2"' +
                    ' data-field="' + esc(f.name) + '" data-type="' + f.type + '"' +
                    ' placeholder="' + f.type + ' (JSON)">' + esc(displayVal) + '</textarea>';
            } else {
                html += '<input type="text" id="' + id + '" class="form-input"' +
                    ' data-field="' + esc(f.name) + '" data-type="' + f.type + '"' +
                    ' value="' + esc(String(defaultVal)) + '" placeholder="' + f.type + '">';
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

    // ============ Event Detail Modal ============

    function showEventDetail(eventData) {
        currentEventDetail = eventData;
        var modal = $('#event-detail-modal');
        var title = $('#event-detail-title');
        var body = $('#event-detail-body');

        title.textContent = eventData.type || 'Event';

        var html = '<table class="detail-table">';
        html += '<tr><td class="detail-key">类型</td><td>' + esc(eventData.type || '') + '</td></tr>';
        html += '<tr><td class="detail-key">来源</td><td>' + esc(eventData.source || '') + '</td></tr>';
        html += '<tr><td class="detail-key">时间</td><td>' + formatTime(eventData.timestamp) + '</td></tr>';
        html += '<tr><td class="detail-key">事件ID</td><td class="mono">' + esc(eventData.event_id || '') + '</td></tr>';

        if (eventData.handlers && eventData.handlers.length > 0) {
            html += '<tr><td class="detail-key">处理器</td><td>' +
                eventData.handlers.map(esc).join(', ') + '</td></tr>';
        }

        var skip = ['timestamp', 'type', 'source', 'event_id', 'handlers'];
        for (var key in eventData) {
            if (skip.indexOf(key) >= 0) continue;
            var val = eventData[key];
            var displayVal = typeof val === 'object' ? JSON.stringify(val, null, 2) : String(val);
            html += '<tr><td class="detail-key">' + esc(key) + '</td><td>';
            if (typeof val === 'object') {
                html += '<pre class="detail-json">' + esc(displayVal) + '</pre>';
            } else {
                html += esc(displayVal);
            }
            html += '</td></tr>';
        }
        html += '</table>';
        body.innerHTML = html;
        modal.style.display = 'flex';
    }

    // ============ Event Flow Topology ============

    function refreshEventFlow() {
        fetch('/api/event_flow')
            .then(function (r) { return r.json(); })
            .then(function (data) {
                eventFlowData = data;
                renderEventFlowGraph(data);
                renderFlowLists(data);
            })
            .catch(function (e) {
                showToast('获取事件流图失败: ' + e.message, 'warning');
            });
    }

    function renderEventFlowGraph(data) {
        var svg = $('#event-flow-svg');
        var emptyEl = $('#event-flow-empty');
        if (!data || !data.modules || data.modules.length === 0) {
            if (emptyEl) emptyEl.style.display = '';
            svg.innerHTML = '';
            return;
        }
        if (emptyEl) emptyEl.style.display = 'none';

        var modules = data.modules || [];
        var edges = data.edges || [];

        // Layout: arrange modules in a grid
        var cols = Math.ceil(Math.sqrt(modules.length));
        var boxW = 180, boxH = 58, padX = 230, padY = 100, marginX = 50, marginY = 50;
        var svgW = marginX * 2 + cols * padX;
        var rows = Math.ceil(modules.length / cols);
        var svgH = marginY * 2 + rows * padY + 100;

        // Use viewBox for responsive SVG
        svg.removeAttribute('width');
        svg.removeAttribute('height');
        svg.setAttribute('viewBox', '0 0 ' + svgW + ' ' + svgH);
        svg.style.width = '100%';
        svg.style.maxHeight = (svgH + 40) + 'px';

        var positions = {};
        var moduleEdgeMap = {}; // module name -> list of edge indices
        var svgContent = '<defs>';
        svgContent += '<marker id="arrow" markerWidth="10" markerHeight="7" refX="10" refY="3.5" orient="auto">';
        svgContent += '<polygon points="0 0, 10 3.5, 0 7" fill="#64748b" />';
        svgContent += '</marker></defs>';

        // Count events per module
        var moduleEventCount = {};
        for (var ei = 0; ei < edges.length; ei++) {
            moduleEventCount[edges[ei].source] = (moduleEventCount[edges[ei].source] || 0) + 1;
            moduleEventCount[edges[ei].target] = (moduleEventCount[edges[ei].target] || 0) + 1;
        }

        // Position modules
        for (var i = 0; i < modules.length; i++) {
            var row = Math.floor(i / cols);
            var col = i % cols;
            var x = marginX + col * padX;
            var y = marginY + row * padY;
            positions[modules[i].name] = { x: x + boxW / 2, y: y + boxH / 2, bx: x, by: y };

            var statusColor = '#ffffff';
            var borderColor = '#cbd5e1';
            if (modules[i].status === 'running') { statusColor = '#ecfdf5'; borderColor = '#10b981'; }
            else if (modules[i].status === 'core') { statusColor = '#eef2ff'; borderColor = '#818cf8'; }

            svgContent += '<g class="topo-node" data-module="' + esc(modules[i].name) + '">';
            svgContent += '<rect x="' + x + '" y="' + y + '" width="' + boxW + '" height="' + boxH +
                '" rx="8" fill="' + statusColor + '" stroke="' + borderColor + '" stroke-width="1.5"/>';

            var label = modules[i].name;
            if (label.length > 18) label = label.substring(0, 16) + '..';
            svgContent += '<text x="' + (x + boxW / 2) + '" y="' + (y + boxH / 2 + 5) +
                '" text-anchor="middle" fill="#1e293b" font-size="14" font-family="sans-serif" font-weight="500">' +
                esc(label) + '</text>';
            svgContent += '</g>';
        }

        // Draw edges
        var edgeOffsets = {};
        for (var e = 0; e < edges.length; e++) {
            var edge = edges[e];
            var from = positions[edge.source];
            var to = positions[edge.target];
            if (!from || !to || edge.source === edge.target) continue;

            // Track edges per module
            if (!moduleEdgeMap[edge.source]) moduleEdgeMap[edge.source] = [];
            moduleEdgeMap[edge.source].push(e);
            if (!moduleEdgeMap[edge.target]) moduleEdgeMap[edge.target] = [];
            moduleEdgeMap[edge.target].push(e);

            var edgeKey = edge.source + '->' + edge.target;
            edgeOffsets[edgeKey] = (edgeOffsets[edgeKey] || 0) + 1;
            var offset = (edgeOffsets[edgeKey] - 1) * 12;

            var midX = (from.x + to.x) / 2 + offset;
            var midY = (from.y + to.y) / 2 - 20 - offset;

            svgContent += '<g class="topo-edge" data-edge-idx="' + e + '" data-source="' + esc(edge.source) + '" data-target="' + esc(edge.target) + '">';
            svgContent += '<path d="M' + from.x + ',' + from.y + ' Q' + midX + ',' + midY +
                ' ' + to.x + ',' + to.y + '" fill="none" stroke="#94a3b8" stroke-width="1" marker-end="url(#arrow)"/>';

            // Edge label (event type)
            var labelX = midX;
            var labelY = midY - 6;
            var eventLabel = edge.event_type;
            if (eventLabel.length > 22) eventLabel = eventLabel.substring(0, 20) + '..';
            svgContent += '<text x="' + labelX + '" y="' + labelY +
                '" text-anchor="middle" fill="#64748b" font-size="11" font-family="sans-serif">' +
                esc(eventLabel) + '</text>';
            svgContent += '</g>';
        }

        // Legend
        svgContent += '<g transform="translate(' + marginX + ',' + (svgH - 35) + ')">';
        svgContent += '<rect x="0" y="0" width="14" height="14" rx="3" fill="#ecfdf5" stroke="#10b981" stroke-width="1"/>';
        svgContent += '<text x="18" y="12" font-size="13" fill="#64748b">运行中</text>';
        svgContent += '<rect x="80" y="0" width="14" height="14" rx="3" fill="#eef2ff" stroke="#818cf8" stroke-width="1"/>';
        svgContent += '<text x="98" y="12" font-size="13" fill="#64748b">核心</text>';
        svgContent += '<rect x="140" y="0" width="14" height="14" rx="3" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>';
        svgContent += '<text x="158" y="12" font-size="13" fill="#64748b">其他</text>';
        svgContent += '</g>';

        svg.innerHTML = svgContent;

        // Add hover interactions
        var container = $('#event-flow-container');
        var tooltip = container.querySelector('.topo-tooltip');
        if (!tooltip) {
            tooltip = document.createElement('div');
            tooltip.className = 'topo-tooltip';
            tooltip.style.display = 'none';
            container.appendChild(tooltip);
        }

        svg.querySelectorAll('.topo-node').forEach(function (node) {
            node.style.cursor = 'pointer';
            node.addEventListener('mouseenter', function (evt) {
                var modName = node.dataset.module;
                var evtCount = moduleEventCount[modName] || 0;
                // Highlight connected edges, dim others
                svg.querySelectorAll('.topo-edge').forEach(function (edgeEl) {
                    if (edgeEl.dataset.source === modName || edgeEl.dataset.target === modName) {
                        edgeEl.style.opacity = '1';
                        var pathEl = edgeEl.querySelector('path');
                        if (pathEl) { pathEl.setAttribute('stroke', '#4361ee'); pathEl.setAttribute('stroke-width', '2'); }
                    } else {
                        edgeEl.style.opacity = '0.15';
                    }
                });
                // Show tooltip
                tooltip.textContent = modName + ' (' + evtCount + ' 条边)';
                tooltip.style.display = '';
                var rect = container.getBoundingClientRect();
                tooltip.style.left = (evt.clientX - rect.left + 12) + 'px';
                tooltip.style.top = (evt.clientY - rect.top - 30) + 'px';
            });
            node.addEventListener('mousemove', function (evt) {
                var rect = container.getBoundingClientRect();
                tooltip.style.left = (evt.clientX - rect.left + 12) + 'px';
                tooltip.style.top = (evt.clientY - rect.top - 30) + 'px';
            });
            node.addEventListener('mouseleave', function () {
                svg.querySelectorAll('.topo-edge').forEach(function (edgeEl) {
                    edgeEl.style.opacity = '1';
                    var pathEl = edgeEl.querySelector('path');
                    if (pathEl) { pathEl.setAttribute('stroke', '#94a3b8'); pathEl.setAttribute('stroke-width', '1'); }
                });
                tooltip.style.display = 'none';
            });
        });
    }

    function renderFlowLists(data) {
        var modulesList = $('#flow-modules-list');
        var eventsStats = $('#flow-events-stats');

        if (data.modules && data.modules.length > 0) {
            var html = '';
            for (var i = 0; i < data.modules.length; i++) {
                var m = data.modules[i];
                var statusClass = m.status === 'running' ? 'status-running' :
                    (m.status === 'core' ? 'status-core' : 'status-unknown');
                html += '<div class="flow-module-item">';
                html += '<span class="flow-status-dot ' + statusClass + '"></span>';
                html += '<span class="flow-module-name">' + esc(m.name) + '</span>';
                html += '<span class="flow-module-stats">';
                html += 'pub:' + (m.events_published || []).length +
                    ' sub:' + (m.events_subscribed || []).length;
                html += '</span></div>';
            }
            modulesList.innerHTML = html;
        }

        if (data.events && data.events.length > 0) {
            var html2 = '';
            var sorted = data.events.slice().sort(function (a, b) {
                return (b.subscriber_count || 0) - (a.subscriber_count || 0);
            });
            for (var j = 0; j < sorted.length; j++) {
                var ev = sorted[j];
                html2 += '<div class="flow-event-item">';
                html2 += '<span class="badge badge-' + (ev.category || 'general') + '">' +
                    esc(ev.category || '') + '</span> ';
                html2 += '<span>' + esc(ev.name) + '</span>';
                html2 += '<span class="flow-event-subs">' + ev.subscriber_count + ' subs</span>';
                html2 += '</div>';
            }
            eventsStats.innerHTML = html2;
        }
    }

    // ============ Workflow Panel ============

    function fetchWorkflows() {
        fetch('/api/workflows')
            .then(function (r) { return r.json(); })
            .then(function (data) {
                workflowList = data.workflows || [];
                renderWorkflowList();
            })
            .catch(function (e) {
                showToast('获取工作流失败: ' + e.message, 'warning');
            });
        // Also fetch running status
        fetchWorkflowRunning();
    }

    function fetchWorkflowRunning() {
        fetch('/api/workflows/running')
            .then(function (r) { return r.json(); })
            .then(function (data) {
                renderWorkflowRunningBadge(data);
            })
            .catch(function () {});
    }

    function renderWorkflowList() {
        var container = $('#workflow-list');
        if (!workflowList || workflowList.length === 0) {
            container.innerHTML = '<div class="empty-state">无工作流定义</div>';
            return;
        }

        var categoryIcons = {
            behavior: '🤖', safety: '🛡', diagnostic: '🔧', interaction: '💬',
            navigation: '🧭', test: '🧪'
        };

        var html = '';
        for (var i = 0; i < workflowList.length; i++) {
            var wf = workflowList[i];
            var icon = categoryIcons[wf.category] || '▷';
            var selectedClass = selectedWorkflowId === wf.id ? ' wf-card-selected' : '';
            html += '<div class="wf-card' + selectedClass + '" data-wf-id="' + esc(wf.id) + '">';
            html += '<div class="wf-card-icon">' + icon + '</div>';
            html += '<div class="wf-card-info">';
            html += '<div class="wf-card-name">' + esc(wf.name) + '</div>';
            html += '<div class="wf-card-desc">' + esc(wf.description || '') + '</div>';
            html += '<div class="wf-card-meta">';
            html += '<span class="badge badge-' + esc(wf.category || 'general') + '">' + esc(wf.category || '') + '</span>';
            html += ' <span class="wf-card-steps">' + (wf.step_count || 0) + ' 步骤</span>';
            if (wf.trigger) {
                html += ' <span class="wf-card-trigger">触发: "' + esc(wf.trigger) + '"</span>';
            }
            html += '</div></div></div>';
        }
        container.innerHTML = html;

        // Click handlers
        container.querySelectorAll('.wf-card').forEach(function (card) {
            card.addEventListener('click', function () {
                var wfId = card.dataset.wfId;
                selectWorkflow(wfId);
            });
        });
    }

    function selectWorkflow(wfId) {
        selectedWorkflowId = wfId;

        // Highlight selected card
        $$('.wf-card').forEach(function (c) { c.classList.remove('wf-card-selected'); });
        var selected = document.querySelector('.wf-card[data-wf-id="' + wfId + '"]');
        if (selected) selected.classList.add('wf-card-selected');

        // Show detail panel
        var panel = $('#workflow-detail-panel');
        panel.style.display = '';

        // Fetch detail
        fetch('/api/workflows/' + encodeURIComponent(wfId))
            .then(function (r) { return r.json(); })
            .then(function (data) {
                if (data.error) {
                    showToast(data.error, 'error');
                    return;
                }
                renderWorkflowDetail(data);
            })
            .catch(function (e) {
                showToast('获取工作流详情失败: ' + e.message, 'warning');
            });
    }

    function renderWorkflowDetail(wf) {
        $('#wf-detail-title').textContent = wf.name || wf.id;

        // Meta info
        var metaHtml = '<div class="wf-meta-row">' +
            '<span>ID: ' + esc(wf.id) + '</span>' +
            '<span>分类: ' + esc(wf.category || '') + '</span>' +
            '</div>';
        if (wf.description) {
            metaHtml += '<div class="wf-meta-desc">' + esc(wf.description) + '</div>';
        }
        if (wf.trigger) {
            metaHtml += '<div class="wf-meta-trigger">语音触发: "' + esc(wf.trigger) + '"</div>';
        }
        $('#wf-detail-meta').innerHTML = metaHtml;

        // Render DAG
        renderWorkflowDAG(wf.steps || []);

        // Wire execute button
        var execBtn = $('#btn-wf-execute');
        execBtn.onclick = function () {
            executeWorkflow(wf.id);
        };

        // Wire abort button
        var abortBtn = $('#btn-wf-abort');
        abortBtn.onclick = function () {
            abortWorkflow();
        };
    }

    function renderWorkflowDAG(steps) {
        var svg = $('#wf-dag-svg');
        if (!steps || steps.length === 0) {
            svg.innerHTML = '<text x="50%" y="50%" text-anchor="middle" fill="#94a3b8">无步骤</text>';
            return;
        }

        var stepTypeColors = {
            publish_event: '#3b82f6', wait_event: '#f59e0b',
            check_state: '#10b981', module_action: '#8b5cf6',
            delay: '#6b7280', tts_notify: '#ec4899'
        };
        var stepTypeLabels = {
            publish_event: '发布', wait_event: '等待',
            check_state: '检查', module_action: '模块',
            delay: '延时', tts_notify: 'TTS'
        };

        // Build dependency graph and topological layers
        var stepMap = {};
        for (var i = 0; i < steps.length; i++) stepMap[steps[i].id] = steps[i];

        var layers = [];
        var placed = {};
        var remaining = steps.slice();

        while (remaining.length > 0) {
            var layer = [];
            var nextRemaining = [];
            for (var j = 0; j < remaining.length; j++) {
                var s = remaining[j];
                var deps = s.depends_on || [];
                var allMet = true;
                for (var k = 0; k < deps.length; k++) {
                    if (!placed[deps[k]]) { allMet = false; break; }
                }
                if (allMet) {
                    layer.push(s);
                    placed[s.id] = true;
                } else {
                    nextRemaining.push(s);
                }
            }
            if (layer.length === 0) {
                // Cycle - just dump remaining
                layer = nextRemaining;
                nextRemaining = [];
            }
            layers.push(layer);
            remaining = nextRemaining;
        }

        var nodeW = 150, nodeH = 50, layerPadY = 90, nodePadX = 170;
        var marginX = 40, marginY = 40;
        var maxCols = Math.max.apply(null, layers.map(function (l) { return l.length; }));
        var svgW = marginX * 2 + maxCols * nodePadX;
        var svgH = marginY * 2 + layers.length * layerPadY;

        // Use viewBox for responsive SVG
        svg.removeAttribute('width');
        svg.removeAttribute('height');
        svg.setAttribute('viewBox', '0 0 ' + svgW + ' ' + svgH);
        svg.style.width = '100%';
        svg.style.maxHeight = (svgH + 40) + 'px';

        var positions = {};
        var content = '<defs><marker id="dag-arrow" markerWidth="8" markerHeight="6" refX="8" refY="3" orient="auto">' +
            '<polygon points="0 0, 8 3, 0 6" fill="#94a3b8"/></marker></defs>';

        // Draw nodes
        for (var li = 0; li < layers.length; li++) {
            var layerWidth = layers[li].length * nodePadX;
            var startX = (svgW - layerWidth) / 2 + nodePadX / 2 - nodeW / 2;

            for (var ni = 0; ni < layers[li].length; ni++) {
                var node = layers[li][ni];
                var nx = startX + ni * nodePadX;
                var ny = marginY + li * layerPadY;
                positions[node.id] = { x: nx + nodeW / 2, y: ny + nodeH / 2 };

                var color = stepTypeColors[node.type] || '#64748b';
                var typeLabel = stepTypeLabels[node.type] || node.type;
                var tooltipText = node.id + ' (' + typeLabel + ')';
                if (node.event_type) tooltipText += '\\n事件: ' + node.event_type;
                if (node.state_key) tooltipText += '\\n状态: ' + node.state_key;
                if (node.delay) tooltipText += '\\n延时: ' + node.delay + 's';

                content += '<g class="dag-node" data-tooltip="' + esc(tooltipText) + '">';
                content += '<rect x="' + nx + '" y="' + ny + '" width="' + nodeW + '" height="' + nodeH +
                    '" rx="6" fill="' + color + '22" stroke="' + color + '" stroke-width="1.5"/>';
                content += '<text x="' + (nx + nodeW / 2) + '" y="' + (ny + 20) +
                    '" text-anchor="middle" fill="' + color + '" font-size="13" font-weight="600">' +
                    esc(typeLabel) + '</text>';
                content += '<text x="' + (nx + nodeW / 2) + '" y="' + (ny + 36) +
                    '" text-anchor="middle" fill="#475569" font-size="12">' +
                    esc(node.id.length > 16 ? node.id.substring(0, 14) + '..' : node.id) + '</text>';
                content += '</g>';
            }
        }

        // Draw edges
        for (var si = 0; si < steps.length; si++) {
            var step = steps[si];
            var deps2 = step.depends_on || [];
            for (var di = 0; di < deps2.length; di++) {
                var from = positions[deps2[di]];
                var to = positions[step.id];
                if (from && to) {
                    content += '<line x1="' + from.x + '" y1="' + (from.y + nodeH / 2) +
                        '" x2="' + to.x + '" y2="' + (to.y - nodeH / 2) +
                        '" stroke="#94a3b8" stroke-width="1" marker-end="url(#dag-arrow)"/>';
                }
            }
        }

        svg.innerHTML = content;

        // Add hover tooltip for DAG nodes
        var graphContainer = $('#wf-steps-graph');
        var dagTooltip = graphContainer.querySelector('.topo-tooltip');
        if (!dagTooltip) {
            dagTooltip = document.createElement('div');
            dagTooltip.className = 'topo-tooltip';
            dagTooltip.style.display = 'none';
            graphContainer.appendChild(dagTooltip);
        }
        svg.querySelectorAll('.dag-node').forEach(function (nodeEl) {
            nodeEl.style.cursor = 'pointer';
            nodeEl.addEventListener('mouseenter', function (evt) {
                dagTooltip.textContent = (nodeEl.dataset.tooltip || '').replace(/\\n/g, '\n');
                dagTooltip.style.whiteSpace = 'pre';
                dagTooltip.style.display = '';
                var rect = graphContainer.getBoundingClientRect();
                dagTooltip.style.left = (evt.clientX - rect.left + 12) + 'px';
                dagTooltip.style.top = (evt.clientY - rect.top - 30) + 'px';
            });
            nodeEl.addEventListener('mousemove', function (evt) {
                var rect = graphContainer.getBoundingClientRect();
                dagTooltip.style.left = (evt.clientX - rect.left + 12) + 'px';
                dagTooltip.style.top = (evt.clientY - rect.top - 30) + 'px';
            });
            nodeEl.addEventListener('mouseleave', function () {
                dagTooltip.style.display = 'none';
            });
        });
    }

    function renderWorkflowRunningBadge(status) {
        var badge = $('#wf-running-badge');
        if (!badge) return;
        if (status.running) {
            badge.innerHTML = '<span class="badge badge-running">运行中: ' +
                esc(status.workflow_name || status.workflow_id || '') + '</span>';
            var abortBtn = $('#btn-wf-abort');
            if (abortBtn) abortBtn.style.display = '';
        } else {
            badge.innerHTML = '<span class="badge badge-idle">空闲</span>';
            var abortBtn2 = $('#btn-wf-abort');
            if (abortBtn2) abortBtn2.style.display = 'none';
        }
    }

    function executeWorkflow(wfId) {
        showConfirm('执行工作流', '确定要执行工作流 "' + wfId + '" 吗?').then(function (ok) {
            if (!ok) return;
            fetch('/api/workflows/' + encodeURIComponent(wfId) + '/execute', { method: 'POST' })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    if (data.success) {
                        showToast('工作流已启动: ' + wfId, 'success');
                        fetchWorkflowRunning();
                    } else {
                        showToast('启动失败: ' + (data.error || ''), 'error');
                    }
                })
                .catch(function (e) {
                    showToast('请求失败: ' + e.message, 'error');
                });
        });
    }

    function abortWorkflow() {
        showConfirm('中止工作流', '确定要中止当前工作流吗?').then(function (ok) {
            if (!ok) return;
            fetch('/api/workflows/abort', { method: 'POST' })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    if (data.success) {
                        showToast('工作流已中止', 'success');
                        fetchWorkflowRunning();
                    } else {
                        showToast('中止失败: ' + (data.error || ''), 'error');
                    }
                })
                .catch(function (e) {
                    showToast('请求失败: ' + e.message, 'error');
                });
        });
    }

    // ============ Event Statistics ============

    function fetchEventStats() {
        fetch('/api/event_statistics')
            .then(function (r) { return r.json(); })
            .then(function (data) {
                eventStatsData = data;
                renderEventStats(data);
            })
            .catch(function () {
                // API may not exist yet, silently ignore
            });
    }

    function renderEventStats(data) {
        var container = $('#dash-event-stats');
        if (!container) return;
        if (!data || (!data.total_events && !data.event_types)) {
            container.innerHTML = '<div class="empty-state">无统计数据</div>';
            return;
        }

        var html = '<div class="event-stats-summary">';
        html += '<div class="stat-item">总事件: <strong>' + (data.total_events || 0) + '</strong></div>';
        html += '<div class="stat-item">错误: <strong>' + (data.error_count || 0) + '</strong></div>';
        html += '</div>';

        // Top 5 event types as bar chart
        var types = data.event_types || {};
        var sorted = Object.keys(types).map(function (k) { return { name: k, count: types[k] }; });
        sorted.sort(function (a, b) { return b.count - a.count; });
        var top5 = sorted.slice(0, 5);

        if (top5.length > 0) {
            var maxCount = top5[0].count || 1;
            html += '<div class="stats-bar-chart">';
            for (var i = 0; i < top5.length; i++) {
                var pct = Math.round((top5[i].count / maxCount) * 100);
                html += '<div class="stats-bar-item">';
                html += '<span class="stats-bar-label" title="' + esc(top5[i].name) + '">' + esc(top5[i].name) + '</span>';
                html += '<div class="stats-bar-track"><div class="stats-bar-fill" style="width:' + pct + '%"></div></div>';
                html += '<span class="stats-bar-count">' + top5[i].count + '</span>';
                html += '</div>';
            }
            html += '</div>';
        }

        container.innerHTML = html;
    }

    // ============ Export Functions ============

    function exportEvents() {
        fetch('/api/export/events')
            .then(function (r) { return r.blob(); })
            .then(function (blob) {
                var url = URL.createObjectURL(blob);
                var a = document.createElement('a');
                a.href = url;
                a.download = 'events_' + new Date().toISOString().slice(0, 19).replace(/[:-]/g, '') + '.json';
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
                URL.revokeObjectURL(url);
                showToast('事件数据已导出', 'success', 2000);
            })
            .catch(function (e) {
                showToast('导出失败: ' + e.message, 'error');
            });
    }

    function exportState() {
        fetch('/api/export/state')
            .then(function (r) { return r.blob(); })
            .then(function (blob) {
                var url = URL.createObjectURL(blob);
                var a = document.createElement('a');
                a.href = url;
                a.download = 'state_' + new Date().toISOString().slice(0, 19).replace(/[:-]/g, '') + '.json';
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
                URL.revokeObjectURL(url);
                showToast('状态数据已导出', 'success', 2000);
            })
            .catch(function (e) {
                showToast('导出失败: ' + e.message, 'error');
            });
    }

    function copyAllStates() {
        if (!lastData || !lastData.states) {
            showToast('无状态数据可复制', 'warning', 2000);
            return;
        }
        var text = JSON.stringify(lastData.states, null, 2);
        navigator.clipboard.writeText(text).then(function () {
            showToast('已复制全部状态 (' + Object.keys(lastData.states).length + ' 项)', 'success', 2000);
        }).catch(function () {
            showToast('复制失败', 'warning');
        });
    }

    function refreshHardware() {
        fetchHalStatus();
        showToast('正在刷新硬件状态...', 'info', 1500);
    }

    // ============ Theme Toggle ============

    function initTheme() {
        var saved = localStorage.getItem('ac-monitor-theme');
        if (saved) {
            document.documentElement.setAttribute('data-theme', saved);
            updateThemeButton(saved);
        }
    }

    function updateThemeButton(theme) {
        var btn = $('#theme-toggle');
        if (!btn) return;
        if (theme === 'dark') btn.textContent = '🌙';
        else if (theme === 'light') btn.textContent = '☀️';
        else btn.textContent = '🌓';
    }

    var themeToggle = $('#theme-toggle');
    if (themeToggle) {
        themeToggle.addEventListener('click', function () {
            var current = document.documentElement.getAttribute('data-theme');
            var next;
            if (!current || current === 'light') {
                next = 'dark';
            } else {
                next = 'light';
            }
            document.documentElement.setAttribute('data-theme', next);
            localStorage.setItem('ac-monitor-theme', next);
            updateThemeButton(next);
        });
    }

    // ============ Keyboard Shortcuts ============

    var pageKeys = ['dashboard', 'events', 'eventflow', 'pipeline', 'workflows', 'states', 'modules', 'registry', 'control'];
    document.addEventListener('keydown', function (e) {
        // Escape = close modals
        if (e.key === 'Escape') {
            var modal = $('#event-detail-modal');
            if (modal && modal.style.display !== 'none') {
                modal.style.display = 'none';
                e.preventDefault();
                return;
            }
            // Close confirm dialogs
            var overlay = document.querySelector('.confirm-overlay');
            if (overlay) {
                document.body.removeChild(overlay);
                e.preventDefault();
                return;
            }
        }

        // Don't intercept when typing in inputs
        var tag = (e.target.tagName || '').toLowerCase();
        var isInput = tag === 'input' || tag === 'textarea' || tag === 'select';

        // Alt+1-9 = switch pages
        if (e.altKey && e.key >= '1' && e.key <= '9') {
            var idx = parseInt(e.key) - 1;
            if (idx < pageKeys.length) {
                switchPage(pageKeys[idx]);
                e.preventDefault();
            }
            return;
        }

        if (isInput) return;

        // / = focus current page's filter input
        if (e.key === '/') {
            var activePage = document.querySelector('.page.active');
            if (activePage) {
                var filterInput = activePage.querySelector('.filter-input');
                if (filterInput) {
                    filterInput.focus();
                    e.preventDefault();
                }
            }
            return;
        }

        // Space = toggle pause (only on events page)
        if (e.key === ' ' && currentPage === 'events') {
            var pb = $('#btn-pause-events');
            if (pb) {
                pb.click();
                e.preventDefault();
            }
            return;
        }
    });

    // ============ Global Exports ============
    window.AC = {
        connectWebSocket: connectWebSocket,
        publishPreset: function (name) {
            const preset = PRESETS[name];
            if (preset) publishEvent(preset.event_type, preset.params);
        },
        moduleCtl: moduleCtl,
        refreshPipeline: refreshPipeline,
        refreshEventFlow: refreshEventFlow,
        refreshWorkflows: fetchWorkflows,
        closeEventDetail: function () {
            var modal = $('#event-detail-modal');
            if (modal) modal.style.display = 'none';
        },
        copyEventData: function () {
            if (currentEventDetail) {
                var text = JSON.stringify(currentEventDetail, null, 2);
                navigator.clipboard.writeText(text).then(function () {
                    showToast('已复制事件数据', 'success', 1500);
                }).catch(function () {
                    showToast('复制失败', 'warning');
                });
            }
        },
        republishFromDetail: function () {
            if (!currentEventDetail) return;
            // Switch to control page and fill form
            switchPage('control');

            // Set event type
            var select = $('#event-type-select');
            if (select) {
                select.value = currentEventDetail.type || '';
                select.dispatchEvent(new Event('change'));
            }

            // Close modal
            var modal = $('#event-detail-modal');
            if (modal) modal.style.display = 'none';

            showToast('已切换到控制面板, 请修改参数后发布', 'info', 3000);
        },
        refreshRegistry: refreshRegistry,
        refreshEventStats: fetchEventStats,
        exportEvents: exportEvents,
        exportState: exportState,
        copyAllStates: copyAllStates,
        refreshHardware: refreshHardware,
        switchPage: switchPage,
    };

    // ============ Start ============
    initTheme();
    connectWebSocket();
    initRegistryTabs();

    // Load initial page from hash
    var initialHash = location.hash.replace('#', '');
    if (initialHash && pageKeys.indexOf(initialHash) !== -1) {
        switchPage(initialHash);
    } else if (initialHash === 'hardware' || initialHash === 'control') {
        switchPage(initialHash);
    }

    // Periodic refresh for event stats
    setInterval(function () {
        if (wsConnected && currentPage === 'dashboard') {
            fetchEventStats();
        }
    }, 5000);

})();
