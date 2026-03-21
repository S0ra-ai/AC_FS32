# v1.5.0 — LLM 服务通用化 + 离线语音管道默认化

> **状态**: ✅ 已完成  
> **分支**: `feature/llm-simplification`

## 问题背景

### 问题 1: LLM 配置过度设计
- 原有 3 个独立 Provider 类（AliyunLLMProvider / OpenAIProvider / OllamaProvider）
- 其中 Aliyun 和 OpenAI 两个类逻辑完全相同，都用 `openai.OpenAI(base_url=...)` 调用
- Ollama 也支持 `/v1/chat/completions` 兼容接口
- **结论**: 三个类可统一为一个

### 问题 2: 离线语音管道未默认启用
- ASR=Whisper(✅离线), TTS=Piper(✅离线), 但 LLM 默认=Aliyun(❌在线)
- 已有完整离线方案 (Whisper + Ollama + Piper)，应作为默认配置

## 改造内容

### 1. 统一 Provider
- **新建** `OpenAICompatibleProvider` — 唯一的内置 Provider 类
- 仅需 `base_url` + `api_key` + `model` 三要素对接任意 OpenAI 兼容后端
- 向后兼容旧配置格式（`models.default`、`host` 等字段自动识别）
- **删除** `aliyun_provider.py`、`openai_provider.py`、`ollama_provider.py`
- 注册表保留旧类名映射（`AliyunLLMProvider → OpenAICompatibleProvider`）

### 2. 配置简化 (`config/llm_service.json`)
- 从 3 个命名 provider (aliyun/openai/ollama) → 2 个通用实例 (local/cloud)
- `default_provider` 改为 `"local"`（本地 Ollama）
- 用户可任意命名和扩展 provider

### 3. 离线管道默认化
- 默认 LLM provider = `local`（Ollama，http://localhost:11434/v1）
- LLM Agent 理解策略: `keyword_match → local_llm → cloud_llm` 降级链
- 配置字段重命名: `ollama_fallback_enabled → local_llm_fallback_enabled`

### 4. EnvBootstrap 更新
- .env 变量从 `AC_FS32_ALIYUN_*` / `AC_FS32_OPENAI_*` → `AC_FS32_LLM_*` / `AC_FS32_CLOUD_*`
- 首次启动自动写入简化后的 JSON 配置

## 文件变更清单

| 操作 | 文件 | 说明 |
|------|------|------|
| 新建 | `src/sub/llm_service/providers/openai_compatible.py` | 统一 Provider |
| 修改 | `src/sub/llm_service/providers/__init__.py` | 注册表 + 向后兼容映射 |
| 修改 | `src/sub/llm_service/__init__.py` | 描述文本更新 |
| 修改 | `config/llm_service.json` | 简化配置格式 v2.0.0 |
| 修改 | `config/llm_agent.json` | 策略字段重命名 |
| 修改 | `src/sub/llm_service/states.py` | 文档示例更新 |
| 修改 | `src/core/EnvBootstrap.py` | 环境变量映射更新 |
| 修改 | `.env.example` | LLM 配置模板简化 |
| 删除 | `src/sub/llm_service/providers/aliyun_provider.py` | 已合并 |
| 删除 | `src/sub/llm_service/providers/openai_provider.py` | 已合并 |
| 删除 | `src/sub/llm_service/providers/ollama_provider.py` | 已合并 |

## 配置示例

### 本地 Ollama（默认）
```json
{
    "default_provider": "local",
    "providers": {
        "local": {
            "class": "OpenAICompatibleProvider",
            "enabled": true,
            "base_url": "http://localhost:11434/v1",
            "api_key": "ollama",
            "model": "qwen2.5:0.5b"
        }
    }
}
```

### 云端 API（阿里云示例）
```json
{
    "default_provider": "cloud",
    "providers": {
        "cloud": {
            "class": "OpenAICompatibleProvider",
            "enabled": true,
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "api_key": "sk-xxx",
            "model": "qwen-max-latest",
            "vision_model": "qwen-vl-max-latest"
        }
    }
}
```

### 多 Provider 混合
```json
{
    "default_provider": "local",
    "providers": {
        "local": { "class": "OpenAICompatibleProvider", "enabled": true, "base_url": "http://localhost:11434/v1", "model": "qwen2.5:0.5b" },
        "deepseek": { "class": "OpenAICompatibleProvider", "enabled": true, "base_url": "https://api.deepseek.com/v1", "api_key": "sk-xxx", "model": "deepseek-chat" },
        "moonshot": { "class": "OpenAICompatibleProvider", "enabled": true, "base_url": "https://api.moonshot.cn/v1", "api_key": "sk-xxx", "model": "moonshot-v1-8k" }
    }
}
```
