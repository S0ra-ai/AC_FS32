/**
 * :brief 排版规则定义
 * :desc 定义标题、正文、代码等排版样式，遵循 8px 基础网格
 * :author AC_FS32
 * :date 2024/01/15
 * :version 1.1.0
 * :history
 *   1.1.0 - 2024/01/15
 *     :brief 扩展排版系统：添加字体族、计算行高值、CSS Mixin、完整常量导出
 *   1.0.0 - 初始版本
 */

// ============================================================================
// 字体族定义
// ============================================================================

export const FONT_FAMILY_SANS = `
  -apple-system,
  BlinkMacSystemFont,
  'Segoe UI',
  Roboto,
  Oxygen,
  Ubuntu,
  Cantarell,
  sans-serif
`.replace(/\s+/g, ' ').trim();

export const FONT_FAMILY_MONO = `
  Menlo,
  Monaco,
  Consolas,
  'Courier New',
  monospace
`.replace(/\s+/g, ' ').trim();

export const FONT_FAMILY_SERIF = `
  Georgia,
  'Times New Roman',
  serif
`.replace(/\s+/g, ' ').trim();

export const fontFamilies = {
  sans: FONT_FAMILY_SANS,
  mono: FONT_FAMILY_MONO,
  serif: FONT_FAMILY_SERIF,
} as const;

// ============================================================================
// 标题排版规则 (h1-h6)
// ============================================================================

export const h1 = {
  fontSize: '32px',
  fontWeight: 600 as const,
  lineHeight: 1.35,
  lineHeightPx: '43.2px',
  letterSpacing: '-0.5px',
  fontFamily: FONT_FAMILY_SANS,
} as const;

export const h2 = {
  fontSize: '28px',
  fontWeight: 600 as const,
  lineHeight: 1.4,
  lineHeightPx: '39.2px',
  letterSpacing: '-0.3px',
  fontFamily: FONT_FAMILY_SANS,
} as const;

export const h3 = {
  fontSize: '24px',
  fontWeight: 600 as const,
  lineHeight: 1.45,
  lineHeightPx: '34.8px',
  letterSpacing: '0px',
  fontFamily: FONT_FAMILY_SANS,
} as const;

export const h4 = {
  fontSize: '20px',
  fontWeight: 600 as const,
  lineHeight: 1.5,
  lineHeightPx: '30px',
  letterSpacing: '0px',
  fontFamily: FONT_FAMILY_SANS,
} as const;

export const h5 = {
  fontSize: '16px',
  fontWeight: 600 as const,
  lineHeight: 1.57,
  lineHeightPx: '25.12px',
  letterSpacing: '0px',
  fontFamily: FONT_FAMILY_SANS,
} as const;

export const h6 = {
  fontSize: '14px',
  fontWeight: 600 as const,
  lineHeight: 1.57,
  lineHeightPx: '21.98px',
  letterSpacing: '0px',
  fontFamily: FONT_FAMILY_SANS,
} as const;

// ============================================================================
// 正文排版规则 (body-lg/md/sm)
// ============================================================================

export const bodyLg = {
  fontSize: '16px',
  fontWeight: 400 as const,
  lineHeight: 1.5,
  lineHeightPx: '24px',
  letterSpacing: '0px',
  fontFamily: FONT_FAMILY_SANS,
} as const;

export const bodyMd = {
  fontSize: '14px',
  fontWeight: 400 as const,
  lineHeight: 1.57,
  lineHeightPx: '21.98px',
  letterSpacing: '0px',
  fontFamily: FONT_FAMILY_SANS,
} as const;

export const bodySm = {
  fontSize: '12px',
  fontWeight: 400 as const,
  lineHeight: 1.67,
  lineHeightPx: '20.04px',
  letterSpacing: '0px',
  fontFamily: FONT_FAMILY_SANS,
} as const;

// ============================================================================
// 特殊排版规则
// ============================================================================

export const code = {
  fontSize: '12px',
  fontWeight: 400 as const,
  lineHeight: 1.5,
  lineHeightPx: '18px',
  letterSpacing: '0px',
  fontFamily: FONT_FAMILY_MONO,
} as const;

export const button = {
  fontSize: '14px',
  fontWeight: 500 as const,
  lineHeight: 1.57,
  lineHeightPx: '21.98px',
  letterSpacing: '0px',
  fontFamily: FONT_FAMILY_SANS,
} as const;

export const label = {
  fontSize: '12px',
  fontWeight: 500 as const,
  lineHeight: 1.57,
  lineHeightPx: '18.84px',
  letterSpacing: '0px',
  fontFamily: FONT_FAMILY_SANS,
} as const;

export const caption = {
  fontSize: '12px',
  fontWeight: 400 as const,
  lineHeight: 1.67,
  lineHeightPx: '20.04px',
  letterSpacing: '0px',
  fontFamily: FONT_FAMILY_SANS,
} as const;

