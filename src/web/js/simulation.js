/**
 * AC_FS32 Monitor — 2D Simulation Engine
 * 2D仿真引擎：Ackermann/四足运动学 + 碰撞检测 + 障碍物编辑
 */

'use strict';

class SimulationEngine {
    constructor(canvasId) {
        this.canvas = document.getElementById(canvasId);
        this.ctx = this.canvas.getContext('2d');
        this.running = false;
        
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
        this.platform = SimulationEngine.PLATFORMS.car;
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
        this._updateUI();
    }

    setPlatform(key) {
        if (SimulationEngine.PLATFORMS[key]) {
            this.platformKey = key;
            this.platform = SimulationEngine.PLATFORMS[key];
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
        
        const dt = (timestamp - this.lastTime) / 1000;
        this.lastTime = timestamp;

        this._updatePhysics(dt);
        this._checkCollision();
        this.draw();
        this._updateUI();

        requestAnimationFrame(t => this.loop(t));
    }

    _updatePhysics(dt) {
        // 从手柄获取输入（直接读原始轴数据，不依赖 enabled 标志）
        if (App._gamepad && App._gamepad.polling) {
            const m = App._gamepad.mapping.axes;
            let rawLin = App._gamepad.axes[m.linear.axis] || 0;
            if (m.linear.inverted) rawLin = -rawLin;
            let rawAng = App._gamepad.axes[m.angular.axis] || 0;
            if (m.angular.inverted) rawAng = -rawAng;
            // 死区
            if (Math.abs(rawLin) < App._gamepad.deadzone) rawLin = 0;
            if (Math.abs(rawAng) < App._gamepad.deadzone) rawAng = 0;
            this.state.linearSpeed = rawLin * App._gamepad.speedScale * App._gamepad.maxLinearSpeed;
            this.state.angularSpeed = rawAng * App._gamepad.speedScale * App._gamepad.maxAngularSpeed;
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
        // 限频触发
        const now = Date.now();
        if (this._lastCollisionTime && now - this._lastCollisionTime < 1000) return;
        this._lastCollisionTime = now;

        const eventData = {
            x: this.state.x,
            y: this.state.y,
            timestamp: now / 1000
        };

        // UI 事件流
        this._addEventLog('ObstacleDetectedEvent', '障碍物检测');

        // 发送 WebSocket
        if (App.ws && App.ws.connected) {
            App.ws.send({
                command: 'publish_event',
                event_type: 'ObstacleDetectedEvent',
                params: eventData
            });
        }
        
        // 可选手柄震动
        if (App._gamepad && App._gamepad.vibrationEnabled) {
            App._gamepad._vibrate(300);
        }
    }

    _addEventLog(type, alias) {
        const stream = document.getElementById('sim-event-stream');
        if (!stream) return;
        
        const line = document.createElement('div');
        line.className = 'sim-event-line';
        line.innerHTML = `<span class="time">${new Date().toLocaleTimeString()}</span> <span class="type">${alias || type}</span>`;
        stream.insertBefore(line, stream.firstChild);
        
        // 限制条数
        if (stream.children.length > 20) {
            stream.removeChild(stream.lastChild);
        }
        
        const empty = stream.querySelector('.empty-state');
        if (empty) empty.remove();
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

    _updateUI() {
        const fmt = (n, d=3) => n.toFixed(d);
        document.getElementById('sim-pos-x').textContent = fmt(this.state.x) + ' m';
        document.getElementById('sim-pos-y').textContent = fmt(this.state.y) + ' m';
        document.getElementById('sim-heading').textContent = fmt(this.state.theta * 180 / Math.PI, 1) + '°';
        document.getElementById('sim-lin-v').textContent = fmt(this.state.linearSpeed) + ' m/s';
        document.getElementById('sim-ang-v').textContent = fmt(this.state.angularSpeed) + ' rad/s';
        
        let r = '∞';
        if (Math.abs(this.state.angularSpeed) > 0.001) {
            r = fmt(Math.abs(this.state.linearSpeed / this.state.angularSpeed)) + ' m';
        }
        document.getElementById('sim-radius').textContent = r;
        
        const colEl = document.getElementById('sim-collision');
        if (this.collided) {
            colEl.textContent = '已碰撞';
            colEl.style.color = '#f85149';
        } else {
            colEl.textContent = '无';
            colEl.style.color = '#3fb950';
        }
    }

    // --- 交互事件 ---

    _bindEvents() {
        this.canvas.addEventListener('mousedown', e => this._onMouseDown(e));
        this.canvas.addEventListener('mousemove', e => this._onMouseMove(e));
        this.canvas.addEventListener('mouseup', e => this._onMouseUp(e));
        this.canvas.addEventListener('contextmenu', e => this._onContextMenu(e));
        
        document.getElementById('sim-platform').addEventListener('change', e => {
            this.setPlatform(e.target.value);
            this.canvas.focus();
        });
        document.getElementById('sim-reset').addEventListener('click', () => this.reset());
        document.getElementById('sim-clear-trail').addEventListener('click', () => this.clearTrail());
        document.getElementById('sim-clear-obstacles').addEventListener('click', () => this.clearObstacles());
        document.getElementById('sim-obstacle-type').addEventListener('change', e => {
            this.obstacleType = e.target.value;
        });
        document.getElementById('sim-show-grid').addEventListener('change', e => {
            this.showGrid = e.target.checked;
            this.draw();
        });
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
        try {
            const saved = localStorage.getItem('ac_sim_obstacles');
            if (saved) this.obstacles = JSON.parse(saved);
        } catch (e) {}
    }

    _saveObstacles() {
        localStorage.setItem('ac_sim_obstacles', JSON.stringify(this.obstacles));
    }
}
