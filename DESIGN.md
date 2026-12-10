---
version: alpha
name: hiSound 白昼
description: 本机音乐库的浅色界面。暖白纸色底、墨黑字、宋体标题、一种朱红点睛；一行并排两首，一屏多看歌。
colors:
  primary: "#d4400a"
  on-primary: "#ffffff"
  primary-container: "#f8ebe4"
  on-primary-container: "#a8320a"
  on-surface-primary: "#b53608"
  surface: "#fbfaf7"
  surface-container-low: "#f2f0ea"
  surface-container: "#ffffff"
  surface-container-high: "#ebe8e1"
  surface-sunken: "#f6f5f1"
  on-surface: "#18181b"
  on-surface-variant: "#505057"
  on-surface-subtle: "#6b6b72"
  on-disabled: "rgba(24, 24, 27, 0.38)"
  inverse-surface: "#18181b"
  inverse-on-surface: "#ffffff"
  inverse-on-surface-variant: "#a3a3a4"
  inverse-success: "#5fd49a"
  inverse-error: "#ff8a7a"
  outline: "rgba(24, 24, 27, 0.08)"
  outline-strong: "rgba(24, 24, 27, 0.16)"
  state-hover: "rgba(24, 24, 27, 0.04)"
  state-hover-strong: "rgba(24, 24, 27, 0.08)"
  scrim: "rgba(24, 24, 27, 0.48)"
  waveform: "rgba(24, 24, 27, 0.16)"
  error: "#b42318"
  on-error: "#ffffff"
  error-container: "#f5e9e5"
  mood-1: "#1f9a63"
  mood-1-container: "#e1eee5"
  on-mood-1-container: "#1c6646"
  mood-2: "#e5493a"
  mood-2-container: "#f8e5e0"
  on-mood-2-container: "#93352e"
  mood-3: "#6d5ae6"
  mood-3-container: "#eae7f5"
  on-mood-3-container: "#4b4095"
  mood-4: "#e0558f"
  mood-4-container: "#f8e6eb"
  on-mood-4-container: "#903d61"
  mood-5: "#c98d00"
  mood-5-container: "#f5edd9"
  on-mood-5-container: "#825e0b"
  mood-6: "#2a84d6"
  mood-6-container: "#e2ecf3"
  on-mood-6-container: "#23598b"
typography:
  headline-lg:
    fontFamily: "'Songti SC', 'STSong', ui-serif, serif"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 32px
    letterSpacing: 1px
  headline-md:
    fontFamily: "'Songti SC', 'STSong', ui-serif, serif"
    fontSize: 22px
    fontWeight: 700
    lineHeight: 28px
    letterSpacing: 1px
  headline-sm:
    fontFamily: "'Songti SC', 'STSong', ui-serif, serif"
    fontSize: 18px
    fontWeight: 700
    lineHeight: 24px
    letterSpacing: 0.5px
  brand:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Helvetica Neue', sans-serif"
    fontSize: 18px
    fontWeight: 700
    lineHeight: 24px
    letterSpacing: -0.2px
  title-lg:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Helvetica Neue', sans-serif"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 20px
  title-md:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Helvetica Neue', sans-serif"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 20px
  title-section:
    fontFamily: "'Songti SC', 'STSong', ui-serif, serif"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.8px
  body-md:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Helvetica Neue', sans-serif"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 20px
  body-sm:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Helvetica Neue', sans-serif"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
  label-lg:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Helvetica Neue', sans-serif"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 20px
  label-md:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Helvetica Neue', sans-serif"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
  label-sm:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Helvetica Neue', sans-serif"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 16px
  label-xs:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Helvetica Neue', sans-serif"
    fontSize: 10px
    fontWeight: 600
    lineHeight: 12px
  label-mono:
    fontFamily: "ui-monospace, 'SF Mono', Menlo, monospace"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 2px
spacing:
  xs: 4px
  sm: 8px
  md: 12px
  lg: 16px
  xl: 24px
  sidebar-width: 232px
  topbar-height: 56px
  control-height: 32px
  icon-button: 28px
  icon-sm: 12px
  icon-md: 16px
  line-strong: 2px
  hit-target: 44px
  row-height: 48px
  cover-size: 40px
  waveform-height: 24px
  waveform-bar: 2px
  waveform-bar-gap: 3px
  waveform-show-min: 560px
  tags-show-min: 440px
  actions-inline-min: 380px
  tag-height: 20px
  compare-card-height: 56px
rounded:
  xs: 4px
  sm: 6px
  md: 8px
  lg: 12px
  xl: 16px
  full: 999px
