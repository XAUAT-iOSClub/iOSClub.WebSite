---
version: alpha
name: iOS Club of XAUAT
description: 西安建筑科技大学 iOS 俱乐部官网的视觉规范，基于现有首页与全局主题。
colors:
  light:
    surface: "#FFFFFF"
    on-surface: "#0A0A0A"
    card: "#F8F9FA"
    muted-text: "#6B7280"
    border: "#E5E7EB"
    primary: "#3B82F6"
    focus: "#3B82F6"
  dark:
    surface: "#0A0A0A"
    on-surface: "#FAFAFA"
    card: "#1A1A1A"
    muted-text: "#A3A3A3"
    border: "#262626"
    primary: "#60A5FA"
    focus: "#60A5FA"
  home:
    light-canvas: "#F5F5F7"
    light-heading: "#1D1D1F"
    light-card: "#FFFFFF"
    dark-card: "#1C1C1E"
    dark-card-hover: "#2C2C2E"
    cta: "#0071E3"
    on-cta: "#FFFFFF"
    cta-hover-current: "#0077ED"
    cta-hover-proposed: "#0066CC"
    link-light: "#0066CC"
    link-dark: "#2997FF"
typography:
  body:
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans", sans-serif'
    fontSize: 1rem
    lineHeight: 1.625
  hero-mobile:
    fontSize: 2.25rem
    fontWeight: 700
    lineHeight: 1.25
  hero-tablet:
    fontSize: 3.75rem
    fontWeight: 700
    lineHeight: 1.25
  hero-desktop:
    fontSize: 4.5rem
    fontWeight: 700
    lineHeight: 1.25
  card-title:
    fontSize: 1.5rem
    fontWeight: 700
  action:
    fontSize: 1.05rem
    fontWeight: 600
rounded:
  card: 28px
  glass: 40px
  hero-visual: 3rem
  pill: 9999px
spacing:
  card-gap: 1rem
  page-gutter: 1.5rem
  card-padding: 1.5rem
  hero-gap: 3rem
  hero-desktop-gap: 5rem
motion:
  card-state:
    duration: 300ms
    timingFunction: cubic-bezier(0.25, 0.8, 0.25, 1)
  button-state:
    duration: 300ms
    timingFunction: ease
components:
  home-primary-button:
    backgroundColor: "{colors.home.cta}"
    textColor: "{colors.home.on-cta}"
    typography: "{typography.action}"
    rounded: "{rounded.pill}"
  home-light-card:
    backgroundColor: "{colors.home.light-card}"
    textColor: "{colors.home.light-heading}"
    rounded: "{rounded.card}"
    padding: "{spacing.card-padding}"
  home-dark-card:
    backgroundColor: "{colors.home.dark-card}"
    textColor: "{colors.dark.on-surface}"
    rounded: "{rounded.card}"
    padding: "{spacing.card-padding}"
---

# iOSClub 官网 DESIGN.md

**首页试点 · 初稿。** 以本地 `ae3bdb8` 的源码为基线，区分「当前实现」与「建议修正」。本文件不更改页面；可复现的浏览器验收结果见下文。

## Overview

这是俱乐部的入口，不是产品销售页。让访客一眼找到社团介绍、活动和加入入口。延续首页已有的大字标题、浅色中性底、蓝色动作色与少量渐变。玻璃材质留给品牌视觉；不要给正文、表单和后台叠加同样的装饰。

## Colors

- **全站**：沿用 `frontend/src/style.css` 的 Tailwind 语义变量。Pinia 主题 store 用同一个深色状态更新根节点 `.dark`，并给 `NConfigProvider` 提供 Naive UI 主题。不要为页面另建第二套亮暗模式。
- **首页**：`Home.vue` 的灰色画布、白/深灰卡片、主动作蓝属于局部样式。默认用语义 token，只有遇到明确的首页例外才用 `colors.home`。卡片颜色只作类别或装饰线索，意义由文字表达。
- **建议修正**：白字在主按钮默认 `#0071E3` 上约 **4.70:1**，在现有 hover `#0077ED` 上约 **4.32:1**，低于普通文本 4.5:1。可试 `#0066CC`（约 **5.57:1**）。Chrome 已核实当前实际渲染颜色与源码一致；候选色尚未应用，不把目标色写成现状。

## Typography

中英文都用本机系统字体及现有回退链，不引入 Web 字体。首页标题在移动端、平板、桌面分别使用现有 `text-4xl / md:text-6xl / lg:text-7xl`；Bento 卡片标题用粗体 `text-2xl`。正文允许自然换行，不为追求等高而截掉简介。保留一个页面级 H1，版块与卡片标题顺序为 H2、H3。

