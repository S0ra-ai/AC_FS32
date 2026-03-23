/**
 * AC_FS32 Monitor — 2D Simulation Engine
 * 2D仿真引擎：Ackermann/四足运动学 + 碰撞检测 + 障碍物编辑
 */

'use strict';

class SimulationCanvas {
    constructor(canvasId, manager) {
        this.canvas = document.getElementById(canvasId);
        this.ctx = this.canvas.getContext('2d');
        this.running = false;
        this.manager = manager || null;
        
        // 状态
        this.state = {
            x: 0,           // m
            y: 0,           // m
            theta: 0,       // rad
            linearSpeed: 0, // m/s
            angularSpeed: 0,// rad/s
            steeringAngle: 0, // rad (for Ackermann)
        };

        // 轨迹
        this.trail = [];
        this.maxTrailPoints = 1000;

        // 障碍物
        this.obstacles = [];
        this.selectedObstacle = null;
        this.isDragging = false;
        this.dragStart = { x: 0, y: 0 };
        this.obstacleType = 'rect'; // 'rect' or 'circle'

        // 视图变换
        this.scale = 100; // pixels per meter
        this.offsetX = this.canvas.width / 2;
        this.offsetY = this.canvas.height / 2;

        // 配置
        this.platformKey = 'car';
        this.platform = SimulationCanvas.PLATFORMS.car;
        this.showGrid = true;
        
        // 时间
        this.lastTime = 0;

        this._loadObstacles();
        this._bindEvents();
    }

    // 平台配置（真实硬件参数）
    static PLATFORMS = {
        car: {
            name: '小车 (Ackermann)',
            wheelbase: 0.145,       // 轴距 m
            trackWidth: 0.133,      // 轮距 m
            wheelDiameter: 0.067,   // 轮径 m
            maxSteeringAngle: 29 * Math.PI / 180, // 最大转向角 弧度
            minTurningRadius: 0.262, // 最小转弯半径 m
            maxLinearSpeed: 0.6,    // m/s
            maxAngularSpeed: 1.0,   // rad/s
            bodyWidth: 0.133,       // 显示用
            bodyLength: 0.175,      // 显示用（含轮子）
            color: '#58a6ff',
            type: 'ackermann'
        },
        dog: {
            name: '小狗 (四足)',
            bodyWidth: 0.15,
            bodyLength: 0.20,
            maxLinearSpeed: 0.3,
            maxAngularSpeed: 1.0,
            color: '#3fb950',
            type: 'omni'
        },
        test: {
            name: '测试平台',
            bodyWidth: 0.2,
            bodyLength: 0.2,
            maxLinearSpeed: 1.0,
            maxAngularSpeed: 2.0,
            color: '#8b949e',
            type: 'omni'
        }
    };

    init() {
        this.resize();
        window.addEventListener('resize', () => this.resize());
        this.reset();
    }

    resize() {
        const parent = this.canvas.parentElement;
        this.canvas.width = parent.clientWidth;
        this.canvas.height = parent.clientHeight;
        this.offsetX = this.canvas.width / 2;
        this.offsetY = this.canvas.height / 2;
        this.draw();
    }

    start() {
        if (this.running) return;
        this.running = true;
        this.lastTime = performance.now();
        requestAnimationFrame(t => this.loop(t));
    }

    stop() {
        this.running = false;
    }

    reset() {
        this.state = { x: 0, y: 0, theta: 0, linearSpeed: 0, angularSpeed: 0, steeringAngle: 0 };
        this.trail = [];
        this.draw();
        if (this.manager) this.manager.updateUIFromLocalState(this.state);
    }

    setPlatform(key) {
        if (SimulationCanvas.PLATFORMS[key] && this.platformKey !== key) {
            this.platformKey = key;
            this.platform = SimulationCanvas.PLATFORMS[key];
            this.reset();
        }
    }

    clearTrail() {
        this.trail = [];
        this.draw();
    }

    clearObstacles() {
        this.obstacles = [];
        this._saveObstacles();
        this.draw();
    }

    loop(timestamp) {
        if (!this.running) return;
        this.lastTime = timestamp;
        this.draw();

        requestAnimationFrame(t => this.loop(t));
    }

