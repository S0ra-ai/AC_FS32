'''
:brief 前端 API 所需数据库 Schema 变更
:desc 包含新增表和现有表的扩展字段

:author AC_FS32
:date 2026/03/19
:version 1.0.0
'''

# ============================================================
# 新增表定义
# ============================================================

# 1. TelemetryRecord - 遥测记录表
# 存储设备的实时遥测数据（电池、温度、内存等）

CREATE TABLE telemetry_records (
    id VARCHAR(32) PRIMARY KEY,                          # 记录唯一标识
    device_id VARCHAR(32) NOT NULL,                      # 设备 ID（外键）
    metric_name VARCHAR(64) NOT NULL,                    # 指标名称（battery, cpu_temp, memory等）
    metric_value FLOAT NOT NULL,                         # 指标值
    unit VARCHAR(16),                                    # 单位（%, °C, MB等）
    recorded_at DATETIME NOT NULL,                       # 记录时间戳
    
    FOREIGN KEY (device_id) REFERENCES devices(id),
    INDEX idx_device_id (device_id),
    INDEX idx_device_metric_time (device_id, metric_name, recorded_at),
    INDEX idx_recorded_at (recorded_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 示例数据
-- INSERT INTO telemetry_records VALUES 
-- ('rec-001', 'robot-001', 'battery', 85.0, '%', '2024-03-19 10:00:00');


# 2. Notification - 通知表
# 存储系统通知、设备告警、任务提醒等

CREATE TABLE notifications (
    id VARCHAR(32) PRIMARY KEY,                          # 通知唯一标识
    user_id VARCHAR(32) NOT NULL,                        # 接收用户 ID
    category VARCHAR(32) NOT NULL,                       # 通知分类（system, device, task）
    title VARCHAR(255) NOT NULL,                         # 通知标题
    message TEXT,                                        # 通知详情内容
    is_read BOOLEAN DEFAULT FALSE,                       # 是否已读
    related_resource_type VARCHAR(32),                   # 相关资源类型（device, task, map等）
    related_resource_id VARCHAR(32),                     # 相关资源 ID
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,      # 创建时间
    
    FOREIGN KEY (user_id) REFERENCES users(id),
    INDEX idx_user_id (user_id),
    INDEX idx_user_unread (user_id, is_read),
    INDEX idx_category (category),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 示例数据
-- INSERT INTO notifications VALUES
-- ('notif-001', 'user-123', 'device', '设备离线', '机器人 robot-001 已离线', 0, 'device', 'robot-001', NOW());


# 3. DeviceShare - 设备共享记录表
# 记录设备所有者与授权用户的关系

CREATE TABLE device_shares (
    id VARCHAR(32) PRIMARY KEY,                          # 共享记录 ID
    device_id VARCHAR(32) NOT NULL,                      # 设备 ID
    owner_id VARCHAR(32) NOT NULL,                       # 设备所有者 ID
    target_user_id VARCHAR(32) NOT NULL,                 # 被授权用户 ID
    permission VARCHAR(32) NOT NULL,                     # 权限级别（viewer, operator, admin）
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,      # 共享创建时间
    valid_until DATETIME,                                # 共享失效时间（NULL 表示永久）
    
    FOREIGN KEY (device_id) REFERENCES devices(id),
    FOREIGN KEY (owner_id) REFERENCES users(id),
    FOREIGN KEY (target_user_id) REFERENCES users(id),
    UNIQUE KEY unique_share (device_id, target_user_id),
    INDEX idx_device_id (device_id),
    INDEX idx_target_user_id (target_user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 示例数据
-- INSERT INTO device_shares VALUES
-- ('share-001', 'robot-001', 'user-123', 'user-456', 'viewer', NOW(), '2024-12-31 23:59:59');


# 4. NoGoZone - 无人区标记表
# 存储地图上标记的禁区（多边形、圆形等）

CREATE TABLE nogo_zones (
    id VARCHAR(32) PRIMARY KEY,                          # 禁区 ID
    map_id VARCHAR(32) NOT NULL,                         # 地图 ID
    name VARCHAR(255),                                   # 禁区名称
    shape VARCHAR(32) NOT NULL,                          # 形状（polygon, circle）
    coordinates JSON NOT NULL,                           # 坐标数据（多边形顶点或圆心+半径）
    priority VARCHAR(32),                                # 优先级（high, medium, low）
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,      # 创建时间
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    FOREIGN KEY (map_id) REFERENCES maps(id),
    INDEX idx_map_id (map_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 示例数据
-- INSERT INTO nogo_zones VALUES
-- ('zone-001', 'map-001', '楼梯区域', 'polygon', 
--  JSON_OBJECT('points', JSON_ARRAY(
--    JSON_OBJECT('x', 10, 'y', 20),
--    JSON_OBJECT('x', 50, 'y', 20)
--  )), 'high', NOW(), NOW());


# 5. TaskTrace - 任务追踪表
# 记录任务执行过程中的所有事件和日志

CREATE TABLE task_traces (
    id VARCHAR(32) PRIMARY KEY,                          # 追踪记录 ID
    task_id VARCHAR(32) NOT NULL,                        # 任务 ID
    node_id VARCHAR(32),                                 # DAG 节点 ID（步骤/动作）
    event_type VARCHAR(64) NOT NULL,                     # 事件类型（task.started, step.completed等）
    level VARCHAR(16) NOT NULL,                          # 日志级别（debug, info, warning, error）
    message TEXT,                                        # 事件消息
    metadata JSON,                                       # 事件元数据（结果、耗时等）
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,      # 事件时间戳
    
    FOREIGN KEY (task_id) REFERENCES tasks(id),
    INDEX idx_task_id (task_id),
    INDEX idx_task_time (task_id, created_at),
    INDEX idx_level (level),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 示例数据
-- INSERT INTO task_traces VALUES
-- ('trace-001', 'task-001', 'step-1', 'step.completed', 'info', 
--  '步骤完成', JSON_OBJECT('duration_seconds', 300), NOW());


# ============================================================
# 现有表的字段扩展
# ============================================================

# 1. Device 表扩展 - 添加遥测相关字段

ALTER TABLE devices ADD COLUMN battery_percentage INT DEFAULT 100 AFTER is_online;
ALTER TABLE devices ADD COLUMN cpu_temperature FLOAT DEFAULT 0.0 AFTER battery_percentage;
ALTER TABLE devices ADD COLUMN last_heartbeat_time DATETIME AFTER cpu_temperature;

-- 新增索引以加速查询
CREATE INDEX idx_is_online ON devices(is_online);
CREATE INDEX idx_last_heartbeat_time ON devices(last_heartbeat_time);


# 2. Map 表扩展 - 添加建图质量相关字段

ALTER TABLE maps ADD COLUMN resolution FLOAT DEFAULT 0.05 AFTER created_at;
ALTER TABLE maps ADD COLUMN grid_quality_map JSON AFTER resolution;
ALTER TABLE maps ADD COLUMN estimated_error_mm INT AFTER grid_quality_map;

-- grid_quality_map 存储格式：
-- {
--   "high": 0.80,
--   "medium": 0.15,
--   "low": 0.05
-- }


# 3. User 表扩展 - 添加 2FA 相关字段

ALTER TABLE users ADD COLUMN totp_secret VARCHAR(32) AFTER is_active;
ALTER TABLE users ADD COLUMN totp_enabled BOOLEAN DEFAULT FALSE AFTER totp_secret;
ALTER TABLE users ADD COLUMN backup_codes JSON AFTER totp_enabled;

-- backup_codes 存储格式：["code1", "code2", ...]


# 4. Conversation 表扩展 - 添加主题和分组字段

ALTER TABLE conversation_messages ADD COLUMN conversation_id VARCHAR(32) AFTER id;

-- 创建 Conversation 表（如不存在）
CREATE TABLE IF NOT EXISTS conversations (
    id VARCHAR(32) PRIMARY KEY,
    user_id VARCHAR(32) NOT NULL,
    device_id VARCHAR(32),
    topic VARCHAR(255),
    message_count INT DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (device_id) REFERENCES devices(id),
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


# ============================================================
# 迁移步骤
# ============================================================

-- 步骤 1: 备份现有数据
-- BACKUP DATABASE ac_fs32;

-- 步骤 2: 执行现有表的字段扩展
-- 使用上述 ALTER TABLE 命令

-- 步骤 3: 创建新增表
-- 按顺序创建：telemetry_records, notifications, device_shares, nogo_zones, task_traces

-- 步骤 4: 测试数据迁移
-- INSERT 示例数据，验证各表正常工作

-- 步骤 5: 索引优化
-- 检查慢查询日志，添加必要的索引

-- 步骤 6: 权限配置
-- 确保应用用户有 SELECT/INSERT/UPDATE 权限

-- 步骤 7: 线上发布前测试
-- 在测试环境验证所有 API 端点正常运行


# ============================================================
# SQLAlchemy ORM 模型定义示例
# ============================================================

# 在 backend/database/models.py 中添加以下模型：

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, Boolean, JSON
from sqlalchemy.orm import relationship
from backend.database.session import Base


class TelemetryRecord(Base):
    '''遥测记录模型'''
    __tablename__ = "telemetry_records"
    
    id = Column(String(32), primary_key=True)
    device_id = Column(String(32), ForeignKey("devices.id"), nullable=False)
    metric_name = Column(String(64), nullable=False)
    metric_value = Column(Float, nullable=False)
    unit = Column(String(16))
    recorded_at = Column(DateTime, nullable=False)
    
    device = relationship("Device", back_populates="telemetry_records")


class Notification(Base):
    '''通知模型'''
    __tablename__ = "notifications"
    
    id = Column(String(32), primary_key=True)
    user_id = Column(String(32), ForeignKey("users.id"), nullable=False)
    category = Column(String(32), nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text)
    is_read = Column(Boolean, default=False)
    related_resource_type = Column(String(32))
    related_resource_id = Column(String(32))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
    user = relationship("User", back_populates="notifications")


class DeviceShare(Base):
    '''设备共享模型'''
    __tablename__ = "device_shares"
    
    id = Column(String(32), primary_key=True)
    device_id = Column(String(32), ForeignKey("devices.id"), nullable=False)
    owner_id = Column(String(32), ForeignKey("users.id"), nullable=False)
    target_user_id = Column(String(32), ForeignKey("users.id"), nullable=False)
    permission = Column(String(32), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    valid_until = Column(DateTime, nullable=True)
    
    device = relationship("Device", back_populates="shares")
    owner = relationship("User", foreign_keys=[owner_id])
    target_user = relationship("User", foreign_keys=[target_user_id])


class NoGoZone(Base):
    '''无人区模型'''
    __tablename__ = "nogo_zones"
    
    id = Column(String(32), primary_key=True)
    map_id = Column(String(32), ForeignKey("maps.id"), nullable=False)
    name = Column(String(255))
    shape = Column(String(32), nullable=False)
    coordinates = Column(JSON, nullable=False)
    priority = Column(String(32))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
    map = relationship("Map", back_populates="nogo_zones")


class TaskTrace(Base):
    '''任务追踪模型'''
    __tablename__ = "task_traces"
    
    id = Column(String(32), primary_key=True)
    task_id = Column(String(32), ForeignKey("tasks.id"), nullable=False)
    node_id = Column(String(32))
    event_type = Column(String(64), nullable=False)
    level = Column(String(16), nullable=False)
    message = Column(Text)
    metadata = Column(JSON)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
    task = relationship("Task", back_populates="traces")


# 更新现有模型关系

# 在 Device 模型中添加：
# telemetry_records = relationship("TelemetryRecord", back_populates="device")
# shares = relationship("DeviceShare", back_populates="device")

# 在 Map 模型中添加：
# nogo_zones = relationship("NoGoZone", back_populates="map")

# 在 Task 模型中添加：
# traces = relationship("TaskTrace", back_populates="task")

# 在 User 模型中添加：
# notifications = relationship("Notification", back_populates="user")


# ============================================================
# 迁移脚本 (使用 Alembic)
# ============================================================

# 执行以下命令生成迁移：
# alembic revision --autogenerate -m "Add frontend API tables"

# 然后编辑 alembic/versions/xxx_add_frontend_api_tables.py：

def upgrade():
    # 创建新表
    op.create_table(
        'telemetry_records',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('device_id', sa.String(32), sa.ForeignKey('devices.id')),
        sa.Column('metric_name', sa.String(64), nullable=False),
        sa.Column('metric_value', sa.Float, nullable=False),
        sa.Column('unit', sa.String(16)),
        sa.Column('recorded_at', sa.DateTime, nullable=False),
    )
    
    # 添加索引
    op.create_index('idx_device_metric_time', 'telemetry_records',
                    ['device_id', 'metric_name', 'recorded_at'])
    
    # 扩展现有表
    op.add_column('devices', sa.Column('battery_percentage', sa.Integer, server_default='100'))
    op.add_column('devices', sa.Column('cpu_temperature', sa.Float, server_default='0.0'))
    
    # ... 其他操作


def downgrade():
    # 回滚操作
    op.drop_table('telemetry_records')
    op.drop_column('devices', 'battery_percentage')
    op.drop_column('devices', 'cpu_temperature')
    # ... 其他操作

