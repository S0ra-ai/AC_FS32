<template><slot /></template>

<script setup lang="ts">
import { showToast, successToast, errorToast, warningToast, infoToast, loadingToast, removeToast, clearToasts, type ToastOptions } from '@/utils/toast'

defineExpose({ showToast, successToast, errorToast, warningToast, infoToast, loadingToast, removeToast, clearToasts })
export type { ToastOptions }
</script>