    _updatePhysics(dt) {
        // 从手柄获取输入
        if (typeof App !== 'undefined' && App._gamepad && App._gamepad.polling) {
            const gp = App._gamepad;
            let rawLin = 0, rawAng = 0;

            if (gp.driveMode === 'trigger') {
                // 竞速模式: RT(axis5) - LT(axis4) = linear, LeftStickX(axis0) = angular
                const rt = (gp.axes[5] !== undefined && gp.axes[5] > -1) ? (gp.axes[5] + 1) / 2 : 0;
                const lt = (gp.axes[4] !== undefined && gp.axes[4] > -1) ? (gp.axes[4] + 1) / 2 : 0;
                rawLin = rt - lt;
                rawAng = -(gp.axes[0] || 0);
            } else {
                // 摇杆模式
                const m = gp.mapping.axes;
                rawLin = gp.axes[m.linear?.axis ?? 1] || 0;
                if (m.linear?.inverted) rawLin = -rawLin;
                rawAng = gp.axes[m.angular?.axis ?? 2] || 0;
                if (m.angular?.inverted) rawAng = -rawAng;
            }

            if (Math.abs(rawLin) < gp.deadzone) rawLin = 0;
            if (Math.abs(rawAng) < gp.deadzone) rawAng = 0;
            this.state.linearSpeed = rawLin * gp.speedScale * gp.maxLinearSpeed;
            this.state.angularSpeed = rawAng * gp.speedScale * gp.maxAngularSpeed;
        }

        const v = this.state.linearSpeed;
        const w = this.state.angularSpeed;

        // 限制速度
        // this.state.linearSpeed = Math.max(-this.platform.maxLinearSpeed, Math.min(this.platform.maxLinearSpeed, v));
        // this.state.angularSpeed = Math.max(-this.platform.maxAngularSpeed, Math.min(this.platform.maxAngularSpeed, w));

        if (this.platform.type === 'ackermann') {
            // Ackermann 运动学
            // steering angle delta = atan(L * w / v)
            // But here we might receive angular speed directly from gamepad which simulates 'steering' command
            // In real car, w = (v / L) * tan(delta) => delta = atan(L * w / v)
            
            let delta = 0;
            if (Math.abs(v) > 0.001) {
                delta = Math.atan((this.platform.wheelbase * w) / v);
            } else if (Math.abs(w) > 0.001) {
                // 原地转向模拟（虽然真实 Ackermann 不能原地转，但手柄输入可能产生）
                // 仅用于仿真展示，避免除以零
                delta = Math.sign(w) * this.platform.maxSteeringAngle;
            }

            // 限制转向角
            delta = Math.max(-this.platform.maxSteeringAngle, Math.min(this.platform.maxSteeringAngle, delta));
            this.state.steeringAngle = delta;

            const dx = v * Math.cos(this.state.theta) * dt;
            const dy = v * Math.sin(this.state.theta) * dt;
            const dTheta = (v / this.platform.wheelbase) * Math.tan(delta) * dt;

            this.state.x += dx;
            this.state.y += dy;
            this.state.theta += dTheta;

        } else {
            // 全向/差速简化模型 (小狗/测试)
            const dx = v * Math.cos(this.state.theta) * dt;
            const dy = v * Math.sin(this.state.theta) * dt;
            const dTheta = w * dt;

            this.state.x += dx;
            this.state.y += dy;
            this.state.theta += dTheta;
            this.state.steeringAngle = 0;
        }

        // 记录轨迹
        if (Math.abs(v) > 0.001 || Math.abs(w) > 0.001) {
            if (this.trail.length === 0 || 
                Math.hypot(this.state.x - this.trail[this.trail.length-1].x, this.state.y - this.trail[this.trail.length-1].y) > 0.05) {
                this.trail.push({ x: this.state.x, y: this.state.y });
                if (this.trail.length > this.maxTrailPoints) this.trail.shift();
            }
        }
    }

    _checkCollision() {
        // 简单 AABB 碰撞检测
        // 将机器人视为矩形 AABB，先旋转到局部坐标系简化计算，或者构建 OBB
        // 这里使用简单的点-矩形或矩形-矩形检测的简化版：检查机器人四个角是否在障碍物内
        
        const hw = this.platform.bodyLength / 2;
        const hh = this.platform.bodyWidth / 2;
        
        // 机器人四个角的世界坐标
        const corners = [
            { x: hw, y: hh },
            { x: hw, y: -hh },
            { x: -hw, y: -hh },
            { x: -hw, y: hh }
        ].map(p => {
            return {
                x: this.state.x + p.x * Math.cos(this.state.theta) - p.y * Math.sin(this.state.theta),
                y: this.state.y + p.x * Math.sin(this.state.theta) + p.y * Math.cos(this.state.theta)
            };
        });

        let collided = false;
        
        for (const obs of this.obstacles) {
            if (obs.type === 'rect') {
                // 矩形障碍物 (轴对齐)
                const minX = obs.x - obs.width/2;
                const maxX = obs.x + obs.width/2;
                const minY = obs.y - obs.height/2;
                const maxY = obs.y + obs.height/2;

                for (const p of corners) {
                    if (p.x >= minX && p.x <= maxX && p.y >= minY && p.y <= maxY) {
                        collided = true;
                        break;
                    }
                }
            } else if (obs.type === 'circle') {
                // 圆形障碍物
                for (const p of corners) {
                    if (Math.hypot(p.x - obs.x, p.y - obs.y) <= obs.radius) {
                        collided = true;
                        break;
                    }
                }
            }
            if (collided) break;
        }

        this.collided = collided;
        
        if (collided) {
            this._triggerCollisionEvent();
        }
    }

