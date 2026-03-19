<template>
  <div class="nav-sidebar">
    <div class="logo" @click="collapsed = !collapsed">
      <span v-if="!collapsed">AC_FS32</span>
      <span v-else>AC</span>
    </div>

    <el-menu
      :default-active="route.path"
      router
      :collapse="collapsed"
      background-color="#001529"
      text-color="#ffffffa6"
      active-text-color="#409eff"
      class="sidebar-menu"
    >
      <el-menu-item index="/dashboard">
        <el-icon><Odometer /></el-icon>
        <template #title>仪表盘</template>
      </el-menu-item>
      <el-menu-item index="/devices">
        <el-icon><Monitor /></el-icon>
        <template #title>设备管理</template>
      </el-menu-item>
      <el-menu-item index="/map">
        <el-icon><MapLocation /></el-icon>
        <template #title>地图</template>
      </el-menu-item>
      <el-menu-item index="/conversation">
        <el-icon><ChatDotRound /></el-icon>
        <template #title>对话</template>
      </el-menu-item>
      <el-menu-item index="/fitness">
        <el-icon><TrendCharts /></el-icon>
        <template #title>健身</template>
      </el-menu-item>
      <el-menu-item index="/settings">
        <el-icon><Setting /></el-icon>
        <template #title>设置</template>
      </el-menu-item>
    </el-menu>

    <div class="sidebar-footer">
      <el-button
        text
        class="logout-btn"
        @click="handleLogout"
      >
        <el-icon><SwitchButton /></el-icon>
        <span v-if="!collapsed">退出登录</span>
      </el-button>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import {
  Odometer,
  Monitor,
  MapLocation,
  ChatDotRound,
  TrendCharts,
  Setting,
  SwitchButton,
} from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const collapsed = ref(false)

function handleLogout() {
  authStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.nav-sidebar {
  display: flex;
  flex-direction: column;
  height: 100%;
  background-color: #001529;
}

.logo {
  height: 60px;
  line-height: 60px;
  text-align: center;
  color: #fff;
  font-size: 20px;
  font-weight: bold;
  cursor: pointer;
  border-bottom: 1px solid #ffffff1a;
  user-select: none;
}

.sidebar-menu {
  flex: 1;
  border-right: none;
}

.sidebar-menu:not(.el-menu--collapse) {
  width: 200px;
}

.sidebar-footer {
  padding: 12px;
  border-top: 1px solid #ffffff1a;
}

.logout-btn {
  width: 100%;
  color: #ffffffa6;
  justify-content: flex-start;
  gap: 8px;
}

.logout-btn:hover {
  color: #f56c6c;
}
</style>
