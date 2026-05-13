# scripts/

实用脚本集合，按主题分组。

## smoke/
后端冒烟测试（启动验证、Compute Worker 端到端、WS 协议握手等）。
入口脚本：
- `smoke/backend_startup.py`：BE-02 / BE-04 启停冒烟与 WS 协议自检
- `smoke/compute_worker.py`：BE-06 Worker API / 产物 / 失败态 smoke

详见 `doc/api/SMOKE_REPORT.md`。

## 演示物料生成
为「智巡」作品演示页面（`frontend/src/pages/showcase/*.vue`）准备静态素材。

- `generate_showcase_tts.py`：用 Piper 把指令文本合成为 16-bit PCM wav；输出到 `frontend/src/static/showcase/*.wav`。需要本地装好 `piper` 与 `zh_CN-huayan-medium` 模型。
- `regen_artifacts_v2.py`：批量重生成 `doc/智巡作品效果图/` 下的架构图、技术路线图等 PNG，用于 PPT 与文档配图。
- `assets/`：原始素材（如 `bedroom.png` 等），供生成脚本引用。

> 演示视频与裁剪后的回放素材直接放在 `frontend/src/static/showcase/`，由 `pages/showcase/*.vue` 直接引用。

## 其它
仓库根目录脚本以「单文件单职责」为准，复杂场景请新建子目录。