components:
  app-sidebar:
    backgroundColor: "{colors.surface-container-low}"
    textColor: "{colors.on-surface-variant}"
    width: "{spacing.sidebar-width}"
  brand:
    backgroundColor: "{colors.surface-container-low}"
    textColor: "{colors.on-surface}"
    typography: "{typography.brand}"
  brand-logo:
    backgroundColor: "{colors.inverse-surface}"
    textColor: "{colors.inverse-on-surface}"
    rounded: "{rounded.sm}"
    size: 24px
  segmented:
    backgroundColor: "{colors.surface-container-high}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.label-lg}"
    rounded: "{rounded.full}"
    height: "{spacing.control-height}"
    padding: "{spacing.xs}"
  segmented-hover:
    backgroundColor: "{colors.surface-container-high}"
    textColor: "{colors.on-surface}"
  segmented-active:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
  search-field:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.full}"
    height: "{spacing.control-height}"
  search-field-placeholder:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
  sidebar-section-label:
    backgroundColor: "{colors.surface-container-low}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.title-section}"
    height: "{spacing.control-height}"
  nav-item:
    backgroundColor: "{colors.surface-container-low}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.label-lg}"
    rounded: "{rounded.full}"
    height: "{spacing.control-height}"
  nav-item-hover:
    backgroundColor: "{colors.state-hover}"
  nav-item-active:
    backgroundColor: "{colors.inverse-surface}"
    textColor: "{colors.inverse-on-surface}"
  nav-item-count:
    backgroundColor: "{colors.surface-container-low}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.label-sm}"
  nav-item-active-count:
    backgroundColor: "{colors.inverse-surface}"
    textColor: "{colors.inverse-on-surface-variant}"
  nav-item-drop-target:
    backgroundColor: "{colors.primary-container}"
    textColor: "{colors.on-primary-container}"
  nav-item-input:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.label-lg}"
  nav-item-open:
    backgroundColor: "{colors.surface-container-low}"
    textColor: "{colors.on-surface}"
  nav-subitem:
    backgroundColor: "{colors.surface-container-low}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.label-lg}"
    rounded: "{rounded.full}"
    height: "{spacing.control-height}"
  nav-subitem-guide:
    backgroundColor: "{colors.outline-strong}"
  page-title:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface}"
    typography: "{typography.headline-md}"
  page-title-count:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.body-sm}"
  button-primary:
    backgroundColor: "{colors.inverse-surface}"
    textColor: "{colors.inverse-on-surface}"
    typography: "{typography.title-md}"
    rounded: "{rounded.full}"
    height: "{spacing.control-height}"
  button-primary-disabled:
    backgroundColor: "{colors.surface-container-high}"
    textColor: "{colors.on-disabled}"
  button-danger:
    backgroundColor: "{colors.error}"
    textColor: "{colors.on-error}"
    typography: "{typography.title-md}"
    rounded: "{rounded.full}"
    height: "{spacing.control-height}"
  button-tool:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.label-lg}"
    rounded: "{rounded.full}"
    height: "{spacing.control-height}"
  button-tool-hover:
    backgroundColor: "{colors.state-hover}"
  button-ghost:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.label-md}"
    rounded: "{rounded.full}"
    height: "{spacing.icon-button}"
  button-ghost-hover:
    backgroundColor: "{colors.state-hover-strong}"
  button-ghost-disabled:
    textColor: "{colors.on-disabled}"
  icon-button:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface-subtle}"
    rounded: "{rounded.full}"
    size: "{spacing.icon-button}"
  icon-button-hover:
    backgroundColor: "{colors.state-hover-strong}"
  icon-button-on:
    textColor: "{colors.primary}"
  icon-button-disabled:
    textColor: "{colors.on-disabled}"
  icon-button-danger-hover:
    backgroundColor: "{colors.error-container}"
    textColor: "{colors.error}"
  switch:
    backgroundColor: "{colors.outline-strong}"
    rounded: "{rounded.full}"
    width: 28px
    height: 16px
  switch-on:
    backgroundColor: "{colors.primary}"
  switch-knob:
    backgroundColor: "{colors.surface-container}"
    rounded: "{rounded.full}"
    size: "{spacing.icon-sm}"
  slider:
    backgroundColor: "{colors.outline-strong}"
    rounded: "{rounded.full}"
    width: 72px
    height: "{spacing.xs}"
  slider-filled:
    backgroundColor: "{colors.on-surface-variant}"
  slider-thumb:
    backgroundColor: "{colors.surface-container}"
    rounded: "{rounded.full}"
    size: "{spacing.icon-sm}"
  menu:
    backgroundColor: "{colors.surface-container}"
    rounded: "{rounded.lg}"
    width: 144px
  menu-item:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.label-lg}"
    rounded: "{rounded.md}"
    height: "{spacing.control-height}"
  menu-item-hover:
    backgroundColor: "{colors.state-hover}"
  menu-item-checked:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
  menu-item-check:
    textColor: "{colors.primary}"
  menu-item-danger:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.error}"
  menu-item-danger-hover:
    backgroundColor: "{colors.error-container}"
    textColor: "{colors.error}"
  kbd:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.label-xs}"
    rounded: "{rounded.xs}"
    height: "{spacing.icon-md}"
  list-item:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface}"
    typography: "{typography.title-md}"
    height: "{spacing.row-height}"
  list-item-artist:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.body-sm}"
  list-item-index:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.body-sm}"
  list-item-selected-index:
    backgroundColor: "{colors.primary-container}"
    textColor: "{colors.on-surface-subtle}"
  list-item-hover:
    backgroundColor: "{colors.state-hover}"
  list-item-selected:
    backgroundColor: "{colors.primary-container}"
    textColor: "{colors.on-surface}"
  list-item-selected-artist:
    backgroundColor: "{colors.primary-container}"
    textColor: "{colors.on-surface-variant}"
  list-item-playing:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-primary}"
  list-item-landed:
    backgroundColor: "{colors.primary-container}"
  list-item-tags:
    width: 88px
  list-item-duration:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.body-sm}"
    width: "{spacing.control-height}"
  sfx-item-duration:
    width: 48px
  list-item-marks:
    textColor: "{colors.primary}"
    size: "{spacing.icon-sm}"
  list-item-progress:
    backgroundColor: "{colors.outline-strong}"
    height: "{spacing.line-strong}"
  list-item-progress-played:
    backgroundColor: "{colors.primary}"
  cover:
    backgroundColor: "{colors.surface-container-high}"
    textColor: "{colors.on-surface-variant}"
    rounded: "{rounded.sm}"
    size: "{spacing.cover-size}"
  cover-overlay:
    backgroundColor: "{colors.scrim}"
    textColor: "{colors.inverse-on-surface}"
  waveform:
    backgroundColor: "{colors.waveform}"
    height: "{spacing.waveform-height}"
  waveform-played:
    backgroundColor: "{colors.primary}"
  waveform-head:
    backgroundColor: "{colors.on-surface}"
    width: "{spacing.line-strong}"
  waveform-pending:
    backgroundColor: "{colors.outline-strong}"
  mood-tag:
    typography: "{typography.label-sm}"
    rounded: "{rounded.full}"
    height: "{spacing.tag-height}"
  mood-tag-1:
    backgroundColor: "{colors.mood-1-container}"
    textColor: "{colors.on-mood-1-container}"
  mood-tag-2:
    backgroundColor: "{colors.mood-2-container}"
    textColor: "{colors.on-mood-2-container}"
  mood-tag-3:
    backgroundColor: "{colors.mood-3-container}"
    textColor: "{colors.on-mood-3-container}"
  mood-tag-4:
    backgroundColor: "{colors.mood-4-container}"
    textColor: "{colors.on-mood-4-container}"
  mood-tag-5:
    backgroundColor: "{colors.mood-5-container}"
    textColor: "{colors.on-mood-5-container}"
  mood-tag-6:
    backgroundColor: "{colors.mood-6-container}"
    textColor: "{colors.on-mood-6-container}"
  mood-dot:
    rounded: "{rounded.full}"
    size: "{spacing.sm}"
  mood-dot-1:
    backgroundColor: "{colors.mood-1}"
  mood-dot-2:
    backgroundColor: "{colors.mood-2}"
  mood-dot-3:
    backgroundColor: "{colors.mood-3}"
  mood-dot-4:
    backgroundColor: "{colors.mood-4}"
  mood-dot-5:
    backgroundColor: "{colors.mood-5}"
  mood-dot-6:
    backgroundColor: "{colors.mood-6}"
  compare-dock:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.title-md}"
    rounded: "{rounded.xl}"
  compare-dock-count:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.label-sm}"
  compare-dock-hint:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.body-sm}"
  compare-dock-time:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.label-md}"
  compare-card:
    backgroundColor: "{colors.surface-sunken}"
    textColor: "{colors.on-surface}"
    typography: "{typography.title-md}"
    rounded: "{rounded.lg}"
    height: "{spacing.compare-card-height}"
  compare-card-hover:
    backgroundColor: "{colors.surface-container-high}"
    textColor: "{colors.on-surface}"
  compare-card-active:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
  compare-card-key-active:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
  compare-card-waveform:
    height: "{spacing.icon-md}"
  compare-card-remove:
    backgroundColor: "{colors.inverse-surface}"
    textColor: "{colors.inverse-on-surface}"
    rounded: "{rounded.full}"
    size: 20px
  drop-slot:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.lg}"
    height: "{spacing.compare-card-height}"
  drop-slot-active:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-primary}"
  tooltip:
    backgroundColor: "{colors.inverse-surface}"
    textColor: "{colors.inverse-on-surface}"
    typography: "{typography.label-sm}"
    rounded: "{rounded.xs}"
    height: 20px
  toast:
    backgroundColor: "{colors.inverse-surface}"
    textColor: "{colors.inverse-on-surface}"
    typography: "{typography.label-lg}"
    rounded: "{rounded.full}"
    height: 40px
  toast-icon:
    backgroundColor: "{colors.inverse-surface}"
    textColor: "{colors.inverse-success}"
  toast-error-icon:
    backgroundColor: "{colors.inverse-surface}"
    textColor: "{colors.inverse-error}"
  dialog:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.headline-sm}"
    rounded: "{rounded.xl}"
    width: 400px
  dialog-detail:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.body-md}"
  dialog-scrim:
    backgroundColor: "{colors.scrim}"
  details-dialog:
    width: 560px
  details-cover:
    backgroundColor: "{colors.surface-container-high}"
    textColor: "{colors.on-surface-variant}"
    rounded: "{rounded.lg}"
    size: 144px
  details-meta:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.body-sm}"
  details-meta-label:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
  text-field:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.body-md}"
    rounded: "{rounded.full}"
    height: "{spacing.control-height}"
  text-field-label:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.label-sm}"
  text-field-placeholder:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
  text-field-disabled:
    textColor: "{colors.on-disabled}"
  checkbox:
    rounded: "{rounded.xs}"
    size: "{spacing.icon-md}"
  checkbox-checked:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
  dialog-head:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.headline-lg}"
  dialog-eyebrow:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.label-mono}"
  import-dialog:
    width: 720px
  settings-dialog:
    width: 560px
  settings-label:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.label-sm}"
  settings-folder:
    backgroundColor: "{colors.surface-container}"
    rounded: "{rounded.lg}"
    height: 64px
  settings-folder-icon:
    backgroundColor: "{colors.inverse-surface}"
    textColor: "{colors.inverse-on-surface}"
    rounded: "{rounded.md}"
    size: "{spacing.cover-size}"
  settings-folder-glyph:
    size: 20px
  settings-folder-name:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.title-md}"
  settings-folder-path:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.body-sm}"
  settings-hint:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.body-sm}"
  import-drop-zone:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.xl}"
    height: 200px
  import-drop-zone-hover:
    backgroundColor: "{colors.surface-sunken}"
  import-drop-title:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.title-lg}"
  import-drop-icon:
    backgroundColor: "{colors.inverse-surface}"
    textColor: "{colors.inverse-on-surface}"
    rounded: "{rounded.lg}"
    size: 48px
  import-drop-glyph:
    size: 24px
  import-drop-compact:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.title-md}"
    height: 64px
  import-drop-compact-icon:
    rounded: "{rounded.md}"
    size: "{spacing.control-height}"
  import-sources:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.body-md}"
    height: 56px
  import-hint:
    backgroundColor: "{colors.surface-container-low}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.md}"
  chip:
    backgroundColor: "{colors.surface-container-low}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.label-lg}"
    rounded: "{rounded.full}"
    height: "{spacing.control-height}"
  chip-hover:
    backgroundColor: "{colors.surface-container-high}"
    textColor: "{colors.on-surface}"
  chip-disabled:
    backgroundColor: "{colors.surface-container-low}"
    textColor: "{colors.on-surface-subtle}"
  import-progress:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.body-sm}"
  import-list:
    height: 448px
  import-item:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.title-md}"
    height: 64px
  import-item-cover:
    size: 48px
  import-item-detail:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.body-sm}"
  import-item-status:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
    typography: "{typography.body-sm}"
    width: 96px
  import-item-error:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.error}"
  import-item-muted:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-subtle}"
  import-drop:
    backgroundColor: "{colors.surface}"
  import-drop-target:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface}"
    typography: "{typography.title-lg}"
    rounded: "{rounded.xl}"
    width: 480px
    height: 240px
  import-drop-hint:
    backgroundColor: "{colors.surface-container}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.body-sm}"
  drag-ghost:
    backgroundColor: "{colors.inverse-surface}"
    textColor: "{colors.inverse-on-surface}"
    typography: "{typography.label-lg}"
    rounded: "{rounded.md}"
    height: 40px
  drag-ghost-cover:
    rounded: "{rounded.xs}"
    size: "{spacing.control-height}"
  empty-state:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface}"
    typography: "{typography.headline-sm}"
    padding: 96px
  empty-state-detail:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface-variant}"
    typography: "{typography.body-sm}"
  error-message:
    backgroundColor: "{colors.error-container}"
    textColor: "{colors.error}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.md}"
  skeleton:
    backgroundColor: "{colors.surface-container-high}"
    rounded: "{rounded.xs}"
  reading-progress:
    backgroundColor: "{colors.surface-container-high}"
    rounded: "{rounded.full}"
    height: "{spacing.xs}"
    width: 240px
  reading-progress-bar:
    backgroundColor: "{colors.primary}"
