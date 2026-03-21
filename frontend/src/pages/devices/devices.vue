<template>
  <view class="page">
    <desktop-sidebar />
    <!-- 顶部导航栏 -->
    <tm-navbar title="设备管理" :showNavBack="false">
      <template #right>
        <tm-button icon="add-line" btnIcon size="s" round="50" @click="showRegister = true" />
      </template>
    </tm-navbar>

    <scroll-view scroll-y class="content" @refresherrefresh="onRefresh" :refresher-triggered="refreshing" refresher-enabled>
      <!-- 设备列表 -->
      <view v-if="deviceStore.devices.length > 0">
        <tm-sheet
          v-for="device in deviceStore.devices"
          :key="device.id"
          :margin="[16, 16]"
          :padding="[24, 24]"
          :round="12"
          @click="goToDetail(device.id)"
        >
          <view class="device-row">
            <view class="device-info">
              <view class="device-name-row">
                <tm-text :font-size="30" :font-weight="600" :label="device.name" />
                <tm-tag
                  :color="device.status === 'online' ? 'green' : 'grey'"
                  size="xs"
                  style="margin-left: 12rpx;"
                >{{ device.status === 'online' ? '在线' : '离线' }}</tm-tag>
              </view>
              <tm-text :font-size="24" color="grey" :label="getPlatformName(device.platform)" class="meta-line" />
              <tm-text
                v-if="device.last_heartbeat"
                :font-size="24"
                color="grey"
                :label="'最近心跳: ' + formatTime(device.last_heartbeat)"
                class="meta-line"
              />
              <view v-if="device.status === 'online' && device.battery !== undefined" class="meta-line">
                <tm-text :font-size="24" color="grey" :label="'🔋 ' + device.battery + '%'" />
              </view>
            </view>
            <tm-icon name="arrow-right-s-line" :font-size="36" color="grey" />
          </view>
        </tm-sheet>
      </view>

      <!-- 空状态 -->
      <tm-sheet
        v-else-if="!deviceStore.loading"
        :margin="[32, 80]"
        :padding="[48, 48]"
        :round="12"
      >
        <view class="empty-state">
          <tm-icon name="smartphone-line" :font-size="80" color="grey" />
          <tm-text :font-size="30" color="grey" label="暂无设备" class="empty-title" />
          <tm-text :font-size="24" color="grey" label="点击右上角 + 注册新设备" />
        </view>
      </tm-sheet>

      <view style="height: 40rpx;" />
    </scroll-view>

    <!-- 注册弹窗 -->
    <tm-modal
      :show="showRegister"
      title="注册新设备"
      @confirm="handleRegister"
      @cancel="showRegister = false"
      @update:show="showRegister = $event"
    >
      <view class="modal-body">
        <tm-text :font-size="26" color="grey" label="设备名称" class="field-label" />
        <tm-input v-model="newDevice.name" placeholder="输入设备名称" />

        <tm-text :font-size="26" color="grey" label="平台类型" class="field-label" />
        <view class="platform-row">
          <tm-button
            size="s"
            :skin="newDevice.platform === 0 ? 'normal' : 'outlined'"
            @click="newDevice.platform = 0"
          >🧪 测试</tm-button>
          <tm-button
            size="s"
            :skin="newDevice.platform === 1 ? 'normal' : 'outlined'"
            @click="newDevice.platform = 1"
          >🚗 小车</tm-button>
          <tm-button
            size="s"
            :skin="newDevice.platform === 2 ? 'normal' : 'outlined'"
            @click="newDevice.platform = 2"
          >🐕 小狗</tm-button>
        </view>
      </view>
    </tm-modal>
  </view>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getStatusBarHeight, getPlatformName } from '@/utils/platform'
import { useDeviceStore } from '@/store/device'

const statusBarHeight = getStatusBarHeight()
const deviceStore = useDeviceStore()
const refreshing = ref(false)
const showRegister = ref(false)
const registering = ref(false)

const newDevice = ref({ name: '', platform: 1 })

onMounted(() => {
  deviceStore.fetchDevices()
})

async function onRefresh() {
  refreshing.value = true
  await deviceStore.fetchDevices()
  refreshing.value = false
}

function goToDetail(id: string) {
  uni.navigateTo({ url: `/pages/devices/detail?id=${id}` })
}

async function handleRegister() {
  if (!newDevice.value.name.trim()) {
    uni.showToast({ title: '请输入设备名称', icon: 'none' })
    return
  }
  registering.value = true
  try {
    await deviceStore.registerDevice(newDevice.value)
    showRegister.value = false
    newDevice.value = { name: '', platform: 1 }
    uni.showToast({ title: '注册成功', icon: 'success' })
  } catch (e: any) {
    uni.showToast({ title: e.message || '注册失败', icon: 'none' })
  } finally {
    registering.value = false
  }
}

function formatTime(ts: string) {
  const d = new Date(ts)
  return `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`
}
</script>

<style scoped>
.content { flex: 1; }
.device-row { display: flex; align-items: center; }
.device-info { flex: 1; }
.device-name-row { display: flex; align-items: center; }
.meta-line { margin-top: 8rpx; }
.empty-state { display: flex; flex-direction: column; align-items: center; padding: 40rpx 0; }
.empty-title { margin: 16rpx 0 8rpx; }
.modal-body { padding: 16rpx 0; }
.field-label { margin-bottom: 8rpx; }
.platform-row { display: flex; gap: 16rpx; margin-top: 8rpx; }

@media screen and (min-width: 768px) {
  .device-list {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 16px;
  }
}
</style>
