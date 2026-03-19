/**
 * AC_FS32 Monitor - Frontend Application
 * WebSocket 连接 + Tab 切换 + 数据渲染 + 控制面板
 */
(function () {
    'use strict';

    // ============ 配置 ============
    const WS_RECONNECT_INTERVAL = 3000;

    // ============ 状态 ============
    let ws = null;
    let wsConnected = false;
    let lastData = null;

    // ============ DOM 引用 ============
    const $status = document.getElementById('ws-status');

    // ============ WebSocket ============

    function connectWebSocket() {
        const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
        const url = `${protocol}//${location.host}/ws`;

        setStatus('connecting');
        ws = new WebSocket(url);

        ws.onopen = function () {
            setStatus('connected');
            wsConnected = true;
        };

        ws.onmessage = function (evt) {
            try {
                const data = JSON.parse(evt.data);
                if (data.type === 'system_data') {
                    lastData = data;
                    renderAll(data);
                }
            } catch (e) {
                console.warn('Parse error:', e);
            }
        };

        ws.onclose = function () {
            setStatus('disconnected');
            wsConnected = false;
            setTimeout(connectWebSocket, WS_RECONNECT_INTERVAL);
        };

        ws.onerror = function () {
            ws.close();
        };
    }

    function setStatus(state) {
        $status.className = 'ws-' + state;
        const labels = { connected: '● 已连接', disconnected: '● 未连接', connecting: '● 连接中...' };
        $status.textContent = labels[state] || state;
        document.getElementById('reconnectBtn').style.display =
            (state === 'disconnected') ? 'inline-block' : 'none';
    }

    function sendCommand(command, params) {
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify(Object.assign({ command: command }, params)));
        }
    }

    // ============ Tab 切换 ============

    document.querySelectorAll('.tab-btn').forEach(function (btn) {
        btn.addEventListener('click', function () {
            document.querySelectorAll('.tab-btn').forEach(function (b) { b.classList.remove('active'); });
            document.querySelectorAll('.tab-content').forEach(function (c) { c.classList.remove('active'); });
            btn.classList.add('active');
            var tab = document.getElementById('tab-' + btn.dataset.tab);
            if (tab) tab.classList.add('active');
        });
    });

    // ============ 渲染 ============

    function renderAll(data) {
        renderOverview(data);
        renderEvents(data);
        renderStates(data);
        renderStreams(data);
        updateEventTypeSelect(data);
    }

    function renderOverview(data) {
        var subscribers = data.event_subscribers || {};
        var states = data.states || {};
        var databuffer = data.databuffer || {};
        var eventTypes = Object.keys(subscribers).length;
        var handlers = 0;
        for (var k in subscribers) handlers += subscribers[k].length;

        document.getElementById('metric-event-types').textContent = eventTypes;
        document.getElementById('metric-handlers').textContent = handlers;
        document.getElementById('metric-states').textContent = Object.keys(states).length;
        document.getElementById('metric-databuffer').textContent = databuffer.total_count || 0;

        // Performance metrics
        var perf = data.performance || {};
        document.getElementById('metric-cpu').textContent =
            perf.cpu_percent != null ? perf.cpu_percent + '%' : '-';
        document.getElementById('metric-memory').textContent =
            perf.memory_percent != null ? perf.memory_percent + '%' : '-';
        document.getElementById('metric-uptime').textContent =
            perf.uptime_seconds != null ? formatUptime(perf.uptime_seconds) : '-';

        // Streams overview
        var streams = data.streams || {};
        var container = document.getElementById('streams-overview');
        var html = '';
        for (var name in streams) {
            var s = streams[name];
            html += '<div class="stream-card"><span class="stream-name">' + esc(name) + '</span>';
            html += ' <span class="stream-stats">订阅: ' + s.subscribers + ' | 队列: ' + s.queue_size + '/' + s.max_size;
            html += ' | ' + (s.running ? '运行中' : '已停止') + '</span></div>';
        }
        container.innerHTML = html || '<p>无流通道数据</p>';

        // Recent events
        var events = data.event_history || [];
        var tbody = document.querySelector('#recent-events-table tbody');
        var rows = '';
        for (var i = events.length - 1; i >= Math.max(0, events.length - 10); i--) {
            var e = events[i];
            rows += '<tr><td>' + formatTime(e.timestamp) + '</td>';
            rows += '<td><span class="event-badge">' + esc(e.type) + '</span></td>';
            rows += '<td>' + esc(e.source || '') + '</td></tr>';
        }
        tbody.innerHTML = rows || '<tr><td colspan="3">暂无事件</td></tr>';
    }

    function renderEvents(data) {
        // Subscribers
        var subscribers = data.event_subscribers || {};
        var tbody = document.querySelector('#subscribers-table tbody');
        var rows = '';
        var sortedKeys = Object.keys(subscribers).sort();
        for (var i = 0; i < sortedKeys.length; i++) {
            var k = sortedKeys[i];
            rows += '<tr><td>' + esc(k) + '</td><td>' + subscribers[k].map(esc).join(', ') + '</td></tr>';
        }
        tbody.innerHTML = rows || '<tr><td colspan="2">无订阅</td></tr>';

        // Event history
        var events = data.event_history || [];
        var htbody = document.querySelector('#event-history-table tbody');
        var hrows = '';
        for (var j = events.length - 1; j >= Math.max(0, events.length - 50); j--) {
            var e = events[j];
            var detail = '';
            for (var key in e) {
                if (['timestamp', 'type', 'source', 'event_id'].indexOf(key) === -1) {
                    detail += key + '=' + JSON.stringify(e[key]) + ' ';
                }
            }
            hrows += '<tr><td>' + formatTime(e.timestamp) + '</td>';
            hrows += '<td><span class="event-badge">' + esc(e.type) + '</span></td>';
            hrows += '<td>' + esc(e.source || '') + '</td>';
            hrows += '<td>' + esc(detail.trim()) + '</td></tr>';
        }
        htbody.innerHTML = hrows || '<tr><td colspan="4">暂无事件</td></tr>';
    }

    function renderStates(data) {
        var states = data.states || {};
        var filter = (document.getElementById('state-filter').value || '').toLowerCase();
        var tbody = document.querySelector('#states-table tbody');
        var rows = '';
        var keys = Object.keys(states).sort();
        for (var i = 0; i < keys.length; i++) {
            var k = keys[i];
            if (filter && k.toLowerCase().indexOf(filter) === -1) continue;
            var v = states[k];
            var display = typeof v === 'object' ? JSON.stringify(v) : String(v);
            rows += '<tr><td><code>' + esc(k) + '</code></td><td>' + esc(display) + '</td></tr>';
        }
        tbody.innerHTML = rows || '<tr><td colspan="2">无状态数据</td></tr>';
    }

    // Listen for filter changes
    document.getElementById('state-filter').addEventListener('input', function () {
        if (lastData) renderStates(lastData);
    });

    function renderStreams(data) {
        var streams = data.streams || {};
        var container = document.getElementById('streams-detail');
        var html = '';
        for (var name in streams) {
            var s = streams[name];
            html += '<article>';
            html += '<header><strong>' + esc(name) + '</strong></header>';
            html += '<p>订阅者: ' + s.subscribers + '</p>';
            html += '<p>队列: ' + s.queue_size + ' / ' + s.max_size + '</p>';
            html += '<p>状态: ' + (s.running ? '运行中' : '已停止') + '</p>';
            html += '</article>';
        }
        container.innerHTML = html || '<p>无流通道</p>';
    }

    var _eventTypesPopulated = false;
    function updateEventTypeSelect(data) {
        if (_eventTypesPopulated) return;
        var subscribers = data.event_subscribers || {};
        var select = document.getElementById('event-type-select');
        var types = Object.keys(subscribers).sort();
        if (types.length === 0) return;
        _eventTypesPopulated = true;
        select.innerHTML = '';
        for (var i = 0; i < types.length; i++) {
            var opt = document.createElement('option');
            opt.value = types[i];
            opt.textContent = types[i];
            select.appendChild(opt);
        }
    }

    // ============ 快捷指令 ============

    const PRESETS = {
        emergency_stop: { event_type: 'ChassisStopEvent', params: {} },
        follow_person: { event_type: 'FollowStartEvent', params: { target_type: 'person' } },
        stop_follow: { event_type: 'FollowStopEvent', params: { reason: 'manual' } },
        track_red: { event_type: 'TrackingStartEvent', params: { color: 'red' } },
        track_green: { event_type: 'TrackingStartEvent', params: { color: 'green' } },
        stop_track: { event_type: 'TrackingStopEvent', params: {} },
    };

    function publishPreset(name) {
        const preset = PRESETS[name];
        if (!preset) return;
        publishEvent(preset.event_type, preset.params);
    }

    // ============ 控制面板 ============

    function publishEvent(eventType, params) {
        fetch('/api/event', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ event_type: eventType, params: params })
        })
        .then(function (r) { return r.json(); })
        .then(function (d) {
            document.getElementById('publish-result').textContent =
                d.status === 'ok' ? '发布成功: ' + eventType : '错误: ' + (d.error || '未知错误');
        })
        .catch(function (e) {
            document.getElementById('publish-result').textContent = '请求失败: ' + e.message;
        });
    }

    // Speed slider
    var speedSlider = document.getElementById('speed-slider');
    var savedSpeed = localStorage.getItem('ac_fs32_speed');
    if (savedSpeed) {
        speedSlider.value = savedSpeed;
        document.getElementById('speed-val').textContent = parseFloat(savedSpeed).toFixed(2);
    }
    speedSlider.addEventListener('input', function () {
        document.getElementById('speed-val').textContent = parseFloat(this.value).toFixed(2);
        localStorage.setItem('ac_fs32_speed', this.value);
    });

    // Chassis controls
    function getSpeed() {
        return parseFloat(speedSlider.value);
    }

    document.getElementById('btn-forward').addEventListener('click', function () {
        publishEvent('ChassisMoveEvent', { linear_speed: getSpeed(), steering_angle: 0 });
    });
    document.getElementById('btn-backward').addEventListener('click', function () {
        publishEvent('ChassisMoveEvent', { linear_speed: -getSpeed(), steering_angle: 0 });
    });
    document.getElementById('btn-left').addEventListener('click', function () {
        publishEvent('ChassisMoveEvent', { linear_speed: getSpeed() * 0.5, steering_angle: 20 });
    });
    document.getElementById('btn-right').addEventListener('click', function () {
        publishEvent('ChassisMoveEvent', { linear_speed: getSpeed() * 0.5, steering_angle: -20 });
    });
    document.getElementById('btn-stop').addEventListener('click', function () {
        publishEvent('ChassisStopEvent', {});
    });

    // Peripherals
    document.getElementById('btn-buzzer').addEventListener('click', function () {
        publishEvent('BuzzerEvent', { frequency: 1000, duration: 0.5 });
    });
    document.getElementById('btn-led-on').addEventListener('click', function () {
        publishEvent('LEDEvent', { on: true });
    });
    document.getElementById('btn-led-off').addEventListener('click', function () {
        publishEvent('LEDEvent', { on: false });
    });
    document.getElementById('btn-rgb-red').addEventListener('click', function () {
        publishEvent('RGBEvent', { colors: [[1, 255, 0, 0]] });
    });
    document.getElementById('btn-rgb-green').addEventListener('click', function () {
        publishEvent('RGBEvent', { colors: [[1, 0, 255, 0]] });
    });
    document.getElementById('btn-rgb-off').addEventListener('click', function () {
        publishEvent('RGBEvent', { colors: [[1, 0, 0, 0]] });
    });

    // Custom event publish
    document.getElementById('btn-publish').addEventListener('click', function () {
        var eventType = document.getElementById('event-type-select').value;
        var paramsText = document.getElementById('event-params').value;
        try {
            var params = JSON.parse(paramsText);
            publishEvent(eventType, params);
        } catch (e) {
            document.getElementById('publish-result').textContent = 'JSON 解析错误: ' + e.message;
        }
    });

    // ============ 工具函数 ============

    function formatTime(ts) {
        var d = new Date(ts * 1000);
        return d.toLocaleTimeString('zh-CN', { hour12: false }) + '.' +
            String(d.getMilliseconds()).padStart(3, '0');
    }

    function formatUptime(seconds) {
        var h = Math.floor(seconds / 3600);
        var m = Math.floor((seconds % 3600) / 60);
        var s = seconds % 60;
        return String(h).padStart(2, '0') + ':' +
            String(m).padStart(2, '0') + ':' +
            String(s).padStart(2, '0');
    }

    function esc(str) {
        if (typeof str !== 'string') str = String(str);
        var div = document.createElement('div');
        div.appendChild(document.createTextNode(str));
        return div.innerHTML;
    }

    // ============ 启动 ============
    // Expose functions for HTML onclick handlers
    window.connectWebSocket = connectWebSocket;
    window.publishPreset = publishPreset;

    connectWebSocket();

})();
