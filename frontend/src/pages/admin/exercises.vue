<template>
  <view class="page">
    <tm-navbar title="运动项目" :left-icon="true" />

    <scroll-view scroll-y class="content" @refresherrefresh="onRefresh" :refresher-triggered="refreshing" refresher-enabled>
      <view class="top-bar">
        <tm-button size="n" @click="openCreate">新增项目</tm-button>
        <tm-tag color="blue" size="s" v-if="exercises.length > 0">{{ exercises.length }} 个项目</tm-tag>
      </view>

      <!-- 运动项目列表 -->
      <view v-if="exercises.length > 0">
        <tm-sheet
          v-for="ex in exercises"
          :key="ex.id"
          :margin="[16, 12]"
          :padding="[24, 24]"
          :round="12"
        >
          <view class="exercise-row">
            <text class="exercise-emoji">{{ getExerciseEmoji(ex.name) }}</text>
            <view class="exercise-info">
              <view class="exercise-header">
                <tm-text :font-size="30" :font-weight="600" :label="ex.name" />
                <tm-tag :color="ex.status === 'active' ? 'green' : 'grey'" size="xs">
                  {{ ex.status === 'active' ? '启用' : '停用' }}
                </tm-tag>
              </view>
              <tm-text :font-size="24" color="grey" :label="'单位: ' + ex.unit" class="meta-line" />
              <tm-text v-if="ex.description" :font-size="24" color="grey" :label="ex.description" class="meta-line" />
            </view>
          </view>
          <view class="exercise-actions">
            <tm-button size="xs" skin="outlined" @click="openEdit(ex)">编辑</tm-button>
            <tm-button
              size="xs"
              :skin="ex.status === 'active' ? 'outlined' : 'normal'"
              @click="toggleStatus(ex)"
            >{{ ex.status === 'active' ? '停用' : '启用' }}</tm-button>
          </view>
        </tm-sheet>
      </view>

      <!-- 空状态 -->
      <tm-sheet v-else-if="!loading" :margin="[32, 80]" :padding="[48, 48]" :round="12">
        <view class="empty-state">
          <BaseIcon class="empty-emoji" name="dumbbell" :size="40" aria-hidden />
          <tm-text :font-size="30" color="grey" label="暂无运动项目" class="empty-title" />
          <tm-text :font-size="24" color="grey" label="点击上方按钮新增项目" />
        </view>
      </tm-sheet>

      <view style="height: 40rpx;" />
    </scroll-view>

    <!-- 创建/编辑弹窗 -->
    <tm-modal
      :show="showFormModal"
      :title="editingId ? '编辑项目' : '新增项目'"
      @confirm="handleSave"
      @cancel="showFormModal = false"
      @update:show="showFormModal = $event"
    >
      <view class="modal-body">
        <tm-text :font-size="26" color="grey" label="项目名称" class="field-label" />
        <tm-input v-model="form.name" placeholder="如: 仰卧起坐" />

        <tm-text :font-size="26" color="grey" label="计量单位" class="field-label" />
        <tm-input v-model="form.unit" placeholder="如: 个、秒、米" />

        <tm-text :font-size="26" color="grey" label="描述（可选）" class="field-label" />
        <textarea
          :value="form.description"
          @input="form.description = ($event as any).detail.value"
          placeholder="项目描述..."
          class="desc-textarea"
          :maxlength="200"
        />
      </view>
    </tm-modal>
  </view>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { adminApi } from '@/api/modules/admin'
import BaseIcon from '@/components/_base/Icon.vue'

const emojiMap: Record<string, string> = {
  '仰卧起坐': '🏋️', '俯卧撑': '💪', '深蹲': '🦵',
  '平板支撑': '🧘', '跳绳': '🪢', '跑步': '🏃',
}
function getExerciseEmoji(name: string) { return emojiMap[name] || '🏅' }

const loading = ref(false)
const refreshing = ref(false)
const exercises = ref<any[]>([])

const showFormModal = ref(false)
const editingId = ref('')
const form = ref({ name: '', unit: '', description: '' })

onMounted(() => { fetchExercises() })

async function fetchExercises() {
  loading.value = true
  try {
    const res: any = await adminApi.getExerciseTypes()
    exercises.value = res.exercise_types || res.data || res || []
  } catch {
    uni.showToast({ title: '加载失败', icon: 'none' })
  } finally {
    loading.value = false
  }
}

async function onRefresh() {
  refreshing.value = true
  await fetchExercises()
  refreshing.value = false
}

function openCreate() {
  editingId.value = ''
  form.value = { name: '', unit: '', description: '' }
  showFormModal.value = true
}

function openEdit(ex: any) {
  editingId.value = ex.id
  form.value = { name: ex.name, unit: ex.unit, description: ex.description || '' }
  showFormModal.value = true
}

async function handleSave() {
  if (!form.value.name.trim()) {
    uni.showToast({ title: '请输入项目名称', icon: 'none' })
    return
  }
  if (!form.value.unit.trim()) {
    uni.showToast({ title: '请输入计量单位', icon: 'none' })
    return
  }
  try {
    const data: any = { name: form.value.name, unit: form.value.unit }
    if (form.value.description) data.description = form.value.description
    if (editingId.value) {
      await adminApi.updateExerciseType(editingId.value, data)
    } else {
      await adminApi.createExerciseType(data)
    }
    showFormModal.value = false
    uni.showToast({ title: editingId.value ? '更新成功' : '创建成功', icon: 'success' })
    fetchExercises()
  } catch (e: any) {
    uni.showToast({ title: e.message || '操作失败', icon: 'none' })
  }
}

async function toggleStatus(ex: any) {
  const newStatus = ex.status === 'active' ? 'inactive' : 'active'
  try {
    await adminApi.updateExerciseType(ex.id, { status: newStatus })
    uni.showToast({ title: newStatus === 'active' ? '已启用' : '已停用', icon: 'success' })
    fetchExercises()
  } catch (e: any) {
    uni.showToast({ title: e.message || '操作失败', icon: 'none' })
  }
}
</script>

<style scoped>
.content { flex: 1; }
.top-bar { display: flex; align-items: center; gap: 16rpx; padding: 24rpx 32rpx 0; }
.exercise-row { display: flex; align-items: flex-start; gap: 20rpx; }
.exercise-emoji { font-size: 40px; line-height: 1.2; }
.exercise-info { flex: 1; }
.exercise-header { display: flex; align-items: center; gap: 12rpx; }
.meta-line { margin-top: 6rpx; }
.exercise-actions { display: flex; gap: 12rpx; margin-top: 20rpx; justify-content: flex-end; }
.empty-state { display: flex; flex-direction: column; align-items: center; padding: 40rpx 0; }
.empty-emoji { color: #999; }
.empty-title { margin: 16rpx 0 8rpx; }
.modal-body { padding: 16rpx 0; }
.field-label { margin: 16rpx 0 8rpx; }
.desc-textarea {
  width: 100%;
  min-height: 120rpx;
  padding: 16rpx;
  border: 1px solid #e0e0e0;
  border-radius: 8rpx;
  font-size: 28rpx;
  background: #fafafa;
  box-sizing: border-box;
}
</style>