    _triggerCollisionEvent() {
        const now = Date.now();
        if (this._lastCollisionTime && now - this._lastCollisionTime < 1000) return;
        this._lastCollisionTime = now;

        if (this.manager) {
            this.manager.onCollision(this.state);
        }

        // 手柄震动反馈
        if (typeof App !== 'undefined' && App._gamepad && App._gamepad.vibrationEnabled) {
            App._gamepad._vibrate(300);
        }
    }

    draw() {
        // 清空
        this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
        
        this.ctx.save();
        
        // 坐标系变换：原点在中心，X向右，Y向上 (Canvas Y是向下的，所以需要翻转)
        this.ctx.translate(this.offsetX, this.offsetY);
        this.ctx.scale(this.scale, -this.scale); // Y轴向上

        // 网格
        if (this.showGrid) this._drawGrid();

        // 坐标轴
        this._drawAxes();

        // 障碍物
        this._drawObstacles();

        // 轨迹
        this._drawTrail();

        // 机器人
        this._drawRobot();

        this.ctx.restore();
    }

    _drawGrid() {
        this.ctx.save();
        this.ctx.strokeStyle = 'rgba(255, 255, 255, 0.1)';
        this.ctx.lineWidth = 1 / this.scale; // 1px constant width

        // 视口边界 (meters)
        const left = -this.offsetX / this.scale;
        const right = (this.canvas.width - this.offsetX) / this.scale;
        const bottom = -this.offsetY / this.scale; // Y inverted
        const top = (this.canvas.height - this.offsetY) / this.scale;

        // 10cm grid
        const step = 0.1; 
        
        this.ctx.beginPath();
        for (let x = Math.floor(left/step)*step; x <= right; x += step) {
            this.ctx.moveTo(x, bottom); // Canvas Y top is negative here because of scale(1, -1) but wait...
            // Let's rely on coordinates. visible range Y is [-offsetY/scale, (h-offsetY)/scale] if not flipped.
            // Since flipped: Y goes from -(h-offsetY)/scale to offsetY/scale. 
            // Correct range:
            // Top (screen 0): offsetY/scale
            // Bottom (screen h): -(h-offsetY)/scale
            const yTop = this.offsetY / this.scale;
            const yBottom = -(this.canvas.height - this.offsetY) / this.scale;
            
            this.ctx.moveTo(x, yBottom);
            this.ctx.lineTo(x, yTop);
        }
        for (let y = Math.floor(-(this.canvas.height - this.offsetY)/this.scale/step)*step; y <= this.offsetY/this.scale; y += step) {
             const xLeft = -this.offsetX / this.scale;
             const xRight = (this.canvas.width - this.offsetX) / this.scale;
             this.ctx.moveTo(xLeft, y);
             this.ctx.lineTo(xRight, y);
        }
        this.ctx.stroke();
        this.ctx.restore();
    }

    _drawAxes() {
        this.ctx.save();
        this.ctx.lineWidth = 2 / this.scale;
        
        // X
        this.ctx.strokeStyle = '#f85149';
        this.ctx.beginPath();
        this.ctx.moveTo(0, 0);
        this.ctx.lineTo(1, 0); // 1m
        this.ctx.stroke();

        // Y
        this.ctx.strokeStyle = '#3fb950';
        this.ctx.beginPath();
        this.ctx.moveTo(0, 0);
        this.ctx.lineTo(0, 1); // 1m
        this.ctx.stroke();
        
        this.ctx.restore();
    }

    _drawObstacles() {
        this.ctx.save();
        for (const obs of this.obstacles) {
            this.ctx.fillStyle = 'rgba(248, 81, 73, 0.3)'; // Red semitransparent
            this.ctx.strokeStyle = obs === this.selectedObstacle ? '#e6edf3' : 'rgba(248, 81, 73, 0.8)';
            this.ctx.lineWidth = 2 / this.scale;

            this.ctx.beginPath();
            if (obs.type === 'rect') {
                this.ctx.rect(obs.x - obs.width/2, obs.y - obs.height/2, obs.width, obs.height);
            } else if (obs.type === 'circle') {
                this.ctx.arc(obs.x, obs.y, obs.radius, 0, Math.PI * 2);
            }
            this.ctx.fill();
            this.ctx.stroke();
        }
        this.ctx.restore();
    }

