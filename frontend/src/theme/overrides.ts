/**
 * :brief Ant Design Mobile 主题定制
 * :desc 定制 ADM 组件样式以适应项目设计系统
 * :author AC_FS32
 * :date 2024/01/15
 * :version 2.0.0
 * :history
 *   2.0.0 - 2024/01/15
 *     :brief 增强：添加更多组件定制、CSS 变量导出、亮暗模式支持
 *   1.0.0 - 初始版本
 */

import { colors, textColors, bgColors, borderColors } from './colors';
import { typography } from './typography';
import { spacing } from './spacing';

/**
 * ADM 主题定制配置
 * 支持全局组件样式统一定制
 */
export const antDesignMobileTheme = {
  // 全局颜色
  'primary-color': colors.primary,
  'success-color': colors.success,
  'warning-color': colors.warning,
  'danger-color': colors.danger,
  'info-color': colors.info,

  // 文本和背景
  'text-base-value': textColors.primary,
  'background-color': bgColors.primary,

  // 按钮（规范: lg=44px, md=40px, sm=32px）
  'button-color': colors.primary,
  'button-text-color': colors.neutral[0],
  'button-border-color': colors.primary,
  'button-border-radius': '6px',
  'button-padding': `${spacing.md} ${spacing.lg}`,
  'button-height-lg': '44px',
  'button-height-md': '40px',
  'button-height-sm': '32px',

  // 输入框（规范: 高度 40px，聚焦色 #1890ff）
  'input-font-size': typography.body.md.fontSize,
  'input-border-color': borderColors.default,
  'input-border-radius': '6px',
  'input-border': `1px solid ${borderColors.default}`,
  'input-text-color': textColors.primary,
  'input-placeholder-text-color': textColors.tertiary,
  'input-height': '40px',
  'input-focus-color': colors.primary,

  // 卡片（圆角 6px，阴影）
  'card-border-radius': '6px',
  'card-shadow': '0 2px 8px rgba(0, 0, 0, 0.06)',

  // 标签页（活跃色 #1890ff）
  'tabs-active-color': colors.primary,
  'tabs-inactive-color': textColors.secondary,
  'tabs-height': '44px',

  // 模态框（宽度、圆角 8px、动画）
  'modal-border-radius': '8px',
  'modal-title-font-size': typography.title.h3.fontSize,
  'modal-header-padding': spacing['2xl'],
  'modal-mask-color': colors.blackTransparent(0.45),

  // 加载动画
  'loading-spinner-color': colors.primary,

  // 滑块
  'slider-color': colors.primary,
  'slider-border-radius': '4px',

  // 开关
  'switch-color': colors.primary,

  // 浮窗
  'popup-border-radius': '12px',
  'popup-border-radius-lg': '12px',
} as const;

/**
 * 组件级样式定制
 * 这些样式会被注入到全局 CSS 中
 * 支持按钮尺寸: lg(44px) / md(40px) / sm(32px)
 * 支持输入框高度: 40px，边框: 6px 圆角
 */
export const componentOverrides = {
  button: {
    // 尺寸规范
    height: {
      lg: '44px',
      md: '40px',
      sm: '32px',
    },
    padding: {
      lg: `${spacing.lg} ${spacing.xl}`,
      md: `${spacing.md} ${spacing.lg}`,
      sm: `${spacing.sm} ${spacing.md}`,
    },
    fontSize: {
      lg: typography.body.lg.fontSize,
      md: typography.body.md.fontSize,
      sm: typography.body.sm.fontSize,
    },
    // 颜色与圆角
    primaryColor: colors.primary,
    borderRadius: '6px',
    fontWeight: typography.button.fontWeight,
  },
  input: {
    // 高度与内边距规范
    height: '40px',
    fontSize: typography.body.md.fontSize,
    borderColor: borderColors.default,
    borderRadius: '6px',
    padding: `${spacing.md} ${spacing.lg}`,
    focusColor: colors.primary,
  },
  card: {
    // 圆角与阴影规范
    borderRadius: '6px',
    boxShadow: '0 2px 8px rgba(0,0,0,0.06)',
    padding: spacing.lg,
  },
  tabs: {
    // 活跃指示条与颜色
    activeColor: colors.primary,
    fontSize: typography.body.md.fontSize,
    tabHeight: '44px',
    indicatorHeight: '3px',
  },
  modal: {
    // 圆角、背景、遮罩、动画
    borderRadius: '8px',
    backgroundColor: bgColors.primary,
    maskColor: colors.blackTransparent(0.45),
    animationDuration: '300ms',
  },
  tag: {
    borderRadius: '12px',
  },
  badge: {
    borderRadius: '9999px',
  },
  avatar: {
    borderRadius: '6px',
  },
  checkbox: {
    borderColor: borderColors.default,
    checkedColor: colors.primary,
    borderRadius: '4px',
  },
  radio: {
    checkedColor: colors.primary,
  },
  switch: {
    color: colors.primary,
    backgroundColor: {
      checked: colors.primary,
      unchecked: borderColors.default,
    },
  },
  slider: {
    color: colors.primary,
    borderRadius: '4px',
  },
} as const;

/**
 * CSS-in-JS 样式注入
 * 用于运行时动态应用主题
 * 包括所有组件尺寸、颜色、动画规范
 */
