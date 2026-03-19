# PuppyFit 后端备份说明

备份时间: $(date '+%Y-%m-%d %H:%M:%S')
备份用户: $(whoami)
服务器: $(hostname)

## 备份内容
- 源代码文件
- 配置文件
- 数据库文件
- 静态文件
- 日志文件

## 目录结构
$(ls -la $BACKUP_DIR)

## 恢复方法
cp -r $BACKUP_DIR/* ~/
