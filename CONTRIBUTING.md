# 贡献指南

1. Fork 仓库，创建功能分支。
2. 新模板：在 `scripts/build_templates.py` 的 `T` 数据表加一条
   （slug、二级分类、名称、品牌、标语、描述、配色、版式、特性、条目、统计），
   全部原创文案与视觉，不复制他人模板代码/素材。
3. 运行 `python3 scripts/build_templates.py` 重新生成，
   再运行 `python3 scripts/validate_templates.py` 与
   `python3 -m unittest discover -s tests -v`，全部通过才提交。
4. 提交 Pull Request，说明分类归属与预览效果。