    _drawTrail() {
        if (this.trail.length < 2) return;
        this.ctx.save();
        this.ctx.strokeStyle = 'rgba(88, 166, 255, 0.5)';
        this.ctx.lineWidth = 1 / this.scale;
        this.ctx.beginPath();
        this.ctx.moveTo(this.trail[0].x, this.trail[0].y);
        for (let i = 1; i < this.trail.length; i++) {
            this.ctx.lineTo(this.trail[i].x, this.trail[i].y);
        }
        this.ctx.stroke();
        this.ctx.restore();
    }

    _drawRobot() {
        this.ctx.save();
        this.ctx.translate(this.state.x, this.state.y);
        this.ctx.rotate(this.state.theta);

        // 碰撞闪烁
        const color = this.collided ? '#f85149' : this.platform.color;
        
        this.ctx.fillStyle = color;
        this.ctx.strokeStyle = '#e6edf3';
        this.ctx.lineWidth = 1 / this.scale;

        const L = this.platform.bodyLength;
        const W = this.platform.bodyWidth;

        if (this.platform.type === 'ackermann') {
            // Ackermann: (0,0) is rear axle
            const wb = this.platform.wheelbase;
            const wd = this.platform.wheelDiameter;
            const ww = 0.02; 
            const tw = this.platform.trackWidth;

            // 车身 (Center body between axles roughly)
            this.ctx.beginPath();
            // Body centered at wb/2
            this.ctx.rect(wb/2 - L/2, -W/2, L, W);
            this.ctx.globalAlpha = 0.8;
            this.ctx.fill();
            this.ctx.globalAlpha = 1.0;
            this.ctx.stroke();

            // 航向箭头
            this.ctx.beginPath();
            this.ctx.moveTo(wb/2, 0);
            this.ctx.lineTo(wb/2 + L/2 + 0.05, 0);
            this.ctx.stroke();

            // Rear wheels (at 0)
            this._drawWheel(0, tw/2, 0, wd, ww);
            this._drawWheel(0, -tw/2, 0, wd, ww);

            // Front wheels (at wb)
            this._drawWheel(wb, tw/2, this.state.steeringAngle, wd, ww);
            this._drawWheel(wb, -tw/2, this.state.steeringAngle, wd, ww);
        } else {
            // Omni/Dog: (0,0) is geometric center
            this.ctx.beginPath();
            this.ctx.rect(-L/2, -W/2, L, W);
            this.ctx.globalAlpha = 0.8;
            this.ctx.fill();
            this.ctx.globalAlpha = 1.0;
            this.ctx.stroke();

            // 航向箭头
            this.ctx.beginPath();
            this.ctx.moveTo(0, 0);
            this.ctx.lineTo(L/2 + 0.05, 0);
            this.ctx.stroke();

            // 4 Legs/Wheels corners
            const wd = 0.04; 
            const ww = 0.04;
            this._drawWheel(L/2-0.02, W/2, 0, wd, ww);
            this._drawWheel(L/2-0.02, -W/2, 0, wd, ww);
            this._drawWheel(-L/2+0.02, W/2, 0, wd, ww);
            this._drawWheel(-L/2+0.02, -W/2, 0, wd, ww);
        }

        this.ctx.restore();
    }

    _drawWheel(x, y, angle, d, w) {
        this.ctx.save();
        this.ctx.translate(x, y);
        this.ctx.rotate(angle);
        this.ctx.fillStyle = '#161b22';
        this.ctx.fillRect(-d/2, -w/2, d, w);
        this.ctx.restore();
    }


    // --- 交互事件 (仅 Canvas 鼠标) ---

    _bindEvents() {
        this.canvas.addEventListener('mousedown', e => this._onMouseDown(e));
        this.canvas.addEventListener('mousemove', e => this._onMouseMove(e));
        this.canvas.addEventListener('mouseup', e => this._onMouseUp(e));
        this.canvas.addEventListener('contextmenu', e => this._onContextMenu(e));
    }

    _getMousePos(e) {
        const rect = this.canvas.getBoundingClientRect();
        const px = e.clientX - rect.left;
        const py = e.clientY - rect.top;
        
        // Screen to World:
        // x = (px - offsetX) / scale
        // y = (py - offsetY) / -scale (because Y is flipped in draw)
        
        const wx = (px - this.offsetX) / this.scale;
        const wy = -(py - this.offsetY) / this.scale;
        
        return { px, py, wx, wy };
    }

