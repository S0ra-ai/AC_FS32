<!--
  :brief DS-01 设计令牌可视化 Demo
  :desc 仅供开发者本地预览所有令牌的呈现效果。
        路径：frontend/src/theme/__demo__/Tokens.vue
        ⚠️ 不接入正式路由，使用方式：在某测试页临时
           import TokensDemo from '@/theme/__demo__/Tokens.vue'
        然后渲染 <TokensDemo />。

  :author Copilot (DS-01)
  :date 2026-04-30
-->
<script setup lang="ts">
import { computed } from 'vue'

import {
  brand,
  neutralLight,
  neutralDark,
  material,
  typography,
  fontWeight,
  radius,
  spacing,
  shadow,
  motion,
  useTheme,
  type ThemePreference,
  type TypographyKey,
  type FontWeightKey,
  type RadiusKey,
  type SpacingKey,
  type ShadowKey,
} from '@/theme'
import BaseIcon from '@/components/_base/Icon.vue'

const { preference, current, setTheme } = useTheme()

const segments: { value: ThemePreference; label: string }[] = [
  { value: 'light', label: '☀ Light' },
  { value: 'auto', label: '⚙ Auto' },
  { value: 'dark', label: '🌙 Dark' },
]

const typographyKeys = Object.keys(typography) as TypographyKey[]
const fontWeightKeys = Object.keys(fontWeight) as FontWeightKey[]
const radiusKeys = Object.keys(radius) as RadiusKey[]
const spacingKeys = Object.keys(spacing) as SpacingKey[]
const shadowKeys = Object.keys(shadow) as ShadowKey[]
const iconSamples = [
  'home',
  'device',
  'map',
  'message',
  'settings',
  'alert',
  'battery',
  'wifi',
  'activity',
  'play',
  'pause',
  'stop',
  'mic',
  'volume',
  'camera',
  'navigation',
  'shield',
  'refresh',
  'check',
  'x',
  'chevron',
]

const brandSwatches = computed(() =>
  Object.entries(brand).map(([k, v]) => ({ name: k, value: v as string })),
)
const lightSwatches = computed(() =>
  Object.entries(neutralLight).map(([k, v]) => ({ name: k, value: v as string })),
)
const darkSwatches = computed(() =>
  Object.entries(neutralDark).map(([k, v]) => ({ name: k, value: v as string })),
)
</script>

