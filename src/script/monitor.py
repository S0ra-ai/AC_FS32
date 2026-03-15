'''
:brief 系统监控工具 [已弃用]
:description 使用 Streamlit 实时监控系统状态、事件、数据流等。
    已被内置的 MonitorAPI + Web 前端替代。
    新的监控界面: http://<host>:9090/

:author AC_FS32 Team
:date 2026/01/09
:version 2.0.0
:deprecated 请使用内置 MonitorAPI Web 界面替代
:history
    2.0.0 - 2026/01/09
        :brief 使用 WebSocket 实时连接主控获取数据
'''
import sys
import json
import time
import asyncio
import threading
from pathlib import Path
from datetime import datetime
from collections import defaultdict, deque

import streamlit as st
import pandas as pd

try:
    import websockets
    _WEBSOCKETS_AVAILABLE = True
except ImportError:
    _WEBSOCKETS_AVAILABLE = False
    st.error("websockets library not installed. Run: pip install websockets")
    st.stop()

# 页面配置
st.set_page_config(
    page_title="AC_FS32 System Monitor",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 初始化session state
if 'connected' not in st.session_state:
    st.session_state.connected = False
if 'last_data' not in st.session_state:
    st.session_state.last_data = None
if 'connection_error' not in st.session_state:
    st.session_state.connection_error = None
if 'connecting' not in st.session_state:
    st.session_state.connecting = False


class SystemMonitor:
    """系统监控器 - WebSocket 客户端"""
    
    def __init__(self, host: str = "127.0.0.1", port: int = 8765):
        self.host = host
        self.port = port
        self.uri = f"ws://{host}:{port}"
    
    async def fetch_data_once(self):
        """连接并获取一次数据"""
        try:
            async with websockets.connect(self.uri, open_timeout=2) as websocket:
                # 接收欢迎消息
                welcome = await asyncio.wait_for(websocket.recv(), timeout=1)
                
                # 接收一次数据
                message = await asyncio.wait_for(websocket.recv(), timeout=2)
                data = json.loads(message)
                
                return data
                
        except asyncio.TimeoutError:
            raise Exception("连接超时")
        except (ConnectionRefusedError, OSError):
            raise Exception("连接被拒绝，请确保主控正在运行")
        except Exception as e:
            raise Exception(f"连接失败: {str(e)}")
    
    def get_data(self):
        """同步获取数据"""
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                data = loop.run_until_complete(self.fetch_data_once())
                st.session_state.connected = True
                st.session_state.connection_error = None
                st.session_state.last_data = data
                return data
            finally:
                loop.close()
        except Exception as e:
            st.session_state.connected = False
            st.session_state.connection_error = str(e)
            return None
    
    def get_latest_data(self):
        """获取最新数据"""
        return st.session_state.last_data
    
    def is_connected(self):
        """检查是否已连接"""
        return st.session_state.connected
    
    def get_connection_error(self):
        """获取连接错误"""
        return st.session_state.connection_error


def main():
    # 标题
    st.title("🤖 AC_FS32 系统监控台")
    
    # 侧边栏
    with st.sidebar:
        st.header("⚙️ 控制面板")
        
        # 连接配置
        st.subheader("连接设置")
        host = st.text_input("主控地址", value="127.0.0.1")
        port = st.number_input("端口", value=8765, min_value=1, max_value=65535)
        
        monitor = SystemMonitor(host, port)
        
        # 连接状态
        st.subheader("连接状态")
        if monitor.is_connected():
            st.success("✅ 已连接")
            if st.session_state.last_data:
                update_time = datetime.fromtimestamp(st.session_state.last_data['timestamp'])
                st.caption(f"最后更新: {update_time.strftime('%H:%M:%S')}")
        else:
            st.error("❌ 未连接")
            if monitor.get_connection_error():
                st.warning(monitor.get_connection_error())
            st.info("请确保主控系统正在运行\n并在 config/system.json 中\n启用了监控服务器")
        
        # 重连按钮
        if st.button("🔄 重新连接"):
            st.session_state.connected = False
            st.session_state.last_data = None
            st.session_state.connecting = False
            st.rerun()
        
        st.divider()
        
        # 监控选项
        st.subheader("监控选项")
        auto_refresh = st.checkbox("自动刷新", value=True)
        refresh_interval = st.slider("刷新间隔 (秒)", 1, 10, 2)
    
    # 主内容区
    if not monitor.is_connected():
        # 简洁的连接提示
        st.info("📡 **系统未连接** - 请确保主控正在运行，然后点击左侧连接按钮")
        
        # 尝试自动连接
        if auto_refresh:
            with st.spinner("正在连接..."):
                data = monitor.get_data()
                if data:
                    st.rerun()
                else:
                    time.sleep(refresh_interval)
                    st.rerun()
        
        return
    
    # 已连接 - 获取最新数据
    with st.spinner("获取数据..."):
        data = monitor.get_data()
    
    if not data:
        st.warning("⚠️ 数据获取失败")
        error = monitor.get_connection_error()
        if error:
            st.error(error)
        if auto_refresh:
            time.sleep(refresh_interval)
            st.rerun()
        return
    
    st.caption(f"实时监控 | 更新: {datetime.fromtimestamp(data['timestamp']).strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 标签页
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "📊 概览", 
        "📡 事件监控",
        "🔔 实时事件流",
        "💾 数据缓冲", 
        "🌊 流通道", 
        "🔧 系统状态"
    ])
    
    with tab1:
        render_overview(data)
    
    with tab2:
        render_events(data)
    
    with tab3:
        render_event_stream(data)
    
    with tab4:
        render_databuffer(data)
    
    with tab5:
        render_streams(data)
    
    with tab6:
        render_states(data)
    
    # 自动刷新
    if auto_refresh:
        time.sleep(refresh_interval)
        st.rerun()