    _onMouseDown(e) {
        if (e.button !== 0) return; // Only left click
        const { wx, wy } = this._getMousePos(e);
        
        // Check if clicked on obstacle
        let clicked = null;
        for (const obs of this.obstacles) {
            if (obs.type === 'rect') {
                if (Math.abs(wx - obs.x) < obs.width/2 && Math.abs(wy - obs.y) < obs.height/2) {
                    clicked = obs;
                    break;
                }
            } else {
                if (Math.hypot(wx - obs.x, wy - obs.y) < obs.radius) {
                    clicked = obs;
                    break;
                }
            }
        }

        if (clicked) {
            this.selectedObstacle = clicked;
            this.isDragging = true;
            this.dragStart = { x: wx, y: wy };
        } else {
            // Add new obstacle
            const newObs = this.obstacleType === 'rect' 
                ? { type: 'rect', x: wx, y: wy, width: 0.2, height: 0.2 }
                : { type: 'circle', x: wx, y: wy, radius: 0.1 };
            this.obstacles.push(newObs);
            this.selectedObstacle = newObs;
            this._saveObstacles();
        }
        this.draw();
    }

    _onMouseMove(e) {
        if (!this.isDragging || !this.selectedObstacle) return;
        const { wx, wy } = this._getMousePos(e);
        
        this.selectedObstacle.x += (wx - this.dragStart.x);
        this.selectedObstacle.y += (wy - this.dragStart.y);
        
        this.dragStart = { x: wx, y: wy };
        this._saveObstacles();
        this.draw();
    }

    _onMouseUp(e) {
        this.isDragging = false;
    }

    _onContextMenu(e) {
        e.preventDefault();
        const { wx, wy } = this._getMousePos(e);
        
        // Remove obstacle
        for (let i = this.obstacles.length - 1; i >= 0; i--) {
            const obs = this.obstacles[i];
            let hit = false;
             if (obs.type === 'rect') {
                if (Math.abs(wx - obs.x) < obs.width/2 && Math.abs(wy - obs.y) < obs.height/2) hit = true;
            } else {
                if (Math.hypot(wx - obs.x, wy - obs.y) < obs.radius) hit = true;
            }
            if (hit) {
                this.obstacles.splice(i, 1);
                this._saveObstacles();
                this.draw();
                return;
            }
        }
    }

    _loadObstacles() {
        if (this.manager && Array.isArray(this.manager.initialObstacles)) {
            this.obstacles = [...this.manager.initialObstacles];
        }
    }

    _saveObstacles() {
        if (this.manager && this.manager.persistObstacles) {
            this.manager.persistObstacles(this.obstacles);
        }
    }
}

// ==========================================
// Part 2: Simulation Manager (UI, API, Logic)
// ==========================================

class SimulationEngine { // Exposed as SimulationEngine to App.js
    constructor(canvasId) {
        this.engine = new SimulationCanvas(canvasId, this);
        this.api = App.api;
        this.active = false;
        this.initialObstacles = [];
        this.currentState = null;
        
        // Timers
        this.timers = {
            statePoll: null,
        };
        
        // Bind UI
        this._bindUI();
        
        // Setup Event Stream
        this.eventStreamEl = document.getElementById('sim-bottom-event-stream');
        this.maxEvents = 50;
    }

    init() {
        this.engine.init();
        this._pollState();
        if (App.ws) {
            this._subscribeWS();
            // Also re-subscribe on reconnection
            App.ws.on('status', status => {
                if (status === 'connected') this._subscribeWS();
            });
            // Listen to messages
            App.ws.on('message', msg => this._handleWSMessage(msg));
        }
    }

    start() { this.engine.start(); }
    stop() { this.engine.stop(); }
    resize() { this.engine.resize(); }

    _subscribeWS() {
        if (App.ws) App.ws.send({ command: 'subscribe_simulation' });
    }