## Layout

- Hero 在移动端为单列，现有视觉在上、文案在下；`lg` 为双列，文案在左。两个 CTA 在窄屏纵排，`sm` 起横排。移动端保留约 24px 水平空间。
- Bento 采用单列 → `md` 双列 → `lg` 四列，16px 间距、24px 内边距、28px 圆角；保留重点卡片跨列，阅读与键盘顺序按 DOM，不为视觉排序重排交互。
- 公共站和后台共享主题不等于共享首页排版。表单、对话框与后台组件继续沿用现有 Naive UI，不被首页试点覆盖。

## Components

- 主按钮实例「了解更多」滚动到简介，保留 button 语义。二级「加入我们」与带目标路由的卡片属于导航，后续优先用 `RouterLink`，无需增加嵌套点击元素。
- **建议修正**：About 与 Event 对应的可跳转卡片目前由 `div` 的点击事件导航，卡片内「了解更多」是 `span`。后续将可跳转卡片改为键盘可达的链接，按 Enter 能进入目标页，并提供清晰的 `:focus-visible`。不带链接的卡片只展示内容，不给可点击暗示。
- 深浅色均覆盖默认、hover、焦点；按钮与链接的图标只是辅助线索，不替代标签。避免在同一个页面引入临时的 CSS 色板、圆角梯度或第三套主题变体。

## Motion & Micro-interactions

当前卡片 hover 上移 2px，主按钮略放大；把这些反馈限制在局部交互。背景渐变是装饰，不承载信息。验收时在 `prefers-reduced-motion: reduce` 下禁用纯装饰循环和非必要位移；仍须保留明显的焦点状态。

## Voice & Content Strategy

中文简洁、具体、有校园语境；英文保留正式名称「iOS Club of XAUAT」。优先写清目的地或动作，例如「查看活动」；当一个页面多处出现「了解更多」时，链接可访问名称应能区分。不要加只重复标题的副标题，也不要用渐变色替代信息层级。

## Pilot acceptance

1. 用约 390px 和 1440px 视口分别检查亮色和暗色：无水平溢出，核心动作可见，正文与背景清晰。
2. 检查按钮的实际默认、hover 和键盘焦点颜色；普通文本至少 4.5:1。仅记录源码数值不算浏览器验收。
3. 键盘 Tab 可以到达可导航卡片，Enter 到正确页面，且不会停在纯展示卡片上。检查系统主题、手动主题和减少动态效果。
4. 第一轮只采集截图、记录问题。修复另开差异，不改后台、接口或线上配置。

## 首页浏览器验收记录

2026-12-05，北京时间。Mac mini 上用 Chrome 对与当前工作树同一提交的纯前端副本验收，未连接生产后端。

| 检查项 | 实测结果 |
| --- | --- |
| 390×844、1440×900，各配亮/暗主题 | 四个组合均无水平溢出；主按钮可见，卡片分别为一列和四列。系统主题生效；单独验证了已保存的暗色偏好覆盖系统亮色。 |
| 主按钮默认、hover、键盘 | 四组 computed colors 均为白字，默认色 `#0071E3`（4.70:1），hover `#0077ED`（4.32:1）。可 Tab 到达，有浏览器默认焦点轮廓；Enter 实际触发页面滚动。 |
| 可导航卡片 | 「我们是谁?」「精彩活动」分别可以鼠标点进 `/About` 和 `/Event`，但四组 Tab 检查均跳过两者；实际 DOM 是无链接、`tabIndex=-1` 的 DIV。 |
| 减少动态效果 | 浏览器模拟 `prefers-reduced-motion: reduce` 后，装饰背景的计算样式仍有 `blobFloat` 动画。 |

优先修复：给路由卡片提供原生链接语义和可见焦点；加深主按钮 hover 色；在减少动态效果时关闭装饰循环。此轮仅记录，不更改页面。未验证真实手机、其他浏览器、后端集成或生产部署。

## Sources

- 本地依据：`frontend/src/style.css`、`frontend/src/App.vue`、`frontend/src/stores/theme.ts`、`frontend/src/pages/Home.vue`。
- 方法参考：[Stitch Skills 的源码提取流程](https://github.com/google-labs-code/stitch-skills/blob/main/plugins/stitch-design/skills/extract-design-md/SKILL.md)、[Google Labs DESIGN.md 规范](https://github.com/google-labs-code/design.md/blob/main/docs/spec.md)、[Awesome DESIGN.md 示例](https://github.com/VoltAgent/awesome-design-md)。只借结构和表达方式，不复制其他品牌的视觉。
