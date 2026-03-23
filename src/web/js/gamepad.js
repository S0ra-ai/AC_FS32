/**
 * AC_FS32 Monitor — Gamepad Manager
 * Web Gamepad API engine for 2.4G/USB/Bluetooth controllers
 * Supports Xbox, ROG Raikiri Pro, PS4/PS5 (standard mapping)
 */

'use strict';

class GamepadManager {
  constructor() {
    this.gamepads = {};
    this.activeIndex = null;
    this.polling = false;
    this.enabled = false;

    // Settings
    this.driveMode = 'stick'; // 'stick' or 'trigger'
    this.deadzone = 0.1;
    this.speedScale = 0.5;
    this.maxLinearSpeed = 0.35;
    this.maxAngularSpeed = 1.5;
    this.pollRate = 20;
    this.vibrationEnabled = false;
    this.changeThreshold = 0.02;

    // State
    this.axes = new Float32Array(6);
    this.buttons = new Uint8Array(17);
    this.buttonValues = new Float32Array(17);
    this._prevAxes = new Float32Array(6);
    this._prevButtons = new Uint8Array(17);
    this._pollTimer = null;

    // Output
    this.linearSpeed = 0;
    this.angularSpeed = 0;
    this._sendCount = 0;
    this._sendRateCounter = 0;
    this._sendRate = 0;
    this.platformKey = 'car';
    this._serverConfig = {};
    this._ledOn = false;
    this._rgbIndex = -1;
    this._dogActionIndex = -1;
    this.dogState = { height: -10.0, pitch: 0.0, roll: 0.0, x_shift: -0.5, gait: 'fast' };

    // Default mapping (matches teleop.py)
    this.mapping = GamepadManager.defaultMapping(this.platformKey);

    // Callbacks
    this.onConnect = null;
    this.onDisconnect = null;
    this.onStateUpdate = null;
    this.onCommand = null;      // (eventType, params) => void
    this.onButtonAction = null;  // (actionName, buttonIndex) => void

    this._bound_onConnected = this._onConnected.bind(this);
    this._bound_onDisconnected = this._onDisconnected.bind(this);

    this._loadSettings();
  }

  static defaultMapping(platformKey = 'car') {
    const buttons = platformKey === 'dog'
      ? {
          emergency_stop: { btn: 0, label: '急停 (A)' },
          height_down:    { btn: 1, label: '降低高度 (B)' },
          height_up:      { btn: 2, label: '提高高度 (X)' },
          gait_cycle:     { btn: 3, label: '步态切换 (Y)' },
          pitch_down:     { btn: 4, label: '低头 (LB)' },
          pitch_up:       { btn: 5, label: '抬头 (RB)' },
          speed_down:     { btn: 8, label: '速度- (Back)' },
          speed_up:       { btn: 9, label: '速度+ (Start)' },
          go_home:        { btn: 10, label: '回中站姿 (L3)' },
          action_cycle:   { btn: 11, label: '动作循环 (R3)' },
        }
      : {
          emergency_stop: { btn: 0, label: '急停 (A)' },
          buzzer:         { btn: 1, label: '蜂鸣器 (B)' },
          led_toggle:     { btn: 2, label: 'LED开关 (X)' },
          rgb_toggle:     { btn: 3, label: 'RGB切换 (Y)' },
          speed_down:     { btn: 4, label: '速度- (LB)' },
          speed_up:       { btn: 5, label: '速度+ (RB)' },
        };
    return {
      axes: {
        linear:  { axis: 1, inverted: true, label: '前进/后退' },
        angular: { axis: 2, inverted: false, label: '左右转向' },
      },
      buttons
    };
  }

  static BUTTON_NAMES = [
    'A', 'B', 'X', 'Y', 'LB', 'RB', 'LT', 'RT',
    'Back', 'Start', 'L3', 'R3',
    'D↑', 'D↓', 'D←', 'D→', 'Home'
  ];

  static AXIS_NAMES = [
    '左摇杆X', '左摇杆Y', '右摇杆X', '右摇杆Y', '左扳机', '右扳机'
  ];

  // --- Lifecycle ---