    _bindUI() {
        // Toolbar
        const platformSelect = document.getElementById('sim-platform-select');
        if (platformSelect) {
            platformSelect.addEventListener('change', e => {
                this.engine.setPlatform(e.target.value);
            });
        }
        
        const modeToggle = document.getElementById('sim-mode-toggle');
        if (modeToggle) modeToggle.addEventListener('click', () => this.toggleMode());

        const resetBtn = document.getElementById('sim-reset-btn');
        if (resetBtn) {
            resetBtn.addEventListener('click', async () => {
                try {
                    const result = await this.api.post('/api/simulation/reset', { reset_obstacles: false });
                    if (result.error) throw new Error(result.error);
                    await this._pollState();
                } catch (e) {
                    App.toast('重置仿真失败: ' + e.message, 'error');
                }
            });
        }

        const showGrid = document.getElementById('sim-show-grid');
        if (showGrid) {
            showGrid.addEventListener('change', e => {
                this.engine.showGrid = e.target.checked;
                this.engine.draw();
            });
        }

        const obsType = document.getElementById('sim-obstacle-type');
        if (obsType) {
            obsType.addEventListener('change', e => {
                this.engine.obstacleType = e.target.value;
            });
        }

        const clearObs = document.getElementById('sim-clear-obs-btn');
        if (clearObs) {
            clearObs.addEventListener('click', async () => {
                this.engine.obstacles = [];
                await this.persistObstacles(this.engine.obstacles);
            });
        }

        const clrTrail = document.getElementById('sim-clear-trail-btn');
        if (clrTrail) clrTrail.addEventListener('click', () => { this.engine.trail = []; this.engine.draw(); });

        // Tab Switching
        const tabs = document.querySelectorAll('.sim-panel-tab');
        tabs.forEach(tab => {
            tab.addEventListener('click', () => {
                // Remove active class from all tabs and panes
                document.querySelectorAll('.sim-panel-tab').forEach(t => t.classList.remove('active'));
                document.querySelectorAll('.sim-tab-pane').forEach(p => p.classList.remove('active'));
                
                // Add active to clicked
                tab.classList.add('active');
                const target = tab.dataset.tab;
                const pane = document.getElementById(`sim-tab-${target}`);
                if (pane) pane.classList.add('active');
            });
        });

        // Navigation
        const navBtn = document.getElementById('nav-start-btn');
        if (navBtn) {
            navBtn.addEventListener('click', () => {
                const x = parseFloat(document.getElementById('nav-goal-x').value);
                const y = parseFloat(document.getElementById('nav-goal-y').value);
                const theta = parseFloat(document.getElementById('nav-goal-theta').value);
                this.api.post('/api/simulation/navigate', { x, y, theta }).then((result) => {
                    if (result.error) throw new Error(result.error);
                    App.toast('导航目标已发送', 'success');
                }).catch(e => App.toast('导航请求失败: ' + e.message, 'error'));
            });
        }

        // Command
        const cmdBtn = document.getElementById('cmd-send-btn');
        if (cmdBtn) cmdBtn.addEventListener('click', () => this._sendTextCommand());
    }

    async toggleMode() {
        if (this.active) {
            // Exit
            try {
                const result = await this.api.post('/api/simulation/exit');
                if (result.error) throw new Error(result.error);
                clearInterval(this.timers.statePoll);
                this.engine.stop();
                await this._pollState();
            } catch (e) { App.toast('退出仿真失败: ' + e.message, 'error'); }
        } else {
            // Enter
            const platform = document.getElementById('sim-platform-select').value;
            try {
                const result = await this.api.post('/api/simulation/enter', { platform_type: platform });
                if (result.error) throw new Error(result.error);
                this.engine.start();
                clearInterval(this.timers.statePoll);
                this.timers.statePoll = setInterval(() => this._pollState(), 100);
                await this._pollState();
            } catch (e) { App.toast('进入仿真失败: ' + e.message, 'error'); }
        }
    }

    _updateModeUI(active) {
        const btn = document.getElementById('sim-mode-toggle');
        const badge = document.getElementById('sim-status-badge');
        if (active) {
            btn.textContent = '退出仿真';
            btn.classList.replace('btn-primary', 'btn-danger');
            badge.textContent = '仿真中';
            badge.className = 'badge success';
        } else {
            btn.textContent = '进入仿真';
            btn.classList.replace('btn-danger', 'btn-primary');
            badge.textContent = '未连接';
            badge.className = 'badge';
        }
    }

    async _pollState() {
        try {
            const res = await this.api.get('/api/simulation/state');
            this.active = !!res.active;
            this._updateModeUI(this.active);
            this.currentState = res;
            if (res.platform) this.engine.setPlatform(res.platform);
            if (Array.isArray(res.obstacles)) this.engine.obstacles = res.obstacles;
            if (res.pose) {
                this.engine.state.x = res.pose.x || 0;
                this.engine.state.y = res.pose.y || 0;
                this.engine.state.theta = res.pose.theta || 0;
            }
            if (res.velocity) {
                this.engine.state.linearSpeed = res.velocity.linear || 0;
                this.engine.state.angularSpeed = res.velocity.angular || 0;
                this.engine.state.steeringAngle = res.velocity.steering_angle || 0;
            }
            this.engine.draw();
            this._updateStatusTab(res);
        } catch (e) { console.error('Poll state failed', e); }
    }

