# 自动化写作助手

AI 辅助写作的完整工作流技能，覆盖从创意排水到审校、配图、导出的 13 个阶段。

## 安装

```bash
# 在项目目录下
mkdir -p .claude/skills
git clone https://github.com/你的用户名/auto-writing-agent .claude/skills/auto-writing-agent
```

## 配置配图功能（可选，不配也能用）

配图需要智谱 CogView-4 API Key：

1. 注册 [智谱AI开放平台](https://open.bigmodel.cn/)，获取 API Key
2. 创建配置文件：

```bash
mkdir -p ~/.writing_agent
echo '{"zhipu_api_key": "你的key"}' > ~/.writing_agent/config.json
```

不配 Key 也可以——skill 会在配图阶段自动降级为文字描述推荐。

## 使用

在 Claude Code 中输入写作需求即可自动触发，例如：

```
写一篇关于XX的文章，公众号发布，3000字左右
```

Skill 会自动走完 13 个阶段：排水 → 调研 → 选题 → 风格加载 → 标题生成 → 初稿 → 检测 → 审校 → 再检测 → 首原则检查 → 标题确认 → 配图生成 → 导出。
