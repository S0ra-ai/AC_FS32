/**
 * :brief 设计令牌管理
 * :desc 集中管理所有设计系统令牌，支持动态主题切换
 * :author AC_FS32
 * :date 2024/01/15
 * :version 1.0.0
 */

import { colors, textColors, bgColors, borderColors } from '@/theme/colors';
import { typography, typographyClasses } from '@/theme/typography';
import { spacing, spacingScale, componentPadding } from '@/theme/spacing';

/**
 * 设计令牌统一入口
 * 所有设计系统定义都通过此对象暴露
 */
export const designTokens = {
  colors,
  textColors,
  bgColors,
  borderColors,
  typography,
  typographyClasses,
  spacing,
  spacingScale,
  componentPadding,

  // 快速访问常用值
  get primary() {
    return colors.primary;
  },
  get success() {
    return colors.success;
  },
  get warning() {
    return colors.warning;
  },
  get danger() {
    return colors.danger;
  },

  // CSS Variable 访问
  getCSSVariable(name: string): string {
    if (typeof window !== 'undefined') {
      return getComputedStyle(document.documentElement).getPropertyValue(`--${name}`).trim();
    }
    return '';
  },

  // 设置 CSS Variable
  setCSSVariable(name: string, value: string): void {
    if (typeof window !== 'undefined') {
      document.documentElement.style.setProperty(`--${name}`, value);
    }
  },

  // 主题模式切换
  setThemeMode(mode: 'light' | 'dark' | 'auto'): void {
    if (typeof window !== 'undefined') {
      if (mode === 'auto') {
        document.documentElement.removeAttribute('data-theme');
      } else {
        document.documentElement.setAttribute('data-theme', mode);
      }
    }
  },

  // 获取当前主题模式
  getThemeMode(): 'light' | 'dark' {
    if (typeof window !== 'undefined') {
      const theme = document.documentElement.getAttribute('data-theme');
      if (theme) return theme as 'light' | 'dark';

      return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    }
    return 'light';
  },
} as const;

/**
 * 快速创建响应式间距样式对象
 */
export function createResponsiveSpacing(
  mobile: string,
  tablet: string,
  desktop: string,
): Record<string, string> {
  return {
    '@media (max-width: 575px)': mobile,
    '@media (min-width: 576px) and (max-width: 767px)': tablet,
    '@media (min-width: 768px)': desktop,
  };
}

/**
 * 快速创建颜色变体样式
 */
export function createColorVariant(
  baseColor: string,
  darkColor: string,
  lightColor: string,
): Record<string, string> {
  return {
    base: baseColor,
    dark: darkColor,
    light: lightColor,
    hover: darkColor,
    active: darkColor,
    focus: lightColor,
  };
}

/**
 * CSS-in-JS 辅助函数：生成排版样式对象
 */
export function getTypographyStyle(level: keyof typeof typographyClasses) {
  return typographyClasses[level];
}

/**
 * CSS-in-JS 辅助函数：生成间距样式对象
 */
export function getSpacingStyle(
  direction: 'margin' | 'padding' | 'gap' = 'padding',
  value: keyof typeof spacingScale,
): Record<string, string> {
  return {
    [direction]: spacingScale[value],
  };
}

// 导出所有设计令牌供全局使用
export default designTokens;
