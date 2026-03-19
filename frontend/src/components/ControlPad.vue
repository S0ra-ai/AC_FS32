<template>
  <div class="control-pad">
    <div class="pad-row">
      <div class="pad-spacer" />
      <el-button
        type="primary"
        :icon="Top"
        class="pad-btn"
        @mousedown="sendMove('forward')"
        @mouseup="sendMove('stop')"
      >
        前进
      </el-button>
      <div class="pad-spacer" />
    </div>
    <div class="pad-row">
      <el-button
        type="primary"
        :icon="Back"
        class="pad-btn"
        @mousedown="sendMove('turn_left')"
        @mouseup="sendMove('stop')"
      >
        左转
      </el-button>
      <el-button
        type="danger"
        :icon="Close"
        class="pad-btn pad-stop"
        @click="sendMove('stop')"
      >
        停止
      </el-button>
      <el-button
        type="primary"
        :icon="Right"
        class="pad-btn"
        @mousedown="sendMove('turn_right')"
        @mouseup="sendMove('stop')"
      >
        右转
      </el-button>
    </div>
    <div class="pad-row">
      <div class="pad-spacer" />
      <el-button
        type="primary"
        :icon="Bottom"
        class="pad-btn"
        @mousedown="sendMove('backward')"
        @mouseup="sendMove('stop')"
      >
        后退
      </el-button>
      <div class="pad-spacer" />
    </div>
  </div>
</template>

<script setup>
import { api } from '@/api'
import { ElMessage } from 'element-plus'
import { Top, Bottom, Back, Right, Close } from '@element-plus/icons-vue'

const props = defineProps({
  deviceId: { type: String, required: true },
})

async function sendMove(direction) {
  try {
    await api.sendCommand(props.deviceId, { type: 'move', params: { direction } })
  } catch {
    ElMessage.error('指令发送失败')
  }
}
</script>

<style scoped>
.control-pad {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 16px 0;
}

.pad-row {
  display: flex;
  gap: 8px;
  align-items: center;
}

.pad-btn {
  width: 80px;
  height: 56px;
}

.pad-stop {
  border-radius: 50%;
  width: 56px;
  height: 56px;
}

.pad-spacer {
  width: 80px;
  height: 56px;
}
</style>