  start() {
    window.addEventListener('gamepadconnected', this._bound_onConnected);
    window.addEventListener('gamepaddisconnected', this._bound_onDisconnected);
    // Detect already-connected gamepads (requires prior user interaction)
    const gps = navigator.getGamepads ? navigator.getGamepads() : [];
    for (const gp of gps) {
      if (gp) this._onConnected({ gamepad: gp });
    }
  }

  stop() {
    this.polling = false;
    if (this._pollTimer) { clearTimeout(this._pollTimer); this._pollTimer = null; }
    window.removeEventListener('gamepadconnected', this._bound_onConnected);
    window.removeEventListener('gamepaddisconnected', this._bound_onDisconnected);
  }

  // --- Learning ---

  startLearning(callback) {
    this.learningMode = true;
    this.onLearningEvent = callback; // (type, name, index, value) => void
    this.learningTarget = null;
  }

  stopLearning() {
    this.learningMode = false;
    this.learningTarget = null;
    this.onLearningEvent = null;
  }

  learnButton(actionName) {
    this.learningTarget = { type: 'button', name: actionName };
  }

  learnAxis(axisName) {
    this.learningTarget = { type: 'axis', name: axisName };
  }

  // --- Config ---

  setConfig(config) {
    this._serverConfig = { ...(config || {}) };
    if (config.drive_mode) this.driveMode = config.drive_mode;
    if (config.max_linear_speed !== undefined) this.maxLinearSpeed = config.max_linear_speed;
    if (config.max_angular_speed !== undefined) this.maxAngularSpeed = config.max_angular_speed;
    if (config.poll_rate !== undefined) this.pollRate = config.poll_rate;
    this._applyServerConfig();
  }

  setDriveMode(mode) {
    this.driveMode = mode;
  }

  setPlatform(platformKey) {
    const next = platformKey === 'dog' ? 'dog' : 'car';
    if (this.platformKey === next) return;
    this.platformKey = next;
    this.mapping = GamepadManager.defaultMapping(this.platformKey);
    this._applyServerConfig();
  }

  _applyServerConfig() {
    const lookup = GamepadManager.STANDARD_BTN_CODES;
    const cfg = this._serverConfig || {};
    const mappingKey = this.platformKey === 'dog' ? 'button_mapping_dog' : 'button_mapping';
    const buttonMapping = cfg[mappingKey] || {};
    const base = GamepadManager.defaultMapping(this.platformKey);
    const newMap = { ...base.buttons };

    for (const [action, btnCode] of Object.entries(buttonMapping)) {
      let idx = -1;
      if (typeof btnCode === 'number') idx = btnCode;
      else if (lookup[btnCode] !== undefined) idx = lookup[btnCode];
      if (idx !== -1) {
        if (!newMap[action]) newMap[action] = { label: action };
        newMap[action].btn = idx;
      }
    }

    this.mapping.axes = base.axes;
    this.mapping.buttons = newMap;
  }

  static STANDARD_BTN_CODES = {
    'BTN_SOUTH': 0, 'BTN_A': 0, 'BTN_CROSS': 0,
    'BTN_EAST': 1, 'BTN_B': 1, 'BTN_CIRCLE': 1,
    'BTN_WEST': 2, 'BTN_X': 2, 'BTN_SQUARE': 2,
    'BTN_NORTH': 3, 'BTN_Y': 3, 'BTN_TRIANGLE': 3,
    'BTN_TL': 4, 'BTN_LB': 4,
    'BTN_TR': 5, 'BTN_RB': 5,
    'BTN_TL2': 6, 'BTN_LT': 6,
    'BTN_TR2': 7, 'BTN_RT': 7,
    'BTN_SELECT': 8, 'BTN_BACK': 8,
    'BTN_START': 9,
    'BTN_THUMBL': 10, 'BTN_LS': 10,
    'BTN_THUMBR': 11, 'BTN_RS': 11,
    'DPAD_UP': 12,
    'DPAD_DOWN': 13,
    'DPAD_LEFT': 14,
    'DPAD_RIGHT': 15,
    'BTN_MODE': 16, 'BTN_HOME': 16
  };

  // --- Connection Events ---

  _onConnected(e) {
    const gp = e.gamepad;
    this.gamepads[gp.index] = {
      id: gp.id,
      index: gp.index,
      axesCount: gp.axes.length,
      buttonsCount: gp.buttons.length,
      mapping: gp.mapping,
      connected: true,
    };
    if (this.activeIndex === null) this.activeIndex = gp.index;
    if (this.onConnect) this.onConnect(this.gamepads[gp.index]);
    if (!this.polling) { this.polling = true; this._poll(); }
  }

