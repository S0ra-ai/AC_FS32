## README

#### 前言

##### 准备工作

首先需要在仓库中启用 `Git Flow` 

然后这个时候切换到 `develop` 分支

根据你需要开发的功能，起一个名字 `xxx` (需要是英文，使用 **下划线** 分割单词)

然后在 `Git Flow` 中以 `develop` 为基开启一个 `feature` / `xxx` 

这个时候你的所有活动应当在你的分支中进行



##### 功能完成

当你的功能完成了或者是出了一版 demo，准备合并至 `develop` 之前，告知 **zzc**，他会合并



#### 子模块规范

这里以模块 `logger` 举例



##### 模块配置

###### 配置文件

应当导入 `src/config.py` 中获取 `config` 路径和 `model` 路径，然后在其中存放你需要的配置文件

对于名字命名的规范应当是 `logger_xxx.xxx`

如果你的配置是需要写在主配置逻辑内的，和 **zzc** 商量一下



###### 模型文件

对于外部模型，需要下载到本地的模型，你需要在 `src/model` 下新建一个文件夹 `model_xxx` 

然后在 `src/model/model_xxx/__init__.py` 中实现一个 `class ModelLoader` 

这个类应当具备以下接口

```python
class ModelLoader:
    '''
    :brief Whisper 模型加载与管理器
    '''

    _SUPPORTED_SIZES = [
        "tiny",
        "base",
        "small",
        "medium",
        "large",
        "large-v2",
        "large-v3",
    ]

    def __init__(self):
        self.model_dir = Path(__file__).resolve().parent

        logger.debug(f"Whisper model dir: {self.model_dir}")

    def get_allSize(self) -> List[str]:
        '''
        :brief 获取所有支持的模型尺寸
        '''
        return self._SUPPORTED_SIZES.copy()

    def verify(
        self, size: Optional[str] = None, load: bool = False
    ) -> Tuple[str, bool]:
        '''
        :brief 验证模型文件完整性

        :return
            (size, is_valid)
        '''
        sizes = self._resolve_sizes(size)

        results = []
        for s in sizes:
            ok = self._verify_single(s, load)
            results.append((s, ok))

        # 如果只验证一个，直接返回
        return results[0] if len(results) == 1 else ("all", all(r[1] for r in results))

    def install(self, size: Optional[str] = None) -> Tuple[str, bool]:
        '''
        :brief 下载 / 安装 Whisper 模型
        '''
        sizes = self._resolve_sizes(size)

        success = True
        for s in sizes:
            ok = self._install_single(s)
            success &= ok

        return (size or "all", success)
```





##### 模块本身

在 `src/sub/` 下新建一个符合你分支名称的文件夹(注意这里的命名是小写开头的驼峰)

这个是你的功能源码存放的位置

> 一个模块具备的功能尽可能是原子性的，尤其是多个模块会共用一个功能的情况



也就是模块 `logger` 在项目中的路径为 `src/sub/logger/*`

你的模块需要对外编写一个接口类，建议是功能同名的大写驼峰法



然后你的接口类可以定义在 `src/sub/logger/__init__.py` 中

