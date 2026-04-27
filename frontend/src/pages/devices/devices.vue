<template>
  <view class="page">
    <desktop-sidebar />
    <bottom-tab-bar />

    <!-- 头部 -->
    <view class="header">
      <text class="header-title">设备管理</text>
      <button class="header-btn" @click="showRegisterModal = true">+ 注册</button>
    </view>

    <!-- 搜索栏 -->
    <view class="search-bar">
      <input
        type="text"
        class="search-input"
        placeholder="搜索设备名称或 ID..."
        :value="searchQuery"
        @input="onSearchInput"
      />
      <button class="search-clear" v-if="searchQuery" @click="searchQuery = ''" aria-label="清除搜索">
        <BaseIcon name="x" :size="16" aria-hidden />
      </button>
    </view>

    <!-- 分组选项 -->
    <view class="filter-bar">
      <view
        :class="['filter-btn', { active: groupBy === 'status' }]"
        @click="groupBy = 'status'"
      >
        按状态
      </view>
      <view
        :class="['filter-btn', { active: groupBy === 'type' }]"
        @click="groupBy = 'type'"
      >
        按类型
      </view>
    </view>

    <!-- 设备列表 -->
    <scroll-view
      class="content"
      scroll-y
      @refresherrefresh="onRefresh"
      :refresher-triggered="refreshing"
      refresher-enabled
    >
      <skeleton v-if="loading" variant="list" :lines="5" />

      <view v-else-if="Object.keys(groupedDevices).length === 0" class="empty-state">
        <BaseIcon class="empty-icon" name="device" :size="32" :stroke-width="1.8" aria-hidden />
        <text class="empty-text">{{ searchQuery ? '未找到匹配的设备' : '暂无设备' }}</text>
        <button class="empty-btn" @click="showRegisterModal = true">
          {{ searchQuery ? '清除搜索' : '注册新设备' }}
        </button>
      </view>

      <view v-else>
        <device-group
          v-for="(devices, group) in groupedDevices"
          :key="group"
          :title="getGroupTitle(group as string)"
          :devices="devices"
          @favorite="onFavorite"
          @control="onControl"
          @detail="goToDetail"
        />
      </view>

      <view style="height: 100rpx;" />
    </scroll-view>

    <!-- 注册弹窗 -->
    <view v-if="showRegisterModal" class="modal-overlay" @click="showRegisterModal = false">
      <view class="modal-content" @click.stop>
        <text class="modal-title">注册新设备</text>

        <view class="form-group">
          <label class="form-label">设备名称</label>
          <input
            type="text"
            class="form-input"
            placeholder="输入设备名称"
            v-model="newDevice.name"
          />
        </view>

        <view class="form-group">
          <label class="form-label">平台类型</label>
          <view class="platform-options">
            <button
              v-for="(name, index) in platformOptions"
              :key="index"
              :class="['platform-btn', { active: newDevice.platform === index }]"
              @click="newDevice.platform = index"
            >
              {{ name }}
            </button>
          </view>
        </view>

        <view class="modal-actions">
          <button class="btn btn-secondary" @click="showRegisterModal = false">
            取消
          </button>
          <button class="btn btn-primary" @click="handleRegister" :disabled="registering">
            {{ registering ? '注册中...' : '注册' }}
          </button>
        </view>
      </view>
    </view>

    <!-- Toast -->
    <toast ref="toastRef" />
  </view>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useDeviceList } from '@/composables/useDeviceList'
import { useDeviceStore } from '@/store/device'
import { deviceApi } from '@/api/modules/device'
import Toast from '@/components/Toast.vue'
import BaseIcon from '@/components/_base/Icon.vue'

const deviceStore = useDeviceStore()
const deviceList = useDeviceList()
const toastRef = ref<InstanceType<typeof Toast>>()

const loading = ref(true)
const refreshing = ref(false)
const showRegisterModal = ref(false)
const registering = ref(false)
const searchQuery = ref('')
const groupBy = ref<'status' | 'type'>('status')

const newDevice = reactive({ name: '', platform: 1 })
const platformOptions = ['测试平台', '小车', '小狗']

const groupedDevices = deviceList.groupedDevices
const loading_list = deviceList.loading

function getGroupTitle(group: string): string {
  const titles: Record<string, string> = {
    online: '在线设备',
    offline: '离线设备',
    test: '测试平台',
    car: '小车',
    dog: '小狗',
    unknown: '其他',
  }
  return titles[group] || group
}

function onSearchInput(e: any) {
  searchQuery.value = e.detail.value
  deviceList.setSearchQuery(e.detail.value)
}

function onRefresh() {
  refreshing.value = true
  deviceList.fetchDevices().finally(() => {
    refreshing.value = false
    toastRef.value?.show({
      message: '已刷新',
      type: 'success',
      duration: 1000,
    })
  })
}

async function handleRegister() {
  if (!newDevice.name.trim()) {
    toastRef.value?.show({
      message: '请输入设备名称',
      type: 'warning',
    })
    return
  }

  registering.value = true
  try {
    await deviceApi.register(newDevice)
    toastRef.value?.show({
      message: '注册成功',
      type: 'success',
    })
    showRegisterModal.value = false
    newDevice.name = ''
    newDevice.platform = 1
    await deviceList.fetchDevices()
  } catch (e: any) {
    toastRef.value?.show({
      message: e.message || '注册失败',
      type: 'error',
    })
  } finally {
    registering.value = false
  }
}