  _onDisconnected(e) {
    const idx = e.gamepad.index;
    delete this.gamepads[idx];
    if (this.activeIndex === idx) {
      const keys = Object.keys(this.gamepads);
      this.activeIndex = keys.length > 0 ? parseInt(keys[0]) : null;
    }
    if (Object.keys(this.gamepads).length === 0) {
      this.polling = false;
      this.axes.fill(0);
      this.buttons.fill(0);
      this.buttonValues.fill(0);
      this.linearSpeed = 0;
      this.angularSpeed = 0;
    }
    if (this.onDisconnect) this.onDisconnect(idx);
  }

  // --- Polling ---

  _poll() {
    if (!this.polling) return;
    const gps = navigator.getGamepads();
    const gp = gps[this.activeIndex];

    if (gp) {
      // Read axes with deadzone
      for (let i = 0; i < Math.min(gp.axes.length, 6); i++) {
        const raw = gp.axes[i];
        this.axes[i] = Math.abs(raw) < this.deadzone ? 0 : raw;
      }

      // Read buttons
      for (let i = 0; i < Math.min(gp.buttons.length, 17); i++) {
        const pressed = gp.buttons[i].pressed ? 1 : 0;
        const val = gp.buttons[i].value;

        // Detect edges
        if (pressed && !this._prevButtons[i]) {
          if (this.learningMode && this.learningTarget && this.learningTarget.type === 'button') {
            // Complete learning
            const action = this.learningTarget.name;
            this.mapping.buttons[action].btn = i;
            this.saveMapping();
            if (this.onLearningEvent) this.onLearningEvent('button', action, i);
            this.learningTarget = null;
            // Debounce to prevent immediate action trigger? 
            // Usually fine since we consume the event here.
          } else {
            this._handleButtonDown(i, val);
          }
        }
        this.buttons[i] = pressed;
        this.buttonValues[i] = val;
      }

      // Process movement if enabled
      if (this.enabled && !this.learningMode) {
        this._processMovement();
      }

      // Handle Axis Learning
      if (this.learningMode && this.learningTarget && this.learningTarget.type === 'axis') {
        for (let i = 0; i < Math.min(gp.axes.length, 6); i++) {
          const raw = gp.axes[i];
          if (Math.abs(raw) > 0.5) { // Threshold
             const action = this.learningTarget.name;
             this.mapping.axes[action].axis = i;
             // Determine inversion based on sign? 
             // Default usually forward is negative on standard gamepads, but let's just capture ID.
             // If user pushes "Forward", and raw is -1, then inverted=true.
             // If user pushes "Right", and raw is 1, then inverted=false.
             // But we don't know WHICH direction they pushed. We just assume they push "Positive logic"?
             // The prompt says "Push stick to detect axis ID".
             // Let's just capture the axis ID for now. User can toggle invert manually if needed.
             this.saveMapping();
             if (this.onLearningEvent) this.onLearningEvent('axis', action, i);
             this.learningTarget = null;
             break;
          }
        }
      }

      // Notify UI update
      if (this.onStateUpdate) this.onStateUpdate();

      // Save previous state
      this._prevAxes.set(this.axes);
      this._prevButtons.set(this.buttons);
    }

    this._pollTimer = setTimeout(() => this._poll(), 1000 / this.pollRate);
  }

  // --- Movement Processing ---

