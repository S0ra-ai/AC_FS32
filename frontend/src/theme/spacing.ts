/**
 * :brief 间距系统定义
 * :desc 基于 4px 基础网格的间距规则，支持响应式和计算工具
 * :author AC_FS32
 * :date 2024/01/15
 * :version 2.0.0
 */

// ============================================================================
// 核心间距配置 (4px 基础)
// ============================================================================

export const spacing = {
  xs: '4px',              // 1 × 4px - 细微间距
  sm: '8px',              // 2 × 4px - 小间距
  md: '12px',             // 3 × 4px - 中小间距
  lg: '16px',             // 4 × 4px - 中间距
  xl: '20px',             // 5 × 4px - 中大间距
  '2xl': '24px',          // 6 × 4px - 大间距
  '3xl': '32px',          // 8 × 4px - 更大间距
  '4xl': '40px',          // 10 × 4px - 很大间距
  '5xl': '48px',          // 12 × 4px - 超大间距
  '6xl': '56px',          // 14 × 4px - 巨大间距
} as const;

// ============================================================================
// 数值版本（用于计算）
// ============================================================================

export const SPACING_VALUES = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  '2xl': 24,
  '3xl': 32,
  '4xl': 40,
  '5xl': 48,
  '6xl': 56,
} as const;

// ============================================================================
// 间距键名列表
// ============================================================================

export const spacingKeys = Object.keys(spacing) as Array<keyof typeof spacing>;

// ============================================================================
// 快捷边距配置（用于快速生成）
// ============================================================================

export const spacingScale = {
  0: '0',
  1: '4px',
  2: '8px',
  3: '12px',
  4: '16px',
  5: '20px',
  6: '24px',
  8: '32px',
  10: '40px',
  12: '48px',
  14: '56px',
  16: '64px',
  20: '80px',
  24: '96px',
} as const;

// ============================================================================
// 间距计算工具
// ============================================================================

/**
 * 倍数计算工具
 * @param value 间距键名或数值
 * @param multiplier 倍数
 * @returns 计算后的值（px 字符串）
 */
export function multiply(
  value: keyof typeof SPACING_VALUES | number,
  multiplier: number
): string {
  const baseValue = typeof value === 'number' ? value : (SPACING_VALUES[value] as number);
  return `${baseValue * multiplier}px`;
}

/**
 * 相加工具
 * @param values 间距值数组
 * @returns 相加后的值（px 字符串）
 */
export function add(...values: (keyof typeof SPACING_VALUES | number)[]): string {
  let sum = 0;
  for (const val of values) {
    const numVal = typeof val === 'number' ? val : (SPACING_VALUES[val] as number);
    sum += numVal;
  }
  return `${sum}px`;
}

/**
 * 相减工具
 * @param base 基础值
 * @param values 要减去的值
 * @returns 相减后的值（px 字符串）
 */
export function subtract(
  base: keyof typeof SPACING_VALUES | number,
  ...values: (keyof typeof SPACING_VALUES | number)[]
): string {
  const baseValue: number = typeof base === 'number' ? base : (SPACING_VALUES[base] as number);
  let sum = 0;
  for (const val of values) {
    const numVal = typeof val === 'number' ? val : (SPACING_VALUES[val] as number);
    sum += numVal;
  }
  const result = Math.max(baseValue - sum, 0);
  return `${result}px`;
}

// ============================================================================
// 组件内边距预设
// ============================================================================

export const componentPadding = {
  button: `${spacing.sm} ${spacing.lg}`,      // 8px 16px
  input: `${spacing.md} ${spacing.lg}`,       // 12px 16px
  card: spacing.lg,                           // 16px
  modal: spacing['2xl'],                      // 24px
  page: spacing['3xl'],                       // 32px
} as const;

// ============================================================================
// 响应式间距映射（移动/平板/桌面）
// ============================================================================

export const responsiveSpacing = {
  container: {
    mobile: spacing.md,     // 12px
    tablet: spacing.lg,     // 16px
    desktop: spacing.xl,    // 20px
  },
  card: {
    mobile: spacing.sm,     // 8px
    tablet: spacing.md,     // 12px
    desktop: spacing.lg,    // 16px
  },
  section: {
    mobile: spacing.lg,     // 16px
    tablet: spacing['2xl'], // 24px
    desktop: spacing['3xl'], // 32px
  },
  button: {
    mobile: `${spacing.sm} ${spacing.md}`,  // 8px 12px
    tablet: `${spacing.md} ${spacing.lg}`,  // 12px 16px
    desktop: `${spacing.md} ${spacing.xl}`, // 12px 20px
  },
} as const;

// ============================================================================
// 间距类名配置（用于 CSS）
// ============================================================================

export const spacingClasses = {
  // Margin
  'm-0': '0',
  'm-1': spacing.xs,
  'm-2': spacing.sm,
  'm-3': spacing.md,
  'm-4': spacing.lg,
  'm-5': spacing.xl,
  'm-6': spacing['2xl'],
  'm-8': spacing['3xl'],
  'm-10': spacing['4xl'],
  'm-12': spacing['5xl'],
  'm-14': spacing['6xl'],

  // Padding
  'p-0': '0',
  'p-1': spacing.xs,
  'p-2': spacing.sm,
  'p-3': spacing.md,
  'p-4': spacing.lg,
  'p-5': spacing.xl,
  'p-6': spacing['2xl'],
  'p-8': spacing['3xl'],
  'p-10': spacing['4xl'],
  'p-12': spacing['5xl'],
  'p-14': spacing['6xl'],

  // Gap (用于 flex/grid)
  'gap-1': spacing.xs,
  'gap-2': spacing.sm,
  'gap-3': spacing.md,
  'gap-4': spacing.lg,
  'gap-5': spacing.xl,
  'gap-6': spacing['2xl'],
  'gap-8': spacing['3xl'],
  'gap-10': spacing['4xl'],
  'gap-12': spacing['5xl'],
  'gap-14': spacing['6xl'],
} as const;

// ============================================================================
// CSS Mixin 字符串（用于 SCSS/Less）
// ============================================================================

export const spacingMixins = {
  // 均匀间距
  'uniform': (size: keyof typeof spacing) => `margin: ${spacing[size]}; padding: ${spacing[size]};`,
  
  // 水平间距
  'horizontal': (size: keyof typeof spacing) => `margin-left: ${spacing[size]}; margin-right: ${spacing[size]};`,
  
  // 垂直间距
  'vertical': (size: keyof typeof spacing) => `margin-top: ${spacing[size]}; margin-bottom: ${spacing[size]};`,
  
  // flex 间距
  'flexGap': (size: keyof typeof spacing) => `display: flex; gap: ${spacing[size]};`,
  
  // grid 间距
  'gridGap': (size: keyof typeof spacing) => `display: grid; gap: ${spacing[size]};`,
} as const;

// ============================================================================
// 类型导出
// ============================================================================

export type SpacingValue = keyof typeof spacing;
export type SpacingScale = keyof typeof spacingScale;
export type ResponsiveDevice = 'mobile' | 'tablet' | 'desktop';

// ============================================================================
// 默认导出
// ============================================================================

export default spacing;
