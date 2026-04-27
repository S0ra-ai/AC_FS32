/**
 * :brief 智巡 ZhiXun 设计令牌（Design Tokens）— TypeScript 常量
 * :desc 来源：iOS Human Interface Guidelines（Color / Typography / Materials / Layout）。
 *       与 tokens.scss 中的 CSS 变量一一对应，命名约定：
 *         TS 字段（camelCase）  ↔  CSS 变量 --<group>-<kebab-case>
 *       本文件仅导出常量与联合类型，不引入运行时副作用。
 *
 * :author Copilot (DS-01)
 * :date 2026-04-30
 * :version 1.0.0
 * :history
 *   1.0.0 - 2026-04-30
 *     :brief DS-01 首版：brand / neutralLight / neutralDark / material / typography
 *            / radius / spacing / shadow / motion 九组令牌
 */

// ============================================================================
// Brand —— 品牌色（iOS System Blue 体系）
// ============================================================================

export const brand = {
  /** iOS System Blue（主品牌色） */
  primary: '#007AFF',
  /** iOS System Blue Dark Variant（hover 态） */
  primaryHover: '#0A84FF',
  /** 主色按下态（手动加深） */
  primaryActive: '#0066D6',
  /** iOS System Teal Blue（强调色，用于次级 CTA） */
  accent: '#5AC8FA',
} as const

export type BrandToken = typeof brand[keyof typeof brand]

// ============================================================================
// Neutral Light —— 浅色模式中性色（iOS systemGroupedBackground 体系）
// ============================================================================

export const neutralLight = {
  /** iOS systemBackground —— 主背景（卡片/弹层） */
  bgPrimary: '#FFFFFF',
  /** iOS systemGroupedBackground —— 分组列表背景 */
  bgSecondary: '#F2F2F7',
  /** iOS secondarySystemGroupedBackground —— 分组内卡片背景 */
  bgTertiary: '#FFFFFF',
  /** iOS label —— 主文本（不透明黑） */
  textPrimary: '#000000',
  /** iOS secondaryLabel —— 次级文本 */
  textSecondary: 'rgba(60,60,67,0.60)',
  /** iOS tertiaryLabel —— 三级文本/占位符 */
  textTertiary: 'rgba(60,60,67,0.30)',
  /** iOS separator —— 分隔线 */
  separator: 'rgba(60,60,67,0.29)',
  /** iOS systemFill —— 半透明填充层（控件背景） */
  fillPrimary: 'rgba(120,120,128,0.20)',
} as const

export type NeutralLightToken = typeof neutralLight[keyof typeof neutralLight]

// ============================================================================
// Neutral Dark —— 深色模式中性色
// ============================================================================

export const neutralDark = {
  /** iOS systemBackground (Dark) */
  bgPrimary: '#000000',
  /** iOS secondarySystemBackground (Dark) */
  bgSecondary: '#1C1C1E',
  /** iOS tertiarySystemBackground (Dark) */
  bgTertiary: '#2C2C2E',
  /** iOS label (Dark) */
  textPrimary: '#FFFFFF',
  /** iOS secondaryLabel (Dark) */
  textSecondary: 'rgba(235,235,245,0.60)',
  /** iOS tertiaryLabel (Dark) */
  textTertiary: 'rgba(235,235,245,0.30)',
  /** iOS separator (Dark) */
  separator: 'rgba(84,84,88,0.65)',
  /** iOS systemFill (Dark) */
  fillPrimary: 'rgba(120,120,128,0.36)',
} as const

export type NeutralDarkToken = typeof neutralDark[keyof typeof neutralDark]

// ============================================================================
// Material —— 毛玻璃材质（需配合 backdrop-filter: blur(20px) saturate(180%)）
// ============================================================================

export const material = {
  light: {
    /** iOS UIBlurEffect.Style.thin */
    thin: 'rgba(255,255,255,0.55)',
    /** iOS UIBlurEffect.Style.regular */
    regular: 'rgba(255,255,255,0.72)',
    /** iOS UIBlurEffect.Style.thick */
    thick: 'rgba(255,255,255,0.85)',
    /** iOS UIBlurEffect.Style.chrome（导航栏/工具栏） */
    chrome: 'rgba(255,255,255,0.92)',
  },
  dark: {
    /** iOS UIBlurEffect.Style.thin (Dark) */
    thin: 'rgba(30,30,30,0.55)',
    /** iOS UIBlurEffect.Style.regular (Dark) */
    regular: 'rgba(30,30,30,0.72)',
    /** iOS UIBlurEffect.Style.thick (Dark) */
    thick: 'rgba(30,30,30,0.85)',
    /** iOS UIBlurEffect.Style.chrome (Dark) */
    chrome: 'rgba(30,30,30,0.92)',
  },
  /** 推荐配合使用的 backdrop-filter */
  backdropFilter: 'blur(20px) saturate(180%)',
} as const

export type MaterialLightToken = typeof material.light[keyof typeof material.light]
export type MaterialDarkToken = typeof material.dark[keyof typeof material.dark]

// ============================================================================
// Typography —— 字体栈与字号梯度（SF Pro Display / SF Pro Text）
// ============================================================================