export function injectThemeStyles(): string {
  return `
    :root {
      /* ==================== 功能色 ==================== */
      --adm-primary-color: ${colors.primary};
      --adm-primary-hover: ${colors.primaryLight};
      --adm-primary-active: ${colors.primaryDark};
      
      --adm-success-color: ${colors.success};
      --adm-success-hover: ${colors.successLight};
      --adm-success-active: ${colors.successDark};
      
      --adm-warning-color: ${colors.warning};
      --adm-warning-hover: ${colors.warningLight};
      --adm-warning-active: ${colors.warningDark};
      
      --adm-danger-color: ${colors.danger};
      --adm-danger-hover: ${colors.dangerLight};
      --adm-danger-active: ${colors.dangerDark};
      
      /* ==================== 中性色 ==================== */
      --adm-text-color: ${textColors.primary};
      --adm-text-secondary: ${textColors.secondary};
      --adm-text-tertiary: ${textColors.tertiary};
      --adm-text-disabled: ${textColors.disabled};
      --adm-text-inverse: ${textColors.inverse};
      
      --adm-bg-color: ${bgColors.primary};
      --adm-bg-secondary: ${bgColors.secondary};
      --adm-bg-tertiary: ${bgColors.tertiary};
      --adm-bg-disabled: ${bgColors.disabled};
      --adm-bg-overlay: ${bgColors.overlay};
      
      --adm-border-color: ${borderColors.default};
      --adm-border-light: ${borderColors.light};
      --adm-border-focus: ${borderColors.focus};
      
      /* ==================== 按钮尺寸规范 ==================== */
      --adm-button-height-lg: 44px;
      --adm-button-height-md: 40px;
      --adm-button-height-sm: 32px;
      --adm-button-radius: 6px;
      --adm-button-font-weight: ${typography.button.fontWeight};
      
      /* ==================== 输入框规范 ==================== */
      --adm-input-height: 40px;
      --adm-input-radius: 6px;
      --adm-input-padding: ${spacing.md} ${spacing.lg};
      --adm-input-font-size: ${typography.body.md.fontSize};
      --adm-input-focus-color: ${colors.primary};
      
      /* ==================== 卡片规范 ==================== */
      --adm-card-radius: 6px;
      --adm-card-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
      --adm-card-padding: ${spacing.lg};
      
      /* ==================== 标签页规范 ==================== */
      --adm-tabs-active-color: ${colors.primary};
      --adm-tabs-height: 44px;
      --adm-tabs-indicator-height: 3px;
      
      /* ==================== 模态框规范 ==================== */
      --adm-modal-radius: 8px;
      --adm-modal-mask-color: rgba(0, 0, 0, 0.45);
      --adm-modal-animation-duration: 300ms;
      
      /* ==================== 排版 ==================== */
      --adm-font-family: ${typography.fontFamily.sans};
      --adm-font-size-lg: ${typography.body.lg.fontSize};
      --adm-font-size-md: ${typography.body.md.fontSize};
      --adm-font-size-sm: ${typography.body.sm.fontSize};
      
      /* ==================== 间距（4px 网格） ==================== */
      --adm-spacing-xs: ${spacing.xs};
      --adm-spacing-sm: ${spacing.sm};
      --adm-spacing-md: ${spacing.md};
      --adm-spacing-lg: ${spacing.lg};
      --adm-spacing-xl: ${spacing.xl};
      --adm-spacing-2xl: ${spacing['2xl']};
    }
  `;
}

/**
 * 获取亮暗模式的主题 CSS 变量
 * 支持 @media (prefers-color-scheme: dark)
 */
export function getThemeModeStyles(mode: 'light' | 'dark' = 'light'): string {
  if (mode === 'dark') {
    return `
      @media (prefers-color-scheme: dark) {
        :root {
          --adm-text-color: ${colors.neutral[50]};
          --adm-text-secondary: ${colors.neutral[200]};
          --adm-text-tertiary: ${colors.neutral[300]};
          --adm-text-disabled: ${colors.neutral[500]};
          --adm-text-inverse: ${colors.neutral[800]};
          
          --adm-bg-color: ${colors.neutral[800]};
          --adm-bg-secondary: ${colors.neutral[700]};
          --adm-bg-tertiary: ${colors.neutral[600]};
          --adm-bg-overlay: rgba(0, 0, 0, 0.8);
          
          --adm-border-color: ${colors.neutral[600]};
          --adm-border-light: ${colors.neutral[700]};
        }
      }
    `;
  }
  return '';
}

/**
 * 主题集成方法
 * 
 * 在 main.ts 中使用:
 * ```typescript
 * import { injectThemeStyles, getThemeModeStyles } from '@/theme/overrides';
 * 
 * // 注入基础主题变量
 * const style = document.createElement('style');
 * style.textContent = injectThemeStyles() + getThemeModeStyles('dark');
 * document.head.appendChild(style);
 * ```
 * 
 * 在 Vue 组件中使用:
 * ```vue
 * <script setup>
 * import { antDesignMobileTheme, componentOverrides } from '@/theme/overrides';
 * 
 * // 获取按钮尺寸
 * const buttonHeight = componentOverrides.button.height.lg;  // 44px
 * const buttonPadding = componentOverrides.button.padding.md;
 * </script>
 * ```
 */

/**
 * 类型定义
 */
export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';
export type ButtonSize = 'lg' | 'md' | 'sm';
export type ComponentSize = 'lg' | 'md' | 'sm';
export type ThemeMode = 'light' | 'dark' | 'auto';

/**
 * 组件尺寸映射表
 */
export const componentSizes = {
  button: {
    lg: { height: '44px', padding: `${spacing.lg} ${spacing.xl}`, fontSize: typography.body.lg.fontSize },
    md: { height: '40px', padding: `${spacing.md} ${spacing.lg}`, fontSize: typography.body.md.fontSize },
    sm: { height: '32px', padding: `${spacing.sm} ${spacing.md}`, fontSize: typography.body.sm.fontSize },
  },
  input: {
    height: '40px',
    padding: `${spacing.md} ${spacing.lg}`,
  },
} as const;

export default antDesignMobileTheme;