// ============================================================================
// 完整排版对象（向后兼容性）
// ============================================================================

export const typography = {
  // 标题级别
  title: {
    h1,
    h2,
    h3,
    h4,
    h5,
    h6,
  },

  // 正文文本
  body: {
    lg: bodyLg,
    md: bodyMd,
    sm: bodySm,
  },

  // 代码、特殊样式
  code,
  button,
  label,
  caption,

  // 字体族
  fontFamily: fontFamilies,
} as const;

// ============================================================================
// CSS 类生成助手（保持向后兼容）
// ============================================================================

export const typographyClasses = {
  'text-h1': {
    fontSize: h1.fontSize,
    fontWeight: h1.fontWeight,
    lineHeight: h1.lineHeight,
    fontFamily: h1.fontFamily,
  },
  'text-h2': {
    fontSize: h2.fontSize,
    fontWeight: h2.fontWeight,
    lineHeight: h2.lineHeight,
    fontFamily: h2.fontFamily,
  },
  'text-h3': {
    fontSize: h3.fontSize,
    fontWeight: h3.fontWeight,
    lineHeight: h3.lineHeight,
    fontFamily: h3.fontFamily,
  },
  'text-h4': {
    fontSize: h4.fontSize,
    fontWeight: h4.fontWeight,
    lineHeight: h4.lineHeight,
    fontFamily: h4.fontFamily,
  },
  'text-h5': {
    fontSize: h5.fontSize,
    fontWeight: h5.fontWeight,
    lineHeight: h5.lineHeight,
    fontFamily: h5.fontFamily,
  },
  'text-h6': {
    fontSize: h6.fontSize,
    fontWeight: h6.fontWeight,
    lineHeight: h6.lineHeight,
    fontFamily: h6.fontFamily,
  },
  'text-body-lg': {
    fontSize: bodyLg.fontSize,
    fontWeight: bodyLg.fontWeight,
    lineHeight: bodyLg.lineHeight,
    fontFamily: bodyLg.fontFamily,
  },
  'text-body-md': {
    fontSize: bodyMd.fontSize,
    fontWeight: bodyMd.fontWeight,
    lineHeight: bodyMd.lineHeight,
    fontFamily: bodyMd.fontFamily,
  },
  'text-body-sm': {
    fontSize: bodySm.fontSize,
    fontWeight: bodySm.fontWeight,
    lineHeight: bodySm.lineHeight,
    fontFamily: bodySm.fontFamily,
  },
  'text-button': {
    fontSize: button.fontSize,
    fontWeight: button.fontWeight,
    lineHeight: button.lineHeight,
    fontFamily: button.fontFamily,
  },
  'text-label': {
    fontSize: label.fontSize,
    fontWeight: label.fontWeight,
    lineHeight: label.lineHeight,
    fontFamily: label.fontFamily,
  },
  'text-caption': {
    fontSize: caption.fontSize,
    fontWeight: caption.fontWeight,
    lineHeight: caption.lineHeight,
    fontFamily: caption.fontFamily,
  },
  'text-code': {
    fontSize: code.fontSize,
    fontWeight: code.fontWeight,
    lineHeight: code.lineHeight,
    fontFamily: code.fontFamily,
  },
} as const;

// ============================================================================
// CSS Mixin 导出（用于 CSS-in-JS 或 styled-components）
// ============================================================================

