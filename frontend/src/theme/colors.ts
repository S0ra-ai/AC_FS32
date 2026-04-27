/**
 * :brief 颜色系统定义
 * :desc 基于 Ant Design 官方色彩标准，针对项目需求微调，支持亮暗模式
 * :author AC_FS32
 * :date 2024/01/15
 * :version 1.1.0
 * :history
 *   1.1.0 - 2024/01/15
 *     :brief 扩展颜色系统，新增状态色、组件特定色、亮暗模式支持
 *   1.0.0 - 初始版本
 */

// 主色（Ant Design Blue）
export const PRIMARY = '#1890ff'
export const PRIMARY_HOVER = '#40a9ff'
export const PRIMARY_ACTIVE = '#096dd9'
export const PRIMARY_DISABLED = '#f5f5f5'

// 成功色（Ant Design Green）
export const SUCCESS = '#52c41a'
export const SUCCESS_HOVER = '#73d13d'
export const SUCCESS_ACTIVE = '#389e0d'

// 警告色（Ant Design Orange）
export const WARNING = '#faad14'
export const WARNING_HOVER = '#fbc02d'
export const WARNING_ACTIVE = '#d48806'

// 危险色（Ant Design Red）
export const DANGER = '#ff4d4f'
export const DANGER_HOVER = '#ff7875'
export const DANGER_ACTIVE = '#d9363e'

// 中性色（灰度）
export const NEUTRAL = {
  900: '#000000',  // 极深
  800: '#141414',  // 深黑
  700: '#262626',  // 深灰
  600: '#434343',  // 中深灰
  500: '#595959',  // 中灰
  400: '#8c8c8c',  // 浅中灰
  300: '#bfbf8f',  // 浅灰
  200: '#d9d9d9',  // 很浅灰
  100: '#f5f5f5',  // 极浅灰
  50:  '#fafafa',  // 接近白
  0:   '#ffffff',  // 纯白
} as const

// 文本色
export const TEXT = {
  primary: NEUTRAL[700],        // 主文本
  secondary: NEUTRAL[600],      // 次文本
  tertiary: NEUTRAL[500],       // 三级文本
  disabled: NEUTRAL[400],       // 禁用文本
  inverse: NEUTRAL[0],          // 反色文本（深背景上）
} as const

// 背景色
export const BACKGROUND = {
  primary: NEUTRAL[0],          // 主背景
  secondary: NEUTRAL[50],       // 次级背景
  tertiary: NEUTRAL[100],       // 三级背景
  overlay: 'rgba(0, 0, 0, 0.5)', // 覆盖层
} as const

// 边框色
export const BORDER = {
  primary: NEUTRAL[200],
  secondary: NEUTRAL[100],
  light: NEUTRAL[50],
} as const

// 状态色
export const STATUS = {
  online: SUCCESS,
  offline: NEUTRAL[400],
  warning: WARNING,
  error: DANGER,
  info: PRIMARY,
} as const

// 组件特定色
export const COMPONENT = {
  button: {
    text: TEXT.primary,
    bg: BACKGROUND.primary,
    border: BORDER.primary,
  },
  input: {
    bg: BACKGROUND.primary,
    border: BORDER.primary,
    focus: PRIMARY,
    error: DANGER,
  },
  card: {
    bg: BACKGROUND.primary,
    border: BORDER.secondary,
  },
  modal: {
    bg: BACKGROUND.primary,
    mask: 'rgba(0, 0, 0, 0.45)',
  },
  tooltip: {
    bg: NEUTRAL[800],
    text: NEUTRAL[0],
  },
} as const

// Palette 导出（用于 CSS 变量）
export const palette = {
  primary: PRIMARY,
  success: SUCCESS,
  warning: WARNING,
  danger: DANGER,
  neutral: NEUTRAL,
  text: TEXT,
  background: BACKGROUND,
  border: BORDER,
  status: STATUS,
  component: COMPONENT,
} as const

// 色彩工具函数
export function withAlpha(hex: string, alpha: number): string {
  const r = parseInt(hex.slice(1, 3), 16)
  const g = parseInt(hex.slice(3, 5), 16)
  const b = parseInt(hex.slice(5, 7), 16)
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}

// 亮暗模式支持
export const lightMode = palette
export const darkMode = {
  ...palette,
  text: {
    primary: NEUTRAL[50],
    secondary: NEUTRAL[200],
    tertiary: NEUTRAL[300],
    disabled: NEUTRAL[500],
    inverse: NEUTRAL[800],
  },
  background: {
    primary: NEUTRAL[800],
    secondary: NEUTRAL[700],
    tertiary: NEUTRAL[600],
    overlay: 'rgba(0, 0, 0, 0.8)',
  },
} as const

// 类型导出
export type ColorKey = keyof typeof palette
export type TextColorKey = keyof typeof TEXT
export type BgColorKey = keyof typeof BACKGROUND
export type BorderColorKey = keyof typeof BORDER

// 向后兼容导出（保持原有 API）
export const colors = {
  primary: PRIMARY,
  success: SUCCESS,
  warning: WARNING,
  danger: DANGER,
  info: PRIMARY,
  neutral: NEUTRAL,
  primaryLight: PRIMARY_HOVER,
  primaryDark: PRIMARY_ACTIVE,
  successLight: SUCCESS_HOVER,
  successDark: SUCCESS_ACTIVE,
  warningLight: WARNING_HOVER,
  warningDark: WARNING_ACTIVE,
  dangerLight: DANGER_HOVER,
  dangerDark: DANGER_ACTIVE,
  transparent: 'transparent',
  blackTransparent: (alpha: number) => `rgba(0, 0, 0, ${alpha})`,
  whiteTransparent: (alpha: number) => `rgba(255, 255, 255, ${alpha})`,
} as const

export const textColors = {
  primary: TEXT.primary,
  secondary: TEXT.secondary,
  tertiary: TEXT.tertiary,
  disabled: TEXT.disabled,
  inverse: TEXT.inverse,
} as const

export const bgColors = {
  primary: BACKGROUND.primary,
  secondary: BACKGROUND.secondary,
  tertiary: BACKGROUND.tertiary,
  disabled: BACKGROUND.tertiary,
  overlay: BACKGROUND.overlay,
} as const

export const borderColors = {
  default: BORDER.primary,
  light: BORDER.secondary,
  dark: BORDER.primary,
  focus: PRIMARY,
} as const

export default palette