function goToDetail(id: string) {
  uni.navigateTo({ url: `/pages/devices/detail?id=${id}` })
}

function onFavorite(id: string) {
  toastRef.value?.show({
    message: '已收藏',
    type: 'success',
    duration: 1000,
  })
}

function onControl(id: string) {
  uni.navigateTo({ url: `/pages/devices/detail?id=${id}&tab=control` })
}

onMounted(async () => {
  loading.value = true
  await deviceList.fetchDevices()
  loading.value = false
})
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background: #f5f7fa;
}

.header {
  background: #fff;
  padding: 16rpx 24rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid #f0f0f0;
  margin-top: 44px;
}

.header-title {
  font-size: 32rpx;
  font-weight: bold;
  color: #333;
}

.header-btn {
  padding: 8rpx 16rpx;
  background: #4361ee;
  color: #fff;
  border-radius: 8rpx;
  border: none;
  font-size: 24rpx;
  font-weight: bold;
  cursor: pointer;
}

.search-bar {
  display: flex;
  align-items: center;
  padding: 12rpx 24rpx;
  background: #fff;
  border-bottom: 1px solid #f0f0f0;
  gap: 8rpx;
}

.search-input {
  flex: 1;
  padding: 12rpx 16rpx;
  border: 1px solid #ddd;
  border-radius: 8rpx;
  font-size: 26rpx;
}

.search-clear {
  padding: 8rpx 12rpx;
  background: #f0f0f0;
  border: none;
  border-radius: 6rpx;
  font-size: 24rpx;
  cursor: pointer;
}

.filter-bar {
  display: flex;
  gap: 8rpx;
  padding: 12rpx 24rpx;
  background: #fff;
  border-bottom: 1px solid #f0f0f0;
}

.filter-btn {
  padding: 8rpx 16rpx;
  border: 1px solid #ddd;
  border-radius: 8rpx;
  background: #f9f9f9;
  color: #666;
  font-size: 24rpx;
  cursor: pointer;
  transition: all 0.2s;
}

.filter-btn.active {
  background: #4361ee;
  color: #fff;
  border-color: #4361ee;
}

.content {
  flex: 1;
  overflow-y: auto;
  background: #f5f7fa;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80rpx 40rpx;
  text-align: center;
}

.empty-icon {
  margin-bottom: 16rpx;
  color: #999;
}

.empty-text {
  font-size: 28rpx;
  color: #999;
  margin-bottom: 32rpx;
}

.empty-btn {
  padding: 12rpx 32rpx;
  background: #4361ee;
  color: #fff;
  border-radius: 8rpx;
  border: none;
  font-size: 26rpx;
  font-weight: bold;
  cursor: pointer;
}

.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: flex-end;
  z-index: 1001;
}

.modal-content {
  width: 100%;
  background: #fff;
  border-radius: 24rpx 24rpx 0 0;
  padding: 24rpx;
  max-height: 80vh;
  overflow-y: auto;
}

.modal-title {
  display: block;
  font-size: 32rpx;
  font-weight: bold;
  color: #333;
  margin-bottom: 24rpx;
}

.form-group {
  margin-bottom: 20rpx;
}

.form-label {
  display: block;
  font-size: 24rpx;
  color: #666;
  margin-bottom: 8rpx;
  font-weight: bold;
}

.form-input {
  width: 100%;
  padding: 12rpx 16rpx;
  border: 1px solid #ddd;
  border-radius: 8rpx;
  font-size: 26rpx;
  box-sizing: border-box;
}

.platform-options {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12rpx;
}

.platform-btn {
  padding: 16rpx 12rpx;
  border: 2px solid #ddd;
  border-radius: 8rpx;
  background: #f9f9f9;
  color: #666;
  font-size: 24rpx;
  font-weight: bold;
  cursor: pointer;
  transition: all 0.2s;
}

.platform-btn.active {
  border-color: #4361ee;
  background: #e8ebff;
  color: #4361ee;
}

.modal-actions {
  display: flex;
  gap: 12rpx;
  margin-top: 32rpx;
  padding-top: 24rpx;
  border-top: 1px solid #f0f0f0;
}

.btn {
  flex: 1;
  padding: 12rpx 24rpx;
  border: none;
  border-radius: 8rpx;
  font-size: 26rpx;
  font-weight: bold;
  cursor: pointer;
  transition: all 0.2s;
}

.btn-secondary {
  background: #f0f0f0;
  color: #333;
}

.btn-secondary:active {
  background: #e0e0e0;
}

.btn-primary {
  background: #4361ee;
  color: #fff;
}

.btn-primary:active:not(:disabled) {
  background: #3a51d4;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

@media (min-width: 768px) {
  .modal-overlay {
    align-items: center;
    justify-content: center;
  }

  .modal-content {
    width: 400rpx;
    max-height: 70vh;
    border-radius: 12rpx;
  }
}
</style>
