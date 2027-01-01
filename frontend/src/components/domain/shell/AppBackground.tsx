/**
 * 全局背景：与配色呼应的低饱和光晕 + 细网格 + 暗角。
 * 纯展示组件，放在 layout 里渲染一次；动效尊重"减少动态效果"设置（见 globals.css）。
 */
export function AppBackground() {
  return (
    <div className="app-bg" aria-hidden>
      <div className="app-bg__glow" />
      <div className="app-bg__grid" />
      <div className="app-bg__vignette" />
    </div>
  );
}
