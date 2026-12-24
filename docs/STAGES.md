# 分阶段编写顺序（十六题综合）
| 阶段 | 交付物 | 验收 | 依赖 |
|---|---|---|---|
|1 数据层|SQLite 表 settings/pages/posts/versions + 页面 JSON schema|种子数据可查|无|
|2 API 层|REST settings/pages/posts/impact/publish|curl 全通|1|
|3 前台渲染|首页/列表/详情，CSS 变量主题|改主题色刷新生效|2|
|4 管理后台|全维度设置表单+文章 CRUD|改 logo 即时生效|2|
|5 拖拽编辑器|区块拖拽/增删/属性面板|排序保存后前台顺序变|1,2|
|6 依赖图|节点=设置项/页面/区块，边=引用；影响分析 BFS|/api/impact 列受影响页|1|
|7 发布版本|快照/回滚基础|publish 后 versions 有记录|2|
|8 静态化改善|SEO meta、图片懒加载、CDN 缓存、ISR 按需再生（规划）|Lighthouse|3|

# 模块细分层级
网站 → 页面(page) → 区块(block: hero/text/posts) → 组件(component: button) → 元素(element) → 属性(props)。
每级 JSON 节点 {id,type,props,children}，后台按级编辑；再细分到属性即叶子，不再拆。
页面组成部分：HTML 结构、CSS 样式（变量令牌）、JS 脚本、数据（API/DB）、资源（图片/字体）、状态、路由、构建产物。

# 独立编译
本模板零构建：静态文件与 API 分离，改任一 public 文件只影响该文件。
规模化路线：组件级增量构建（Vite/模块联邦微前端）、只编译改动组件并热更新；
依赖图拓扑排序决定编译顺序，循环依赖用 DFS 检测并以事件/状态层打破。

# 静态网站问题与改善
SEO：SSR/预渲染+meta；首屏：关键 CSS 内联、图片压缩懒加载；构建慢：增量构建/ISR；
动态功能：API 岛屿式注入；缓存：CDN+内容哈希；国际化：文案抽离语言包。