<template>
  <div class="demo-root">
    <header class="demo-header">
      <div>
        <h1>Design Tokens — DS-01 / DS-02</h1>
        <p class="demo-sub">
          实际生效：<strong>{{ current }}</strong> · 用户偏好：
          <strong>{{ preference }}</strong>
        </p>
      </div>
      <div class="segmented" role="tablist" aria-label="Theme">
        <button
          v-for="seg in segments"
          :key="seg.value"
          class="segment"
          :class="{ active: preference === seg.value }"
          role="tab"
          :aria-selected="preference === seg.value"
          @click="setTheme(seg.value)"
        >
          {{ seg.label }}
        </button>
      </div>
    </header>

    <section class="demo-section">
      <h2>Brand</h2>
      <div class="swatch-grid">
        <div v-for="s in brandSwatches" :key="s.name" class="swatch">
          <div class="swatch-color" :style="{ background: s.value }" />
          <div class="swatch-meta">
            <code>{{ s.name }}</code>
            <span>{{ s.value }}</span>
          </div>
        </div>
      </div>
    </section>

    <section class="demo-section">
      <h2>Neutral — Light</h2>
      <div class="swatch-grid">
        <div v-for="s in lightSwatches" :key="s.name" class="swatch">
          <div class="swatch-color bordered" :style="{ background: s.value }" />
          <div class="swatch-meta">
            <code>{{ s.name }}</code>
            <span>{{ s.value }}</span>
          </div>
        </div>
      </div>
      <h2>Neutral — Dark</h2>
      <div class="swatch-grid">
        <div v-for="s in darkSwatches" :key="s.name" class="swatch">
          <div class="swatch-color bordered" :style="{ background: s.value }" />
          <div class="swatch-meta">
            <code>{{ s.name }}</code>
            <span>{{ s.value }}</span>
          </div>
        </div>
      </div>
    </section>

    <section class="demo-section">
      <h2>Material（毛玻璃 — backdrop-filter）</h2>
      <div class="material-stage">
        <div
          v-for="(v, k) in material.light"
          :key="`l-${k}`"
          class="material-card"
          :style="{ background: v, backdropFilter: material.backdropFilter, WebkitBackdropFilter: material.backdropFilter }"
        >
          <code>light.{{ k }}</code>
        </div>
      </div>
      <div class="material-stage dark-stage">
        <div
          v-for="(v, k) in material.dark"
          :key="`d-${k}`"
          class="material-card"
          :style="{ background: v, backdropFilter: material.backdropFilter, WebkitBackdropFilter: material.backdropFilter, color: '#fff' }"
        >
          <code>dark.{{ k }}</code>
        </div>
      </div>
    </section>

    <section class="demo-section">
      <h2>Typography — Type Ramp（DS-02）</h2>
      <p class="demo-sub">
        通过 token 直接消费（fontSize/lineHeight/fontWeight/letterSpacing）
      </p>
      <div class="type-list">
        <div v-for="key in typographyKeys" :key="key" class="type-row">
          <code class="type-name">{{ key }}</code>
          <div
            class="type-sample"
            :style="{
              fontSize: typography[key].fontSize + 'px',
              lineHeight: typography[key].lineHeight + 'px',
              fontWeight: typography[key].fontWeight,
              letterSpacing: typography[key].letterSpacing + 'px',
            }"
          >
            智巡 ZhiXun · The quick brown fox jumps over the lazy dog
          </div>
          <span class="type-spec">
            {{ typography[key].fontSize }}/{{ typography[key].lineHeight }} ·
            {{ typography[key].fontWeight }} ·
            {{ typography[key].letterSpacing }}
          </span>
        </div>
      </div>

      <h2 style="margin-top: 24px">Type Ramp — Utility Classes</h2>
      <p class="demo-sub">
        通过 <code>typography.scss</code> 工具类消费（推荐）
      </p>
      <div class="type-list">
        <div class="type-row">
          <code class="type-name">.text-largeTitle</code>
          <div class="text-largeTitle">智巡 ZhiXun · largeTitle</div>
          <span class="type-spec">34/41/700</span>
        </div>
        <div class="type-row">
          <code class="type-name">.text-title1</code>
          <div class="text-title1">智巡 ZhiXun · title1</div>
          <span class="type-spec">28/34/700</span>
        </div>
        <div class="type-row">
          <code class="type-name">.text-title2</code>
          <div class="text-title2">智巡 ZhiXun · title2</div>
          <span class="type-spec">22/28/700</span>
        </div>
        <div class="type-row">
          <code class="type-name">.text-title3</code>
          <div class="text-title3">智巡 ZhiXun · title3</div>
          <span class="type-spec">20/25/600</span>
        </div>
        <div class="type-row">
          <code class="type-name">.text-headline</code>
          <div class="text-headline">智巡 ZhiXun · headline</div>
          <span class="type-spec">17/22/600</span>
        </div>
        <div class="type-row">
          <code class="type-name">.text-body</code>
          <div class="text-body">智巡 ZhiXun · body 正文默认</div>
          <span class="type-spec">17/22/400</span>
        </div>
        <div class="type-row">
          <code class="type-name">.text-callout</code>
          <div class="text-callout">智巡 ZhiXun · callout</div>
          <span class="type-spec">16/21/400</span>
        </div>
        <div class="type-row">
          <code class="type-name">.text-subhead</code>
          <div class="text-subhead">智巡 ZhiXun · subhead</div>
          <span class="type-spec">15/20/400</span>
        </div>
        <div class="type-row">
          <code class="type-name">.text-footnote</code>
          <div class="text-footnote">智巡 ZhiXun · footnote</div>
          <span class="type-spec">13/18/400</span>
        </div>
        <div class="type-row">
          <code class="type-name">.text-caption1</code>
          <div class="text-caption1">智巡 ZhiXun · caption1</div>
          <span class="type-spec">12/16/400</span>
        </div>
        <div class="type-row">
          <code class="type-name">.text-caption2</code>
          <div class="text-caption2">智巡 ZhiXun · caption2</div>
          <span class="type-spec">11/13/400</span>
        </div>
      </div>

      <h2 style="margin-top: 24px">Font Weight Ramp</h2>
      <div class="weight-grid">
        <div v-for="key in fontWeightKeys" :key="key" class="weight-cell">
          <div
            class="weight-sample"
            :style="{ fontWeight: fontWeight[key] }"
          >
            智巡 ZhiXun
          </div>
          <code>{{ key }}</code>
          <span>{{ fontWeight[key] }}</span>
        </div>
      </div>
    </section>

    <section class="demo-section">
      <h2>Icon（DS-03 Lucide）</h2>
      <p class="demo-sub">
        通过 <code>BaseIcon</code> 包装组件消费，业务侧只传入语义化 name，避免直接散落 emoji 或全量导入图标库。
      </p>
      <div class="icon-grid">
        <div v-for="name in iconSamples" :key="name" class="icon-cell">
          <BaseIcon :name="name" :size="24" :stroke-width="2" aria-hidden />
          <code>{{ name }}</code>
        </div>
      </div>
    </section>

    <section class="demo-section">
      <h2>Radius</h2>
      <div class="chip-grid">
        <div
          v-for="key in radiusKeys"
          :key="key"
          class="chip"
          :style="{ borderRadius: radius[key] + 'px' }"
        >
          <code>{{ key }}</code>
          <span>{{ radius[key] }}px</span>
        </div>
      </div>
    </section>

    <section class="demo-section">
      <h2>Spacing（4px 基准）</h2>
      <div class="spacing-list">
        <div v-for="key in spacingKeys" :key="key" class="spacing-row">
          <code class="spacing-name">{{ key }}</code>
          <div class="spacing-bar" :style="{ width: spacing[key] + 'px' }" />
          <span class="spacing-spec">{{ spacing[key] }}px</span>
        </div>
      </div>
    </section>

    <section class="demo-section">
      <h2>Shadow</h2>
      <div class="chip-grid">
        <div
          v-for="key in shadowKeys"
          :key="key"
          class="chip shadow-chip"
          :style="{ boxShadow: shadow[key] }"
        >
          <code>{{ key }}</code>
          <span>{{ shadow[key] }}</span>
        </div>
      </div>
    </section>

    <section class="demo-section">
      <h2>Motion</h2>
      <div class="motion-grid">
        <div v-for="(v, k) in motion.duration" :key="`d-${k}`" class="motion-cell">
          <code>duration.{{ k }}</code>
          <span>{{ v }}</span>
        </div>
        <div v-for="(v, k) in motion.easing" :key="`e-${k}`" class="motion-cell">
          <code>easing.{{ k }}</code>
          <span class="mono">{{ v }}</span>
        </div>
      </div>
    </section>
  </div>
