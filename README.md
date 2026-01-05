# AC_FS32 - 智能机器人控制系统

基于事件驱动架构的模块化机器人控制系统。

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 运行系统

```bash
python src/main.py
```

## 项目结构

```
AC_FS32/
├── src/                    # 源代码
│   ├── core/              # 核心模块
│   │   ├── pub/          # 公共定义
│   │   │   ├── event/   # 公共事件
│   │   │   └── states/  # 公共状态键
│   │   ├── hal/          # 硬件抽象层
│   │   └── init/         # 初始化模块
│   ├── sub/              # 子模块
│   │   └── logger/      # 日志模块
│   ├── model/            # 模型模块
│   └── main.py           # 主程序入口
├── doc/                   # 文档
│   ├── dev/              # 开发文档
│   │   ├── SubmoduleDevelopment.md  # 子模块开发手册
│   │   └── CommentStyle.txt         # 代码注释规范
│   └── INDEX             # 文档索引
├── CHANGELOG             # 变更日志
├── LICENSE               # 开源协议
└── README.md             # 项目说明

```

## 文档

- **子模块开发**: [doc/dev/SubmoduleDevelopment.md](doc/dev/SubmoduleDevelopment.md) - 子模块开发手册
- **模型开发**: [doc/dev/ModelDevelopment.md](doc/dev/ModelDevelopment.md) - 模型模块开发指南
- **注释规范**: [doc/dev/CommentStyle.txt](doc/dev/CommentStyle.txt) - 代码注释规范
- **变更日志**: [CHANGELOG](CHANGELOG) - 版本历史和变更记录
- **文档索引**: [doc/INDEX](doc/INDEX) - 所有文档列表

## 核心特性

- **事件驱动架构**: 基于 EventBus 的松耦合设计
- **状态管理**: 集中式状态存储 StateStore
- **数据流**: StreamChannel 实现实时数据传输
- **模块化设计**: 子模块独立开发，易于扩展
- **硬件抽象**: 统一的硬件接口层

## 许可证

见 [LICENSE](LICENSE) 文件