  _processMovement() {
    const m = this.mapping.axes;

    let rawLin = 0;
    let rawAng = 0;

    if (this.driveMode === 'trigger') {
      // Racing Mode: RT(5) - LT(4) = Linear, Left Stick X(0) = Angular
      const rt = (this.axes[5] !== undefined && this.axes[5] > -1) ? (this.axes[5] + 1) / 2 : 0; // -1..1 -> 0..1
      const lt = (this.axes[4] !== undefined && this.axes[4] > -1) ? (this.axes[4] + 1) / 2 : 0;
      rawLin = rt - lt;
      // In trigger mode, use Left Stick X for steering
      rawAng = this.axes[0] || 0;
      if (m.angular && m.angular.inverted) rawAng = -rawAng;
    } else {
      // Stick Mode (Default)
      // Linear: Left Stick Y (1)
      rawLin = this.axes[m.linear?.axis ?? 1] || 0;
      if (m.linear?.inverted) rawLin = -rawLin;
      
      // Angular: Right Stick X (2)
      rawAng = this.axes[m.angular?.axis ?? 2] || 0;
      if (m.angular?.inverted) rawAng = -rawAng;
    }

    if (this.buttons[12]) rawLin = 1;
    else if (this.buttons[13]) rawLin = -1;

    if (this.buttons[14]) rawAng = -1;
    else if (this.buttons[15]) rawAng = 1;

    const newLinear = rawLin * this.speedScale * this.maxLinearSpeed;
    const newAngular = rawAng * this.speedScale * this.maxAngularSpeed;

    // Only send if changed beyond threshold
    const linDiff = Math.abs(newLinear - this.linearSpeed);
    const angDiff = Math.abs(newAngular - this.angularSpeed);

    if (linDiff > this.changeThreshold * this.maxLinearSpeed ||
        angDiff > this.changeThreshold * this.maxAngularSpeed) {
      this.linearSpeed = newLinear;
      this.angularSpeed = newAngular;

      if (Math.abs(this.linearSpeed) < 0.005 && Math.abs(this.angularSpeed) < 0.005) {
        this._sendCommand('ChassisStopEvent', {});
      } else {
        this._sendCommand('ChassisMoveEvent', {
          linear_speed: Math.round(this.linearSpeed * 1000) / 1000,
          angular_speed: Math.round(this.angularSpeed * 1000) / 1000,
        });
      }
    }
  }

  // --- Button Handling ---

  _handleButtonDown(index, value) {
    if (!this.enabled) return;
    const bm = this.mapping.buttons;

    for (const [action, cfg] of Object.entries(bm)) {
      if (cfg.btn === index) {
        this._executeButtonAction(action, index, value);
        return;
      }
    }
  }

  _executeButtonAction(action, btnIndex, value) {
    const dogActions = this._serverConfig?.dog_actions || [];
    const rgbPresets = [
      [[0, 255, 0, 0], [1, 255, 0, 0]],
      [[0, 0, 255, 0], [1, 0, 255, 0]],
      [[0, 0, 0, 255], [1, 0, 0, 255]],
      [[0, 255, 255, 0], [1, 255, 255, 0]],
      [[0, 0, 255, 255], [1, 0, 255, 255]],
      [[0, 0, 0, 0], [1, 0, 0, 0]],
    ];
    const stanceParams = () => ({
      height: this.dogState.height,
      pitch: this.dogState.pitch,
      roll: this.dogState.roll,
      x_shift: this.dogState.x_shift,
      run_time: 300,
    });

    switch (action) {
      case 'emergency_stop':
        this._sendCommand('ChassisStopEvent', { emergency: true });
        this.linearSpeed = 0;
        this.angularSpeed = 0;
        if (this.vibrationEnabled) this._vibrate(200);
        break;

      case 'buzzer':
        this._sendCommand('BuzzerEvent', { frequency: 1000, duration: 0.3 });
        break;

      case 'led_toggle':
        this._ledOn = !this._ledOn;
        this._sendCommand('LEDEvent', { on: this._ledOn });
        break;

      case 'rgb_toggle':
        this._rgbIndex = (this._rgbIndex + 1) % rgbPresets.length;
        this._sendCommand('RGBEvent', { colors: rgbPresets[this._rgbIndex] });
        break;

      case 'speed_down':
        this.speedScale = Math.max(0.1, Math.round((this.speedScale - 0.1) * 10) / 10);
        if (this.vibrationEnabled) this._vibrate(50);
        break;

      case 'speed_up':
        this.speedScale = Math.min(1.0, Math.round((this.speedScale + 0.1) * 10) / 10);
        if (this.vibrationEnabled) this._vibrate(50);
        break;

      case 'height_down':
        this.dogState.height = Math.max(-15.0, Math.min(-5.0, this.dogState.height - 1.0));
        this._sendCommand('PuppyStanceEvent', stanceParams());
        break;

      case 'height_up':
        this.dogState.height = Math.max(-15.0, Math.min(-5.0, this.dogState.height + 1.0));
        this._sendCommand('PuppyStanceEvent', stanceParams());
        break;

      case 'pitch_down':
        this.dogState.pitch = Math.max(-30.0, Math.min(30.0, this.dogState.pitch - 5.0));
        this._sendCommand('PuppyStanceEvent', stanceParams());
        break;

      case 'pitch_up':
        this.dogState.pitch = Math.max(-30.0, Math.min(30.0, this.dogState.pitch + 5.0));
        this._sendCommand('PuppyStanceEvent', stanceParams());
        break;

      case 'gait_cycle': {
        const gaits = ['fast', 'slow', 'trot', 'walk', 'amble', 'crawl'];
        const nextIndex = (gaits.indexOf(this.dogState.gait) + 1 + gaits.length) % gaits.length;
        this.dogState.gait = gaits[nextIndex];
        this._sendCommand('PuppyGaitEvent', { gait_name: this.dogState.gait });
        break;
      }

      case 'go_home':
        this.dogState = { height: -10.0, pitch: 0.0, roll: 0.0, x_shift: -0.5, gait: 'fast' };
        this._sendCommand('PuppyGoHomeEvent', { run_time: 300 });
        break;

      case 'action_cycle':
        if (!dogActions.length) break;
        this._dogActionIndex = (this._dogActionIndex + 1) % dogActions.length;
        this._sendCommand('PuppyActionEvent', {
          action_name: dogActions[this._dogActionIndex],
          wait: false,
        });
        break;
    }

    if (this.onButtonAction) this.onButtonAction(action, btnIndex);
  }