def render_overview(data):
    """渲染系统概览"""
    st.header("系统概览")
    
    # 系统指标
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        runtime = time.time() - (data['timestamp'] - 60)  # 估算运行时间
        hours = int(runtime // 3600)
        minutes = int((runtime % 3600) // 60)
        seconds = int(runtime % 60)
        st.metric(
            label="数据时间戳",
            value=f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        )
    
    with col2:
        event_count = len(data.get('event_history', []))
        st.metric(
            label="事件历史",
            value=event_count,
            delta=f"最近 {event_count} 条"
        )
    
    with col3:
        stream_count = len(data.get('streams', {}))
        st.metric(
            label="流通道",
            value=stream_count,
            delta="活跃"
        )
    
    with col4:
        databuffer_count = data.get('databuffer', {}).get('total_count', 0)
        st.metric(
            label="数据缓冲项",
            value=databuffer_count
        )
    
    st.divider()
    
    # 流通道快速状态
    st.subheader("🌊 流通道状态")
    
    streams = data.get('streams', {})
    if streams:
        stream_rows = []
        for name, stats in streams.items():
            stream_rows.append({
                "通道": name,
                "订阅者": stats.get('subscribers', 0),
                "缓冲占用": f"{stats.get('queue_size', 0)}/{stats.get('max_size', 0)}",
                "状态": "✅ 运行" if stats.get('running', False) else "❌ 停止"
            })
        
        df = pd.DataFrame(stream_rows)
        st.dataframe(df, width='stretch', hide_index=True)
    else:
        st.info("暂无流通道数据")
    
    st.divider()
    
    # 系统指标摘要
    st.subheader("📈 系统摘要")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        event_types = {}
        for evt in data.get('event_history', []):
            etype = evt.get('type', 'Unknown')
            event_types[etype] = event_types.get(etype, 0) + 1
        st.metric("事件类型数", len(event_types))
    
    with col2:
        subscribers = data.get('event_subscribers', {})
        total_handlers = sum(len(h) for h in subscribers.values())
        st.metric("事件处理器", total_handlers)
    
    with col3:
        states_count = len(data.get('states', {}))
        st.metric("状态键数", states_count)


def render_events(data):
    """渲染事件监控"""
    st.header("📡 事件监控")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("事件订阅关系")
        
        subscribers = data.get('event_subscribers', {})
        if subscribers:
            for event_type, handlers in subscribers.items():
                with st.expander(f"**{event_type}** ({len(handlers)} 订阅者)"):
                    for handler in handlers:
                        st.text(f"  • {handler}")
        else:
            st.info("暂无订阅者数据")
    
    with col2:
        st.subheader("事件统计")
        
        event_history = data.get('event_history', [])
        if event_history:
            # 统计事件类型分布
            event_types = {}
            for evt in event_history:
                etype = evt.get('type', 'Unknown')
                event_types[etype] = event_types.get(etype, 0) + 1
            
            # 创建柱状图数据
            chart_data = pd.DataFrame({
                '事件类型': list(event_types.keys()),
                '数量': list(event_types.values())
            })
            
            st.bar_chart(chart_data.set_index('事件类型'))
        else:
            st.info("暂无事件统计")


def render_event_stream(data):
    """渲染实时事件流页面"""
    st.header("🔔 实时事件流")
    
    event_history = data.get('event_history', [])
    
    if not event_history:
        st.info("⏳ 等待事件...")
        return
    
    # 筛选选项
    col1, col2 = st.columns([3, 1])
    
    with col1:
        event_types = set(evt.get('type', 'Unknown') for evt in event_history)
        selected_type = st.selectbox(
            "事件类型筛选", 
            ["全部"] + sorted(list(event_types)),
            key="event_type_filter"
        )
    
    with col2:
        show_count = st.number_input("显示条数", min_value=10, max_value=100, value=30, step=10)
    
    # 过滤事件
    filtered_events = event_history
    if selected_type != "全部":
        filtered_events = [evt for evt in event_history if evt.get('type') == selected_type]
    
    st.caption(f"共 {len(filtered_events)} 条事件")
    st.divider()
    
    # 事件列表（可选择）
    for i, evt in enumerate(reversed(filtered_events[-show_count:])):
        ts = datetime.fromtimestamp(evt['timestamp'])
        
        # 使用 expander 显示事件
        event_id_short = evt.get('event_id', 'unknown')[:8]
        header = f"[{ts.strftime('%H:%M:%S.%f')[:-3]}] **{evt.get('type', 'Unknown')}** (来源: {evt.get('source', 'unknown')})"
        
        with st.expander(header, expanded=False):
            st.json(evt, expanded=False)


def render_databuffer(data):
    """渲染数据缓冲"""
    st.header("💾 数据缓冲区")
    
    databuffer = data.get('databuffer', {})
    
    # 统计指标
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("总项数", databuffer.get('total_count', 0))
    
    with col2:
        items = databuffer.get('items', [])
        available = sum(1 for item in items if item.get('status') == 'available')
        st.metric("可用项", available)
    
    with col3:
        released = len(items) - available
        st.metric("已释放", released)
    
    st.divider()
    
    # 数据项列表和详情
    items = databuffer.get('items', [])
    if not items:
        st.info("数据缓冲区为空")
        return
    
    # 左右分栏：列表 | 详情
    col_list, col_detail = st.columns([2, 3])
    
    with col_list:
        st.subheader("数据项列表")
        
        # 创建可选择的数据项列表
        item_options = []
        item_map = {}  # ID -> item
        
        for item in items:
            item_id = item.get('id', '')
            metadata = item.get('metadata', {})
            source = metadata.get('source', 'unknown')
            status = item.get('status', 'unknown')
            
            # 格式: ID前12位 | 来源 | 状态
            display_str = f"{item_id[:12]} | {source} | {status}"
            item_options.append(display_str)
            item_map[item_id[:12]] = item
        
        selected_item_str = st.radio(
            "选择查看",
            item_options,
            key="selected_databuffer_item",
            label_visibility="collapsed"
        )
    
    with col_detail:
        st.subheader("数据详情")
        
        if selected_item_str:
            # 解析选中的项
            selected_id = selected_item_str.split(" | ")[0]
            
            # 查找完整的数据项
            selected_item = item_map.get(selected_id)
            
            if selected_item:
                # 基本信息
                st.markdown(f"**ID**: `{selected_item.get('id', '')}`")
                
                ts = datetime.fromtimestamp(selected_item.get('timestamp', 0))
                st.markdown(f"**创建时间**: {ts.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}")
                
                status = selected_item.get('status', 'unknown')
                status_icon = "✅" if status == 'available' else "❌"
                st.markdown(f"**状态**: {status_icon} {status}")
                
                st.divider()
                
                # 元数据
                metadata = selected_item.get('metadata', {})
                if metadata:
                    st.markdown("**元数据**:")
                    
                    # 提取常用字段
                    if 'source' in metadata:
                        st.text(f"📍 来源: {metadata['source']}")
                    if 'format' in metadata:
                        st.text(f"📄 格式: {metadata['format']}")
                    if 'size' in metadata:
                        st.text(f"📊 大小: {metadata['size']} bytes")
                    
                    # 显示完整JSON
                    with st.expander("📜 查看完整元数据"):
                        st.json(metadata, expanded=True)
                else:
                    st.info("无元数据")
                
                st.divider()
                
                # Payload（如果有）
                if selected_item.get('status') == 'available':
                    st.markdown("**数据内容 (Payload)**:")
                    st.info("📋 数据仍在缓冲区中（需要主控支持推送实际数据）")
                else:
                    st.warning("⚠️ 数据已释放，无法查看内容")
            else:
                st.warning("未找到选中的数据项")
        else:
            st.info("👈 从左侧列表选择数据项")


def render_streams(data):
    """渲染流通道"""
    st.header("🌊 流通道监控")
    
    streams = data.get('streams', {})
    
    if not streams:
        st.info("暂无流通道数据")
        return
    
    # 为每个通道创建卡片
    for name, stats in streams.items():
        with st.expander(f"**{name}**", expanded=True):
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("订阅者数", stats.get('subscribers', 0))
            
            with col2:
                queue_size = stats.get('queue_size', 0)
                max_size = stats.get('max_size', 0)
                usage_pct = (queue_size / max_size * 100) if max_size > 0 else 0
                st.metric("缓冲占用", f"{queue_size}/{max_size}", f"{usage_pct:.1f}%")
            
            with col3:
                st.metric("最大容量", stats.get('max_size', 0))
            
            with col4:
                running = stats.get('running', False)
                status = "✅ 运行中" if running else "❌ 已停止"
                st.metric("状态", status)
            
            # 缓冲区使用率进度条
            st.progress(usage_pct / 100 if max_size > 0 else 0)


def render_states(data):
    """渲染系统状态"""
    st.header("🔧 系统状态")
    
    states = data.get('states', {})
    
    if not states:
        st.info("暂无状态数据")
        return
    
    # 搜索功能
    search = st.text_input("🔍 搜索状态键", placeholder="输入关键词过滤...")
    
    # 分类显示
    core_states = {}
    hardware_states = {}
    module_states = {}
    other_states = {}
    
    for key, value in states.items():
        if search and search.lower() not in key.lower():
            continue
        
        if key.startswith('system.'):
            core_states[key] = value
        elif key.startswith('hal.'):
            hardware_states[key] = value
        elif '.' in key:
            module_states[key] = value
        else:
            other_states[key] = value
    
    # 核心状态
    if core_states:
        with st.expander("🔷 核心系统状态", expanded=True):
            for key, value in sorted(core_states.items()):
                col1, col2 = st.columns([1, 2])
                with col1:
                    st.text(key)
                with col2:
                    st.code(str(value))
    
    # 硬件状态
    if hardware_states:
        with st.expander("🔌 硬件状态"):
            for key, value in sorted(hardware_states.items()):
                col1, col2 = st.columns([1, 2])
                with col1:
                    st.text(key)
                with col2:
                    st.code(str(value))
    
    # 模块状态
    if module_states:
        with st.expander("📦 模块状态"):
            for key, value in sorted(module_states.items()):
                col1, col2 = st.columns([1, 2])
                with col1:
                    st.text(key)
                with col2:
                    st.code(str(value))
    
    # 其他状态
    if other_states:
        with st.expander("📄 其他状态"):
            for key, value in sorted(other_states.items()):
                col1, col2 = st.columns([1, 2])
                with col1:
                    st.text(key)
                with col2:
                    st.code(str(value))


if __name__ == "__main__":
    main()
