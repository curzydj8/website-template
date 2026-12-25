# Node 工具链(零依赖)

不需要 `npm install`: 只用 Node >= 18 内置模块。镜像 Python 侧工具功能,
给习惯 Node 的使用者同样的 search / list / validate / build。

```bash
cd node
node cli.js search 餐厅            # 同义词扩展搜索(同模板库页面)
node cli.js search pricing --json  # 机器可读输出
node cli.js list --primary 行业服务站 --min-quality 92
node cli.js validate               # 校验全部模板, 失败退出码 1
node build.mjs                     # 先 validate, 再构建 Pages 静态站到 ../dist
node --test                        # 跑测试
# 或用 npm scripts: npm run search -- 餐厅 / npm run validate / npm run build / npm test
```

## 命令

- `search <关键词...>`: 按名称/品牌/标签/分类/风格匹配, 词表同义词双向扩展
  (源自 `templates/catalog.json` 的 `synonyms`), 质量分次序。
- `list`: 列出模板; `--primary` / `--secondary` / `--style` / `--min-quality` 过滤。
- `validate`: 镜像 `scripts/validate_templates.py` 的核心检查(结构/SEO/
  深色/i18n/a11y/五层/交付标签/下载 SHA 等)。Python 版仍是完整门禁
  (30+ 项), 两边结论应在真实损坏时一致。
- `build.mjs`: 先 validate(失败中止), 再调用 `scripts/build_pages.py`
  生成 `dist/`(单一生成器, 避免双份逻辑漂移)。支持 `--out` / `--base-url`
  透传, `--skip-validate` 跳过校验; Python 解释器可用 `PYTHON=` 指定。

通用选项: `--root <仓库目录>`(默认 `node/` 上级, 或环境变量 `WT_ROOT`)、
`--limit n`、`--json`。