    _updateStatusTab(data) {
        // Update Status Tab UI
        const platformLabel = (value) => ({ 0: '测试', 1: '小车', 2: '小狗' }[value] || '--');
        if (data.pose) this.updateUIFromLocalState({
            x: data.pose.x || 0,
            y: data.pose.y || 0,
            theta: data.pose.theta || 0,
            linearSpeed: data.velocity?.linear || 0,
            angularSpeed: data.velocity?.angular || 0,
        });
        const eff = document.getElementById('st-effective-platform');
        if (eff) eff.textContent = platformLabel(data.effective_platform);
        const phy = document.getElementById('st-physical-platform');
        if (phy) phy.textContent = platformLabel(data.physical_platform);
        const collided = document.getElementById('st-collided');
        if (collided) collided.textContent = data.collided ? '是' : '否';
        if (data.teleop) {
            document.getElementById('st-teleop-active').textContent = data.teleop.active ? '是' : '否';
            document.getElementById('st-teleop-cmd').textContent = data.teleop.last_command || '--';
        }
        if (data.dog) {
            const gaitEl = document.getElementById('st-dog-gait');
            if (gaitEl) gaitEl.textContent = data.dog.gait || '--';
            const actionEl = document.getElementById('st-dog-action');
            if (actionEl) actionEl.textContent = data.dog.action || data.dog.last_action || '--';
        }
        if (data.peripherals) {
            const ledEl = document.getElementById('st-led');
            if (ledEl) ledEl.textContent = data.peripherals.led?.on ? '开' : '关';
            const buzzerEl = document.getElementById('st-buzzer');
            if (buzzerEl) {
                const freq = data.peripherals.buzzer?.frequency || 0;
                buzzerEl.textContent = freq ? `${freq} Hz` : '--';
            }
        }
        if (data.voice) {
             const wakeupEl = document.getElementById('voice-wakeup');
             if (wakeupEl) wakeupEl.textContent = data.voice.wakeup_active ? '已唤醒' : '休眠';
             const asrEl = document.getElementById('voice-asr');
             if (asrEl) asrEl.textContent = data.voice.asr_state || '--';
             const ttsEl = document.getElementById('voice-tts');
             if (ttsEl) ttsEl.textContent = data.voice.tts_state || '--';
        }
    }
    
    updateUIFromLocalState(state) {
        const fmt = (n) => n.toFixed(2);
        const elX = document.getElementById('st-pos-x');
        if (elX) elX.textContent = fmt(state.x) + ' m';
        const elY = document.getElementById('st-pos-y');
        if (elY) elY.textContent = fmt(state.y) + ' m';
        const elH = document.getElementById('st-heading');
        if (elH) elH.textContent = (state.theta * 180 / Math.PI).toFixed(1) + '°';
        const elLin = document.getElementById('st-lin-v');
        if (elLin) elLin.textContent = fmt(state.linearSpeed) + ' m/s';
        const elAng = document.getElementById('st-ang-v');
        if (elAng) elAng.textContent = fmt(state.angularSpeed) + ' rad/s';
    }

    async persistObstacles(obstacles) {
        try {
            this.initialObstacles = [...obstacles];
            const result = await this.api.post('/api/simulation/scene', { obstacles });
            if (result.error) throw new Error(result.error);
            await this._pollState();
        } catch (e) {
            App.toast('保存障碍物失败: ' + e.message, 'error');
        }
    }

    _castLidarRays(state, obstacles) {
        const ranges = [];
        const numRays = 360;
        const maxRange = 5.0;
        const startAngle = state.theta; // Robot heading is 0 deg for lidar usually
        
        for (let i = 0; i < numRays; i++) {
            const angle = startAngle + (i * Math.PI / 180);
            const dx = Math.cos(angle);
            const dy = Math.sin(angle);
            
            let minDist = maxRange;
            
            // Check obstacles
            for (const obs of obstacles) {
                let dist = maxRange;
                if (obs.type === 'rect') {
                    // Simple ray casting against AABB
                    // This is computationally expensive to do precisely for all rays in JS
                    // We will use a simplified check: line intersection with rect borders
                    dist = this._rayRectIntersect(state.x, state.y, dx, dy, obs);
                } else {
                    dist = this._rayCircleIntersect(state.x, state.y, dx, dy, obs);
                }
                if (dist < minDist) minDist = dist;
            }
            ranges.push(minDist);
        }
        return ranges;
    }

