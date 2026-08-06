# 兼容说明

## 原插件 v6 项目

- 标准契约：`设定集/风格契约.md`
- 旧项目常见：`设定集/文风.md`
- 运行状态：`.webnovel/` 与 `.story-system/`

增强版会读取旧文件，但新确认的契约统一写入 `设定集/风格契约.md`。旧文件保留，不删除；两者同时存在时新契约优先。

## 原插件 v7 项目

- 标准契约：`文风/文风铁律.md`

增强版能读取此文件。若项目仍由 v7 工具写入，就不要另建 v6 契约；可在 `.webnovel/style_config.json` 中显式指定：

```json
{
  "contract_path": "文风/文风铁律.md"
}
```

## Agent 兼容

- Claude Code：使用原 `.claude-plugin`、skills 和 agents。
- Codex：使用新增 `.codex-plugin`，技能显示为 `$webnovel-*`；不支持 Claude `Agent` 工具的环境由当前 Agent 串行完成同一检查，不得伪造子代理结果。
- 通用 Agent：安装器复制完整运行时与选定的 `SKILL.md`，通过 `WEBNOVEL_PLUGIN_ROOT` 定位脚本。

所有项目文件使用相对路径；样文画像不记录开发者机器绝对路径。