</template>

<style lang="scss" scoped>
.demo-root {
  font-family: var(--font-system);
  background: var(--bg-secondary);
  color: var(--text-primary);
  min-height: 100vh;
  padding: var(--spacing-24);
  transition: background var(--duration-normal) var(--easing-ios),
    color var(--duration-normal) var(--easing-ios);
}

.demo-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--spacing-16);
  margin-bottom: var(--spacing-24);
  flex-wrap: wrap;

  h1 {
    font-size: var(--font-size-large-title);
    line-height: var(--line-height-large-title);
    font-weight: var(--font-weight-large-title);
    margin: 0;
  }

  .demo-sub {
    color: var(--text-secondary);
    font-size: var(--font-size-subhead);
    margin: var(--spacing-4) 0 0;
  }
}

.segmented {
  display: inline-flex;
  background: var(--fill-primary);
  border-radius: var(--radius-md);
  padding: 2px;
  gap: 2px;

  .segment {
    appearance: none;
    border: 0;
    background: transparent;
    color: var(--text-primary);
    font: inherit;
    font-size: var(--font-size-subhead);
    line-height: var(--line-height-subhead);
    padding: var(--spacing-4) var(--spacing-12);
    border-radius: calc(var(--radius-md) - 2px);
    cursor: pointer;
    transition: background var(--duration-fast) var(--easing-standard);

    &.active {
      background: var(--bg-primary);
      box-shadow: var(--shadow-sm);
      font-weight: 600;
    }
  }
}

.demo-section {
  background: var(--bg-primary);
  border: 1px solid var(--separator);
  border-radius: var(--radius-lg);
  padding: var(--spacing-20);
  margin-bottom: var(--spacing-20);

  h2 {
    font-size: var(--font-size-title-3);
    line-height: var(--line-height-title-3);
    font-weight: var(--font-weight-title-3);
    margin: 0 0 var(--spacing-16);
  }
}

.swatch-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: var(--spacing-12);
  margin-bottom: var(--spacing-16);
}

.swatch {
  border: 1px solid var(--separator);
  border-radius: var(--radius-md);
  overflow: hidden;

  .swatch-color {
    height: 64px;

    &.bordered {
      box-shadow: inset 0 0 0 1px var(--separator);
    }
  }

  .swatch-meta {
    padding: var(--spacing-8) var(--spacing-12);
    display: flex;
    flex-direction: column;
    gap: 2px;
    background: var(--bg-tertiary);

    code {
      font-family: var(--font-mono);
      font-size: var(--font-size-footnote);
    }

    span {
      color: var(--text-secondary);
      font-size: var(--font-size-caption-1);
    }
  }
}