    _rayRectIntersect(ox, oy, dx, dy, rect) {
        // Liang-Barsky algorithm or checking 4 segments
        const minX = rect.x - rect.width/2;
        const maxX = rect.x + rect.width/2;
        const minY = rect.y - rect.height/2;
        const maxY = rect.y + rect.height/2;
        
        let tmin = 0; 
        let tmax = 5.0; 
        
        const check = (p, q) => {
            if (p === 0) return q >= 0;
            const t = q / p;
            if (p < 0) {
                if (t > tmin) tmin = t;
            } else {
                if (t < tmax) tmax = t;
            }
            return tmin <= tmax;
        };

        if (check(-dx, ox - minX) && check(dx, maxX - ox) &&
            check(-dy, oy - minY) && check(dy, maxY - oy)) {
            if (tmin > 0) return tmin;
        }
        return 5.0;
    }

    _rayCircleIntersect(ox, oy, dx, dy, circle) {
        // (ox + t*dx - cx)^2 + (oy + t*dy - cy)^2 = r^2
        // A*t^2 + B*t + C = 0
        // A = dx^2 + dy^2 = 1
        // B = 2*(dx*(ox-cx) + dy*(oy-cy))
        // C = (ox-cx)^2 + (oy-cy)^2 - r^2
        
        const fx = ox - circle.x;
        const fy = oy - circle.y;
        const B = 2 * (dx * fx + dy * fy);
        const C = (fx * fx + fy * fy) - circle.radius * circle.radius;
        const delta = B*B - 4*C;
        
        if (delta < 0) return 5.0;
        
        const t1 = (-B - Math.sqrt(delta)) / 2;
        const t2 = (-B + Math.sqrt(delta)) / 2;
        
        if (t1 > 0) return t1;
        if (t2 > 0) return t2;
        return 5.0;
    }

    onCollision(state) {
        if (App.ws && App.ws.connected) {
             App.ws.send({
                command: 'publish_event',
                event_type: 'ObstacleDetectedEvent',
                params: { x: state.x, y: state.y, timestamp: Date.now()/1000 }
            });
        }
        this._addEventLog({ type: 'ObstacleDetectedEvent', timestamp: Date.now()/1000 }, '障碍物检测');
    }

    _handleWSMessage(msg) {
        if (msg.type === 'simulation_mode') {
            this.active = msg.active;
            this._updateModeUI(msg.active);
            const select = document.getElementById('sim-platform-select');
            if (select && msg.platform) select.value = msg.platform;
            if (msg.active) {
                if (!this.engine.running) this.engine.start();
            } else {
                this.engine.stop();
            }
            this._pollState();
        } else if (msg.type === 'event') {
            const eventPayload = msg.data || msg;
            this._addEventLog(eventPayload, App._eventAliases[eventPayload.type || eventPayload.event_type]);
            // Check for command parsing events to update Voice tab
            const eventType = eventPayload.type || eventPayload.event_type || '';
            if (eventType.startsWith('Command')) {
                this._updateVoiceTabLog(eventPayload);
            }
        }
    }

    _addEventLog(event, alias) {
        // Filter: Simulation*, Chassis*, Command*, Navigation*, SLAM*
        const type = event.event_type || event.type;
        if (!/^(Simulation|Chassis|Command|Navigation|SLAM|Obstacle)/.test(type)) return;
        
        if (!this.eventStreamEl) return;
        const div = document.createElement('div');
        div.className = 'sim-event-line';
        const timeStr = new Date((event.timestamp || Date.now()/1000) * 1000).toLocaleTimeString();
        div.innerHTML = `<span class="time">${timeStr}</span> <span class="type">${alias || type}</span>`;
        this.eventStreamEl.insertBefore(div, this.eventStreamEl.firstChild);
        
        if (this.eventStreamEl.children.length > this.maxEvents) {
            this.eventStreamEl.removeChild(this.eventStreamEl.lastChild);
        }
        const empty = this.eventStreamEl.querySelector('.empty-state');
        if (empty) empty.remove();
    }

    _sendTextCommand() {
        const input = document.getElementById('cmd-input');
        const text = input.value.trim();
        if (!text) return;
        
        this.api.post('/api/simulation/command', { text }).then((result) => {
            if (result.error) throw new Error(result.error);
            input.value = '';
            // Add to history
            const hist = document.getElementById('cmd-history');
            const div = document.createElement('div');
            div.textContent = `> ${text}`;
            div.style.color = 'var(--text-primary)';
            hist.insertBefore(div, hist.firstChild);
        }).catch(e => App.toast('命令发送失败: ' + e.message, 'error'));
    }

    _updateVoiceTabLog(msg) {
        const hist = document.getElementById('cmd-history');
        if (!hist) return;
        const div = document.createElement('div');
        const alias = App._eventAliases[msg.event_type] || msg.event_type;
        div.innerHTML = `<span style="color:var(--accent)">[${alias}]</span> ${JSON.stringify(msg.data || msg.params || {})}`;
        hist.insertBefore(div, hist.firstChild);
    }
}
