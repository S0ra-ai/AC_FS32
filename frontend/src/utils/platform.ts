/**
 * 平台检测辅助工具
 */

export function isH5(): boolean {
  // #ifdef H5
  return true
  // #endif
  // #ifndef H5
  return false
  // #endif
}

export function isApp(): boolean {
  // #ifdef APP-PLUS
  return true
  // #endif
  // #ifndef APP-PLUS
  return false
  // #endif
}

export function isMp(): boolean {
  // #ifdef MP
  return true
  // #endif
  // #ifndef MP
  return false
  // #endif
}

/** 获取状态栏高度 (px) */
export function getStatusBarHeight(): number {
  const sysInfo = uni.getSystemInfoSync()
  return sysInfo.statusBarHeight || 0
}

/** 获取导航栏总高度 (px) = 状态栏 + 44 */
export function getNavBarHeight(): number {
  return getStatusBarHeight() + 44
}

/** 平台类型常量 */
export const PLATFORM = {
  TEST: 0,
  CAR: 1,
  DOG: 2,
} as const

export function getPlatformName(type: number): string {
  switch (type) {
    case PLATFORM.TEST: return '测试平台'
    case PLATFORM.CAR: return '小车'
    case PLATFORM.DOG: return '四足机器人'
    default: return '未知'
  }
}