export const typographyMixins = {
  h1: {
    font: `${h1.fontWeight} ${h1.fontSize}/${h1.lineHeight} ${h1.fontFamily}`,
    fontSize: h1.fontSize,
    fontWeight: h1.fontWeight,
    lineHeight: h1.lineHeight,
    letterSpacing: h1.letterSpacing,
  },
  h2: {
    font: `${h2.fontWeight} ${h2.fontSize}/${h2.lineHeight} ${h2.fontFamily}`,
    fontSize: h2.fontSize,
    fontWeight: h2.fontWeight,
    lineHeight: h2.lineHeight,
    letterSpacing: h2.letterSpacing,
  },
  h3: {
    font: `${h3.fontWeight} ${h3.fontSize}/${h3.lineHeight} ${h3.fontFamily}`,
    fontSize: h3.fontSize,
    fontWeight: h3.fontWeight,
    lineHeight: h3.lineHeight,
    letterSpacing: h3.letterSpacing,
  },
  h4: {
    font: `${h4.fontWeight} ${h4.fontSize}/${h4.lineHeight} ${h4.fontFamily}`,
    fontSize: h4.fontSize,
    fontWeight: h4.fontWeight,
    lineHeight: h4.lineHeight,
    letterSpacing: h4.letterSpacing,
  },
  h5: {
    font: `${h5.fontWeight} ${h5.fontSize}/${h5.lineHeight} ${h5.fontFamily}`,
    fontSize: h5.fontSize,
    fontWeight: h5.fontWeight,
    lineHeight: h5.lineHeight,
    letterSpacing: h5.letterSpacing,
  },
  h6: {
    font: `${h6.fontWeight} ${h6.fontSize}/${h6.lineHeight} ${h6.fontFamily}`,
    fontSize: h6.fontSize,
    fontWeight: h6.fontWeight,
    lineHeight: h6.lineHeight,
    letterSpacing: h6.letterSpacing,
  },
  bodyLg: {
    font: `${bodyLg.fontWeight} ${bodyLg.fontSize}/${bodyLg.lineHeight} ${bodyLg.fontFamily}`,
    fontSize: bodyLg.fontSize,
    fontWeight: bodyLg.fontWeight,
    lineHeight: bodyLg.lineHeight,
    letterSpacing: bodyLg.letterSpacing,
  },
  bodyMd: {
    font: `${bodyMd.fontWeight} ${bodyMd.fontSize}/${bodyMd.lineHeight} ${bodyMd.fontFamily}`,
    fontSize: bodyMd.fontSize,
    fontWeight: bodyMd.fontWeight,
    lineHeight: bodyMd.lineHeight,
    letterSpacing: bodyMd.letterSpacing,
  },
  bodySm: {
    font: `${bodySm.fontWeight} ${bodySm.fontSize}/${bodySm.lineHeight} ${bodySm.fontFamily}`,
    fontSize: bodySm.fontSize,
    fontWeight: bodySm.fontWeight,
    lineHeight: bodySm.lineHeight,
    letterSpacing: bodySm.letterSpacing,
  },
  code: {
    font: `${code.fontWeight} ${code.fontSize}/${code.lineHeight} ${code.fontFamily}`,
    fontSize: code.fontSize,
    fontWeight: code.fontWeight,
    lineHeight: code.lineHeight,
    letterSpacing: code.letterSpacing,
  },
  button: {
    font: `${button.fontWeight} ${button.fontSize}/${button.lineHeight} ${button.fontFamily}`,
    fontSize: button.fontSize,
    fontWeight: button.fontWeight,
    lineHeight: button.lineHeight,
    letterSpacing: button.letterSpacing,
  },
  label: {
    font: `${label.fontWeight} ${label.fontSize}/${label.lineHeight} ${label.fontFamily}`,
    fontSize: label.fontSize,
    fontWeight: label.fontWeight,
    lineHeight: label.lineHeight,
    letterSpacing: label.letterSpacing,
  },
  caption: {
    font: `${caption.fontWeight} ${caption.fontSize}/${caption.lineHeight} ${caption.fontFamily}`,
    fontSize: caption.fontSize,
    fontWeight: caption.fontWeight,
    lineHeight: caption.lineHeight,
    letterSpacing: caption.letterSpacing,
  },
} as const;

// ============================================================================
// 类型定义
// ============================================================================

export type TypographyKey = keyof typeof typography.title | keyof typeof typography.body | 'code' | 'button' | 'label' | 'caption';
export type HeadingLevel = 'h1' | 'h2' | 'h3' | 'h4' | 'h5' | 'h6';
export type BodySize = 'lg' | 'md' | 'sm';
export type FontFamilyKey = keyof typeof fontFamilies;

export interface TypographyValue {
  fontSize: string;
  fontWeight: number;
  lineHeight: number;
  lineHeightPx: string;
  letterSpacing: string;
  fontFamily: string;
}

// ============================================================================
// 辅助函数
// ============================================================================

/**
 * 根据字体大小和行高计算实际行高（px）
 * @param fontSize 字体大小（数字，单位 px）
 * @param lineHeight 行高倍数
 * @returns 绝对行高（px）
 */
export function calculateLineHeightPx(fontSize: number, lineHeight: number): string {
  return `${(fontSize * lineHeight).toFixed(2)}px`;
}

/**
 * 生成 CSS font 属性简写
 * @param typo 排版定义
 * @returns CSS font 值
 */
export function generateFontShorthand(typo: TypographyValue): string {
  return `${typo.fontWeight} ${typo.fontSize}/${typo.lineHeight} ${typo.fontFamily}`;
}

/**
 * 获取排版定义（通过标题级别）
 */
export function getHeadingTypography(level: HeadingLevel): TypographyValue {
  const headings = { h1, h2, h3, h4, h5, h6 };
  return headings[level];
}

/**
 * 获取排版定义（通过正文大小）
 */
export function getBodyTypography(size: BodySize): TypographyValue {
  const bodies = { lg: bodyLg, md: bodyMd, sm: bodySm };
  return bodies[size];
}

export default typography;