export const fontFamily = {
  /** 系统字体栈：iOS/macOS 用 SF Pro，Android/Win 回退到平台无衬线 */
  system:
    '-apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "PingFang SC", "Helvetica Neue", Helvetica, Arial, "Microsoft YaHei", sans-serif',
  /** 等宽字体栈 */
  mono: '"SF Mono", Monaco, Menlo, Consolas, "Liberation Mono", monospace',
} as const

export type FontFamilyToken = typeof fontFamily[keyof typeof fontFamily]

/**
 * iOS HIG Type Ramp。每条三元组：[fontSize, lineHeight, fontWeight]
 * 单位：px（数值），fontWeight 数字。
 */
export const typography = {
  /** iOS Large Title */
  largeTitle: { fontSize: 34, lineHeight: 41, fontWeight: 700 },
  /** iOS Title 1 */
  title1: { fontSize: 28, lineHeight: 34, fontWeight: 700 },
  /** iOS Title 2 */
  title2: { fontSize: 22, lineHeight: 28, fontWeight: 700 },
  /** iOS Title 3 */
  title3: { fontSize: 20, lineHeight: 25, fontWeight: 600 },
  /** iOS Headline */
  headline: { fontSize: 17, lineHeight: 22, fontWeight: 600 },
  /** iOS Body（正文默认） */
  body: { fontSize: 17, lineHeight: 22, fontWeight: 400 },
  /** iOS Callout */
  callout: { fontSize: 16, lineHeight: 21, fontWeight: 400 },
  /** iOS Subheadline */
  subhead: { fontSize: 15, lineHeight: 20, fontWeight: 400 },
  /** iOS Footnote */
  footnote: { fontSize: 13, lineHeight: 18, fontWeight: 400 },
  /** iOS Caption 1 */
  caption1: { fontSize: 12, lineHeight: 16, fontWeight: 400 },
  /** iOS Caption 2 */
  caption2: { fontSize: 11, lineHeight: 13, fontWeight: 400 },
} as const

export type TypographyKey = keyof typeof typography
export type TypographyToken = typeof typography[TypographyKey]

// ============================================================================
// Radius —— 圆角（iOS continuous corner，单位 px）
// ============================================================================

export const radius = {
  /** 极小：tag/badge */
  xs: 4,
  /** 小：input/segmented control */
  sm: 8,
  /** 中：button/pill 输入框 */
  md: 10,
  /** 大：card */
  lg: 14,
  /** 超大：sheet/modal */
  xl: 18,
  /** 巨大：full-screen sheet 顶角 */
  xxl: 22,
  /** 胶囊：完全圆角 */
  pill: 9999,
} as const

export type RadiusKey = keyof typeof radius
export type RadiusToken = typeof radius[RadiusKey]

// ============================================================================
// Spacing —— 间距（4px 基准，iOS 8pt 网格的细化版）
// ============================================================================

export const spacing = {
  '0': 0,
  '2': 2,
  '4': 4,
  '8': 8,
  '12': 12,
  '16': 16,
  '20': 20,
  '24': 24,
  '32': 32,
  '40': 40,
  '48': 48,
  '64': 64,
} as const

export type SpacingKey = keyof typeof spacing
export type SpacingToken = typeof spacing[SpacingKey]

// ============================================================================
// Shadow —— 投影（iOS 卡片层级感）
// ============================================================================

export const shadow = {
  /** 微弱：input focus / 静态卡片 */
  sm: '0 1px 2px rgba(0,0,0,0.04)',
  /** 中等：浮起卡片 */
  md: '0 2px 8px rgba(0,0,0,0.06)',
  /** 大：菜单/popover */
  lg: '0 8px 24px rgba(0,0,0,0.10)',
  /** 超大：modal/sheet */
  xl: '0 16px 48px rgba(0,0,0,0.14)',
} as const

export type ShadowKey = keyof typeof shadow
export type ShadowToken = typeof shadow[ShadowKey]

// ============================================================================
// Motion —— 动画时长与缓动
// ============================================================================

export const motion = {
  duration: {
    /** 即时反馈（按下） */
    instant: '100ms',
    /** 快：hover/微交互 */
    fast: '200ms',
    /** 标准：页面切换/弹层 */
    normal: '300ms',
    /** 慢：大型转场 */
    slow: '450ms',
  },
  easing: {
    /** Material Standard：通用缓出 */
    standard: 'cubic-bezier(0.4, 0, 0.2, 1)',
    /** Spring：iOS 弹性回弹 */
    spring: 'cubic-bezier(0.175, 0.885, 0.32, 1.275)',
    /** iOS Default：CAMediaTimingFunction.default */
    ios: 'cubic-bezier(0.25, 0.1, 0.25, 1)',
  },
} as const

export type MotionDurationKey = keyof typeof motion.duration
export type MotionEasingKey = keyof typeof motion.easing
export type MotionDurationToken = typeof motion.duration[MotionDurationKey]
export type MotionEasingToken = typeof motion.easing[MotionEasingKey]

// ============================================================================
// 汇总导出
// ============================================================================

export const tokens = {
  brand,
  neutralLight,
  neutralDark,
  material,
  fontFamily,
  typography,
  radius,
  spacing,
  shadow,
  motion,
} as const

export type Tokens = typeof tokens