  // --- Command Sending ---

  _sendCommand(eventType, params) {
    this._sendCount++;
    this._sendRateCounter++;
    if (this.onCommand) this.onCommand(eventType, params);
  }

  // --- Vibration ---

  _vibrate(duration) {
    try {
      const gps = navigator.getGamepads();
      const gp = gps[this.activeIndex];
      if (gp && gp.vibrationActuator) {
        gp.vibrationActuator.playEffect('dual-rumble', {
          duration: duration,
          strongMagnitude: 0.5,
          weakMagnitude: 0.5,
        }).catch(() => {});
      }
    } catch (e) { /* vibration not supported */ }
  }

  // --- Settings Persistence ---

  _loadSettings() {
    try {
      const s = localStorage.getItem('ac_gamepad_settings');
      if (s) {
        const obj = JSON.parse(s);
        if (obj.deadzone !== undefined) this.deadzone = obj.deadzone;
        if (obj.speedScale !== undefined) this.speedScale = obj.speedScale;
        if (obj.maxLinearSpeed !== undefined) this.maxLinearSpeed = obj.maxLinearSpeed;
        if (obj.maxAngularSpeed !== undefined) this.maxAngularSpeed = obj.maxAngularSpeed;
        if (obj.pollRate !== undefined) this.pollRate = obj.pollRate;
        if (obj.vibrationEnabled !== undefined) this.vibrationEnabled = obj.vibrationEnabled;
        if (obj.enabled !== undefined) this.enabled = obj.enabled;
      }
      const m = localStorage.getItem('ac_gamepad_mapping');
      if (m) this.mapping = JSON.parse(m);
    } catch (e) { /* ignore corrupt data */ }
  }

  saveSettings() {
    try {
      localStorage.setItem('ac_gamepad_settings', JSON.stringify({
        deadzone: this.deadzone,
        speedScale: this.speedScale,
        maxLinearSpeed: this.maxLinearSpeed,
        maxAngularSpeed: this.maxAngularSpeed,
        pollRate: this.pollRate,
        vibrationEnabled: this.vibrationEnabled,
        enabled: this.enabled,
      }));
    } catch (e) {}
  }

  saveMapping() {
    try {
      localStorage.setItem('ac_gamepad_mapping', JSON.stringify(this.mapping));
    } catch (e) {}
  }

  resetMapping() {
    this.mapping = GamepadManager.defaultMapping(this.platformKey);
    localStorage.removeItem('ac_gamepad_mapping');
  }

  // --- Info ---

  getActiveGamepad() {
    return this.activeIndex !== null ? this.gamepads[this.activeIndex] : null;
  }

  isConnected() {
    return Object.keys(this.gamepads).length > 0;
  }
}