.material-stage {
  position: relative;
  height: 140px;
  border-radius: var(--radius-md);
  margin-bottom: var(--spacing-12);
  background-image: linear-gradient(135deg, #ff9a9e, #fad0c4 40%, #a1c4fd 80%, #c2e9fb);
  display: flex;
  align-items: center;
  justify-content: space-around;
  padding: var(--spacing-12);
  overflow: hidden;

  &.dark-stage {
    background-image: linear-gradient(135deg, #1f1c2c, #928dab 50%, #2c3e50);
  }

  .material-card {
    flex: 1;
    margin: 0 var(--spacing-4);
    height: 100%;
    border-radius: var(--radius-sm);
    display: flex;
    align-items: center;
    justify-content: center;

    code {
      font-family: var(--font-mono);
      font-size: var(--font-size-caption-1);
    }
  }
}

.type-list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-12);
}

.type-row {
  display: grid;
  grid-template-columns: 110px 1fr auto;
  align-items: baseline;
  gap: var(--spacing-12);

  .type-name {
    font-family: var(--font-mono);
    color: var(--text-secondary);
    font-size: var(--font-size-footnote);
  }

  .type-sample {
    color: var(--text-primary);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .type-spec {
    color: var(--text-tertiary);
    font-family: var(--font-mono);
    font-size: var(--font-size-caption-1);
  }
}

.chip-grid {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-16);
}

.icon-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
  gap: var(--spacing-12);
}

.icon-cell {
  display: flex;
  align-items: center;
  gap: var(--spacing-8);
  padding: var(--spacing-12);
  border: 1px solid var(--separator);
  border-radius: var(--radius-md);
  color: var(--text-primary);
  background: var(--bg-tertiary);

  code {
    font-family: var(--font-mono);
    font-size: var(--font-size-caption-1);
    color: var(--text-secondary);
  }
}

.chip {
  width: 120px;
  height: 90px;
  background: var(--brand-primary);
  color: #fff;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--spacing-4);

  code {
    font-family: var(--font-mono);
    font-size: var(--font-size-footnote);
  }

  span {
    font-size: var(--font-size-caption-2);
    opacity: 0.85;
  }

  &.shadow-chip {
    background: var(--bg-primary);
    color: var(--text-primary);
    border-radius: var(--radius-md);
    border: 1px solid var(--separator);
    width: 200px;
    height: 90px;

    span {
      font-family: var(--font-mono);
      font-size: 10px;
      color: var(--text-secondary);
      max-width: 100%;
      padding: 0 var(--spacing-8);
      text-align: center;
      word-break: break-all;
    }
  }
}

.spacing-list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-8);
}

.spacing-row {
  display: grid;
  grid-template-columns: 60px 1fr auto;
  align-items: center;
  gap: var(--spacing-12);

  .spacing-name {
    font-family: var(--font-mono);
    color: var(--text-secondary);
    font-size: var(--font-size-footnote);
  }

  .spacing-bar {
    height: 16px;
    background: var(--brand-primary);
    border-radius: 2px;
    min-width: 1px;
  }

  .spacing-spec {
    color: var(--text-tertiary);
    font-family: var(--font-mono);
    font-size: var(--font-size-caption-1);
  }
}

.motion-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: var(--spacing-12);
}

.motion-cell {
  border: 1px solid var(--separator);
  border-radius: var(--radius-sm);
  padding: var(--spacing-12);
  background: var(--bg-tertiary);
  display: flex;
  flex-direction: column;
  gap: var(--spacing-4);

  code {
    font-family: var(--font-mono);
    font-size: var(--font-size-footnote);
  }

  span {
    color: var(--text-secondary);
    font-size: var(--font-size-caption-1);

    &.mono {
      font-family: var(--font-mono);
      font-size: 10px;
    }
  }
}

.weight-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: var(--spacing-12);
}

.weight-cell {
  border: 1px solid var(--separator);
  border-radius: var(--radius-sm);
  padding: var(--spacing-12);
  background: var(--bg-tertiary);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--spacing-4);

  .weight-sample {
    font-size: 22px;
    color: var(--text-primary);
  }

  code {
    font-family: var(--font-mono);
    font-size: var(--font-size-footnote);
    color: var(--text-secondary);
  }

  span {
    font-family: var(--font-mono);
    font-size: var(--font-size-caption-1);
    color: var(--text-tertiary);
  }
}
</style>

<!-- 引入 type ramp 工具类（非 scoped，确保 .text-* 在模板中生效） -->
<style lang="scss">
@import '@/theme/typography.scss';
</style>
