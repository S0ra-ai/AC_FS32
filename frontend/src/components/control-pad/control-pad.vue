<template>
  <view class="control-pad">
    <view
      class="pad-area"
      @touchstart="onTouchStart"
      @touchmove.prevent="onTouchMove"
      @touchend="onTouchEnd"
    >
      <!-- 背景圆 -->
      <view class="pad-bg" />
      <!-- 方向指示 -->
      <text class="dir-label top">前</text>
      <text class="dir-label bottom">后</text>
      <text class="dir-label left">左</text>
      <text class="dir-label right">右</text>
      <!-- 摇杆 -->
      <view
        class="joystick"
        :style="{
          transform: `translate(${stickX}rpx, ${stickY}rpx)`,
        }"
      />
    </view>
    <!-- 速度显示 -->
    <view class="speed-info" v-if="active">
      <text class="speed-text">{{ dirLabel }} | {{ speedPct }}%</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'

const emit = defineEmits<{
  (e: 'command', payload: { direction: string; speed: number }): void
}>()

const stickX = ref(0)
const stickY = ref(0)
const active = ref(false)

const PAD_RADIUS = 120 // rpx，摇杆活动半径
let padCenterX = 0
let padCenterY = 0
let timer: ReturnType<typeof setInterval> | null = null

const dirLabel = computed(() => {
  if (!active.value) return ''
  const x = stickX.value
  const y = stickY.value
  const absX = Math.abs(x)
  const absY = Math.abs(y)
  if (absX < 20 && absY < 20) return '停'
  if (absY > absX) return y < 0 ? '前进' : '后退'
  return x > 0 ? '右转' : '左转'
})

const speedPct = computed(() => {
  const dist = Math.sqrt(stickX.value ** 2 + stickY.value ** 2)
  return Math.min(100, Math.round((dist / PAD_RADIUS) * 100))
})

function onTouchStart(e: any) {
  const touch = e.touches[0]
  const rect = e.currentTarget
  // 使用触摸点作为中心参考
  padCenterX = touch.clientX
  padCenterY = touch.clientY
  active.value = true

  // 定时发送指令
  timer = setInterval(() => {
    if (active.value) emitCommand()
  }, 100)
}

function onTouchMove(e: any) {
  const touch = e.touches[0]
  const dx = touch.clientX - padCenterX
  const dy = touch.clientY - padCenterY

  // rpx 换算（大约 2x 比例）
  let rx = dx * 2
  let ry = dy * 2

  // 限制在半径内
  const dist = Math.sqrt(rx ** 2 + ry ** 2)
  if (dist > PAD_RADIUS) {
    rx = (rx / dist) * PAD_RADIUS
    ry = (ry / dist) * PAD_RADIUS
  }

  stickX.value = Math.round(rx)
  stickY.value = Math.round(ry)
}

function onTouchEnd() {
  active.value = false
  stickX.value = 0
  stickY.value = 0
  if (timer) { clearInterval(timer); timer = null }
  emit('command', { direction: 'stop', speed: 0 })
}

function emitCommand() {
  const x = stickX.value / PAD_RADIUS
  const y = -stickY.value / PAD_RADIUS // 向上为正
  const speed = Math.min(1, Math.sqrt(x ** 2 + y ** 2))

  let direction = 'stop'
  if (speed > 0.15) {
    const angle = Math.atan2(y, x) * (180 / Math.PI)
    if (angle > 45 && angle < 135) direction = 'forward'
    else if (angle < -45 && angle > -135) direction = 'backward'
    else if (angle >= -45 && angle <= 45) direction = 'right'
    else direction = 'left'
  }

  emit('command', { direction, speed: Math.round(speed * 100) / 100 })
}
</script>

<style scoped>
.control-pad { display: flex; flex-direction: column; align-items: center; padding: 24rpx 0; }
.pad-area {
  width: 320rpx; height: 320rpx; position: relative;
  display: flex; align-items: center; justify-content: center;
}
.pad-bg {
  width: 280rpx; height: 280rpx; border-radius: 50%;
  background: #f5f5f5; border: 2rpx solid #e5e7eb;
  position: absolute; top: 50%; left: 50%;
  transform: translate(-50%, -50%);
}
.joystick {
  width: 80rpx; height: 80rpx; border-radius: 50%;
  background: #4361ee; z-index: 2;
  box-shadow: 0 4rpx 16rpx rgba(67, 97, 238, 0.3);
}
.dir-label {
  position: absolute; font-size: 22rpx; color: #999; z-index: 1;
}
.dir-label.top { top: 0; left: 50%; transform: translateX(-50%); }
.dir-label.bottom { bottom: 0; left: 50%; transform: translateX(-50%); }
.dir-label.left { left: 0; top: 50%; transform: translateY(-50%); }
.dir-label.right { right: 0; top: 50%; transform: translateY(-50%); }
.speed-info { margin-top: 16rpx; }
.speed-text { font-size: 24rpx; color: #666; }
</style>