---

# hiSound 设计规范：白昼

这份文件是 hiSound 界面样子的唯一出处。上面 `---` 之间是令牌（颜色、字、间距、圆角、零件），下面是为什么这样定、怎么用。
改风格只改这里，再运行 `python3 scripts/design/build_tokens.py` 生成 `web/tokens.css`；页面和零件只引用令牌，不写具体的颜色和尺寸。

## Overview

浅色、安静、像一本排得很密的杂志。挑配乐时眼睛要在几十首歌之间来回扫，所以界面本身退到后面：
暖白的纸色底，墨黑的字，标题用宋体带一点书卷气，整个界面只有一种朱红点睛，用在「正在发生」的地方
（播放进度、星标、开关、焦点、选中的比较卡）。

密度优先：一行左右并排两首（很宽时三首），每首一条 48 像素高、封面 40 像素（2026-12-08 维护者选的「适中」）。
一条里放不下时按顺序收起：先收波形，再收情绪标签，最后四个按钮不再占地方、悬停时浮在右边；歌名和时长一直留着。
入库日期不在一首里显示（2026-12-09 维护者定），按「最近入库」排序照旧。

## Colors

- **朱红 Primary (#d4400a)**：唯一的点睛色。播放进度、点亮的星标、打开的开关、焦点框、选中的比较卡。不要拿它做大面积底色。
- **文字用的朱红 (#b53608)**：正在播放那首的歌名和时长。比点睛色深一档，保证在白底上对比度够。
- **纸色 Surface (#fbfaf7)**：主区的底。侧栏是更深一点的 #f2f0ea；浮起来的卡片、正在播放那首是纯白。
- **错误红 Error (#b42318)**：只给「找不回来」的动作和出错的话：删除键悬停、确认框里的删除按钮、菜单里的永久删除、出错条。
- **墨色 On-surface (#18181b)**：正文和标题。次要文字 #505057，再次要的 #6b6b72（只用于说明、计数、占位）。
- **反色 (#18181b 底、白字)**：选中的导航、主按钮、提示条、悬停时间——小面积的「重」元素。
- **情绪色**：六种，按情绪新建的顺序轮着用。圆点用原色；标签的底是原色 12% 叠在纸色上，字是原色 60% 掺墨色。
- **半透明的几种**（细线、悬停、波形底色、遮罩、禁用的字）叠在什么底上都合适，所以不写成实色；要算对比度的组合一律写成实色。
- **禁用的字 (on-disabled)** 不要求对比度：按无障碍标准，不能操作的控件不计对比度，所以禁用零件只写字色、不和底色配对。
- **图标的朱红**（点亮的星标、菜单里的勾）只要求 3:1（图标不是文字），所以只写字色、不和底色配对。

## Typography

- 西文和数字用系统字体（SF Pro），中文用苹方；标题和侧栏的分区名用宋体（Songti SC）。
- 左上角的「hiSound」字样（`brand`）用系统无衬线字体的粗体，字距收紧一点，不用宋体（2026-12-09 维护者定）。
- 列表里一首的歌名 13 号半粗、行高 20，歌手 12 号、行高 16，中间空 4，三样加起来正好和 40 像素的封面一样高。
- 序号、时长、计数一律等宽数字，上下对得齐。
- 行高都是 4 的倍数。

## Layout

- 4 像素网格：边距、间距、控件高度、图标外框、栏宽都是 4 的倍数；1 像素的细线、阴影参数、胶囊圆角例外。
- 左边栏 232 宽；品牌下面是「音乐｜音效」两格切换（`segmented`：浅灰的槽里一块浮起来的白底，切换时滑过去），再往下是搜索和导航。
  最底下一行灰字是总量（几首 · 几小时，或几个音效）；在 Mac App 里这一行右边是设置的齿轮（`icon-button`），和上面情绪那一行的「+」在同一列。
  顶栏 56 高，放标题、添加音乐、排序、悬停试听、音量。
- 在 Mac App 里（规格-05）：窗口没有单独的标题栏，页面铺到最顶；左上角红黄绿三个圆钮那一条（28 高，App 告诉页面）左边栏和右边各自让开，
  让出来的那一条是各栏自己的底色，看上去只是上边的留白多了一条；按住它拖窗口。全屏时没有这一条。
  窗口默认 1280×800，最小 880×600（再窄左边栏和两列歌放不下）。
- 列表一行并排两首；每首宽到放得下波形（内容宽 `waveform-show-min` 560，加上左右留白共 584）时才再多并排一首。
- 一首里从左到右：序号 | 封面 | 歌名和歌手 | 情绪 | 波形 | 时长 | 四个按钮。
- 序号按当前列表的顺序从 1 数起：左右并排的两首是 1、2，下一行 3、4。序号那一列的宽按曲库总首数的位数算（至少两位），
  个位对齐；换到星标、情绪、搜索结果时这一列不变宽窄，封面不跳。正在播的那首，序号和歌名一起变朱红。
  内容宽不到 560 收起波形，不到 `tags-show-min` 440 收起情绪标签，不到 `actions-inline-min` 380 四个按钮不再占一列，
  鼠标移上来时浮在这一条右边（白底胶囊，压在时长上），歌名留得下。
  四个按钮（星标、在访达中显示、加入比较区、永久删除）平时只露出点亮的，鼠标移上来才全部出来；删除键悬停时变红（`icon-button-danger-hover`）。
  按钮收起时看不到哪些点亮了：加了星标、在比较区里的，时长左边留一个朱红的小图标（`list-item-marks`，`icon-sm` 12），
  鼠标移上来按钮浮出时让开（2026-12-09 维护者定）。
- 音效页（规格-04）和音乐用同一种行：封面那格是音效图标（和没有封面的歌一样的浅灰底），第二行是分类，没有情绪那一格，
  按钮是星标、在访达中显示、永久删除（没有比较区）；时长写到 0.1 秒（「0.8 秒」「12.4 秒」，一分钟以上照歌的写法），所以时长那一列放宽到 `sfx-item-duration` 48。
  左边栏搜索框照旧，下面是「全部音效」「星标」，再下面「分类」一组：音效库里一个子文件夹一类，文件夹图标、名字、个数，和情绪一组排法一样；
  顶栏没有「添加音乐」，排序菜单换成「最近放进来、名字、分类、时长」。音效页没有比较区，提示条浮在页面底部同样的位置。
- 波形收起时，正在播的那首底下有一条细进度线（`line-strong` 粗），从歌名左边起，点它跳到那个位置。
- 波形画成一根根竖条：条宽 `waveform-bar` 2、条距 `waveform-bar-gap` 3，两头是圆的，最安静的地方留一个圆点。
  这是画出来的图形（像图标的线宽），不是版面间距，所以不按 4 像素网格。
- 可点的东西实际点击范围不小于 `hit-target` 44 像素高，图标按钮靠透明的外扩补足。
- 图标两档：`icon-md` 16（导航、按钮、搜索框里的图标，左边缘对齐成一列）、`icon-sm` 12（下拉箭头、播放键、移出键）。

## Elevation & Depth

层次主要靠底色深浅，阴影只给「浮起来」的东西，而且都很淡。

| 令牌 | 值 | 用在哪 |
| --- | --- | --- |
| `shadow-control` | `0 1px 2px rgba(24, 24, 27, 0.24)` | 开关的圆钮、主按钮、音量滑块、比较卡的移出键、两格切换选中的那格 |
| `shadow-cover` | `0 0 0 1px rgba(24, 24, 27, 0.06), 0 1px 3px rgba(24, 24, 27, 0.1)` | 封面 |
| `shadow-raised` | `0 1px 2px rgba(24, 24, 27, 0.05), 0 4px 12px rgba(24, 24, 27, 0.06)` | 正在播放的那首、选中的比较卡 |
| `shadow-floating` | `0 0 0 1px rgba(24, 24, 27, 0.05), 0 1px 2px rgba(24, 24, 27, 0.05), 0 12px 32px rgba(24, 24, 27, 0.1)` | 底部比较区 |
| `shadow-overlay` | `0 0 0 1px rgba(24, 24, 27, 0.06), 0 12px 32px rgba(24, 24, 27, 0.22)` | 菜单、提示条、确认框 |

## Shapes

圆润但不幼稚：能做成胶囊的（导航项、按钮、搜索框、标签）都是胶囊；块状的东西按大小配圆角，
封面 6、菜单和比较卡 12、比较区和确认框 16。

一首的圆角跟着封面走：封面圆角 6 + 封面到这一条上下边的距离 4 = 10，两个圆角同心，悬停、选中时底色的边和封面看着是一套。
所以一首不单写圆角，样式里按这个式子算；改封面大小、行高或封面圆角，它自己跟着变。
菜单里的一项同理：菜单圆角 12 − 菜单内边距 4 = 8。

## Motion

动效只用来交代「状态变了」，不表演。

| 令牌 | 值 | 用在哪 |
| --- | --- | --- |
| `motion-state-change` | `0.16s cubic-bezier(0.2, 0.8, 0.2, 1)` | 悬停、选中、开关、按钮出现 |
| `motion-surface-enter` | `0.28s cubic-bezier(0.2, 0.8, 0.2, 1)` | 提示条进出、比较区收起展开 |
| `motion-reorder` | `0.32s cubic-bezier(0.3, 0, 0.1, 1)` | 列表重排：换了歌的一格滚一下（翻牌） |
| `motion-reorder-step` | `0.024s` | 列表重排：相邻两格先后滚的间隔 |
| `motion-reorder-wave` | `0.3s` | 列表重排：要滚的格子多时，第一格到最后一格最多隔这么久（间隔跟着缩短） |
| `motion-landing` | `1.1s ease-out` | 列表重排：改了星标的那首落下后，底色亮一下再退掉 |
| `motion-icon-pop` | `0.42s ease-out` | 点亮星标时星星弹一下 |

加、取消星标后列表重排（加了星标的排最前）像翻牌：眼前每个换了歌的格子各自滚一格，旧的滚出去、新的滚进来，
都关在自己那一格里，不穿过别的格子（`motion-reorder`）。加星标时新的从上面滚进来，取消时从下面；
从改了星标的那首离开的那一格开始，一格一格（`motion-reorder-step`，格子多时整道波压在 `motion-reorder-wave` 以内）滚到它落下的那一格。
它落下后底色亮一下再退掉（`list-item-landed`，`motion-landing`）。点亮星标时星星弹一下（`motion-icon-pop`），熄灭时缩一下（`motion-surface-enter`）。
系统设了「减少动态效果」就不滚、星星不弹，直接排好，只留落下那一下亮色（2026-12-09 维护者在三种做法里选了翻牌，工单-015）。

## Components

上面 `components` 里每个零件写了底色和字色的组合，官方检查工具会逐个算对比度（不低于 4.5:1）。
生成样式文件时，每个零件的每一项都变成一个变量（如 `list-item-playing` 的字色是 `--list-item-playing-color`），
零件样式按名字引用它们，所以这里改了零件的颜色、尺寸，界面跟着变。
零件的样子以 `web/components.css`（框和框里的零件在 `web/dialogs.css`）为准（每个零件的各种状态用 `is-*` 类名区分，如 `is-hover`、`is-playing`）。

- **确认框（`dialog`）**：永久删除这类找不回来的动作先弹它。整页盖一层半透明遮罩（`dialog-scrim`），中间一张 400 宽的白卡片：
  宋体标题说清要做什么（「永久删除『晚风吹过的站台』？」），下面一句后果，右下「取消」和红色的确认（`button-danger`）。
  打开时焦点在「取消」上，按回车不会误删；按 Esc 或点遮罩等于取消。
- **详情框（`details-dialog`）**：右键一首「详情和封面…」弹出，和确认框同一套遮罩、卡片和宋体标题（`dialog`），只是宽 560。
  左边 144 的大封面（`details-cover`，圆角 12），隔 8 是一行换封面的按钮（`button-ghost`）：左「换一张」（开着封面池才有）、右「选图片…」，
  两个按钮的字和封面左右两边对齐，悬停的底色往外伸；没开封面池时只有「选图片…」，靠左（字和封面、下面的详情左边齐）。封面连按钮 180 高，和右边歌名、歌手、专辑三个输入框（`text-field`，连标签 180 高）上下对齐。
  换了的封面先在框里预览：新的一张盖在旧的上面淡入（`motion-surface-enter`）；正在取图时封面一明一暗（和加载中的骨架一样）；
  从访达拖一张图片到大封面上，封面外围亮一圈 2 的朱红（`line-strong`），松手就换。
  下面隔一条细线是只读的详情（`details-meta`：发行日期、时长、入库时间、大小、文件、来源），标签用更浅的字（`details-meta-label`）。
  右下「取消」和「保存」（`button-primary`）；改过详情的歌，左下多一个「恢复识别时的详情」（`button-ghost`）。
- **输入框（`text-field`）**：上面一行小字标签（`text-field-label`），下面一条 32 高的胶囊框，细描边；聚焦时和搜索框一样朱红描边加一圈浅朱红。
  内容不对（比如歌名空着）时描边变成错误红，框下面的出错条说为什么。正在保存时框不能改，字变浅（`text-field-disabled`）。
- **勾选框（`checkbox`）**：16 见方、圆角 4，没勾是细描边的白方块，勾上是朱红底白勾（`checkbox-checked`）；不能勾时描边和勾都变浅。
  点击范围靠透明外扩补到 44。
- **添加音乐框（`import-dialog`）**：顶栏「添加音乐」弹出，宽 720，同一套遮罩和卡片，但卡片不留边，分成头、身子、脚三段，段和段之间一条细线。
  头（`dialog-head`）：一行等宽小字「IMPORT · 导入」（`dialog-eyebrow`，字距 2），下面 24 号宋体「添加音乐」（`headline-lg`），右上角一个 ✕（`icon-button`）关框。
  身子：一块白底、1 粗浅灰虚线、圆角 16 的落点（`import-drop-zone`）。上面 200 高整块都能点（点了选文件），
  中间一个 48 见方的黑底圆角方块（`import-drop-icon`，带封面那样的浅阴影），里面 24 的白色上传箭头（`import-drop-glyph`），
  下面「把音频文件拖到这里，或点击选择」（`import-drop-title`，15 号半粗）和一行灰字写支持的格式；
  上面能点的那一块（`import-drop-main`）悬停时底色深一档（`import-drop-zone-hover`）。虚线不用朱红：朱红在这套界面里是「选中、警示」的意思。
  落点下面隔一条细线是 56 高的一条（`import-sources`）：文件夹图标「从这里找新歌」，后面一颗胶囊按钮「剪映缓存」
  （`chip`，32 高，浅灰底，悬停深一档；正在找时字变浅、不能点：`chip-disabled`，脚上说「正在剪映缓存里找新歌…」）。
  有歌以后落点收成 64 高的一条（`import-drop-compact`）：左边 32 见方的黑方块（`import-drop-compact-icon`）和「继续拖进来，或点击选择」（13 号半粗），
  右边隔一条竖的细线是来源那一条（文件夹图标、从这里找新歌、剪映缓存）。
  有没认出来的歌时，列表上面一条浅灰底的提示（`import-hint`）：打开 QQ 音乐的「听歌识曲」，点那一行的播放键让它听，认出来把歌名填上。
  待添加的每首一行 64 高（`import-item`）：勾选框 | 48 的封面（`import-item-cover`）| 歌名（13 号半粗）和「歌手 · 专辑」两行 | 右边一句状态（`import-item-status`，96 宽，右对齐）。
  没认出来的：封面的位置是试听键（点了放这首，再点停），歌名、歌手是两个输入框，填了歌名才勾得上（自动勾上）；
  曲库里已经有的（「已经有了」）、这一批里拖了两次的（「重复了」）、出了错的：字变浅（`import-item-muted`），不能勾，出错的原因用错误红（`import-item-error`）写在第二行；正在认的那首封面一明一暗。
  行多了列表这一块自己滚（最高 448，正好 7 行），上下各一条细线；框不超出窗口。
  脚：左边一句灰字（`import-progress`）：没有歌时说「加进去是复制一份，原文件不动」，有歌后前面多一个「清空列表」（`button-ghost`），
  这句换成进度（在认第几首、认出几首，或者「剪映缓存里没有曲库还没有的歌」）；
  右边「加进曲库（N 首）」（`button-primary`，一首没勾时变浅、不能点：`button-primary-disabled`）。关框用右上角的 ✕ 或 Esc。
- **设置框（`settings-dialog`）**：只在 Mac App 里有，从左边栏底下的齿轮或菜单「hiSound › 设置…」（⌘,）打开。和详情框一样宽 560、
  同一套遮罩、卡片和宋体标题「设置」，右下一个「完成」（`button-primary`）。下面一项一段，现在只有曲库：
  一行小字标签「曲库」（`settings-label`），下面一张 64 高的白卡（`settings-folder`，细描边、圆角 12）：
  左边 40 见方的黑底圆角方块里 20 的白色文件夹（`settings-folder-icon`、`settings-folder-glyph`，带封面那样的浅阴影），
  中间文件夹名（`settings-folder-name`，13 号半粗）和它在哪（`settings-folder-path`，12 号灰字，家目录写成 ~，太长省略），
  右边两颗胶囊按钮「在访达中显示」「更换…」（`chip`，隔 4）。卡下两行灰字（`settings-hint`，一句一行）说这个文件夹管什么、换了会怎样。
  下面一段「音效库」（规格-06），和曲库那段一个样子，两段之间隔 24。以后加设置项，照这一段往下排。
- **拖文件进窗口（`import-drop`）**：从访达拖音频文件到 hiSound 窗口任何地方，整个窗口盖一层纸色（92% 不透明），
  中间一块 480×240 的白卡（`import-drop-target`，2 粗的浅灰虚线），和添加音乐框的落点一个样子：黑方块里白色箭头，
  「松手添加到曲库」（15 号半粗），下面一行小字。从列表里拖歌不出这层。
- **音效的分类（`nav-subitem`）**：音效那边左边栏「分类」下按分类表的先后列出大类（`nav-item`，文件夹图标、名字、个数）。
  点一个大类：看这一类全部（大类那一行是黑底的 `nav-item-active`），并在下面展开它的小类，别的大类收起。
  小类一行 32 高（`nav-subitem`），没有图标，字和大类的名字左边对齐；小类这一列左边有一条竖的细线（`nav-subitem-guide`，在大类图标的正中），
  黑底只盖住细线右边。点了小类，小类那一行黑底，大类那一行字变深（`nav-item-open`）表示「在这一类里面」。
  「待整理」有音效时放在最下面，和上面隔开 8，图标是收件盘。
- **读音效库的进度（`reading-progress`）**：第一次读几千个音效要一会儿，音效列表的位置先显示和空列表同一个样子的宋体标题「正在读音效库」，
  下面一行灰字「读了 1,234 个，一共 5,309 个 · 以后打开就快了」，再下面一条 240 宽、4 高的胶囊进度条（浅灰底、朱红的读过的部分，
  `reading-progress-bar`，宽度变化时滑过去）。读完直接换成列表。
- **右键菜单**：和排序菜单是同一个零件（`menu`），跟着鼠标出现。危险的一项（永久删除）用 `menu-item-danger` 的红字，和上面几项之间隔一条细线。

## Do's and Don'ts

- 要：一屏放下尽量多的歌；放不下的东西按顺序收起，不挤、不换行。
- 要：只有「正在发生」的东西用朱红；同一屏里朱红越少越好。
- 要：文字和底色对比度不低于 4.5:1；要算对比度的组合写成实色。
- 不要：在页面和零件里直接写颜色、字号、阴影的具体值，一律引用令牌。
- 不要：为了好看加大面积的渐变、毛玻璃或粗阴影；封面已经够花了，界面要素净。
