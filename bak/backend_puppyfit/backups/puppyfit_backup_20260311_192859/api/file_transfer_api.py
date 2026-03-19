"""
文件传输API - 管理文件传输任务
"""
from fastapi import APIRouter, Depends, Query
from typing import Optional
import logging

from utils.auth import get_current_admin
from utils.response import success, not_found, server_error
from service.file_transfer_service import file_transfer_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/file", tags=["文件传输"])

@router.get("/transfers")
async def get_transfers(
    status: Optional[str] = Query(None, description="pending/downloading/completed/failed"),
    limit: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(get_current_admin)
):
    """获取文件传输任务列表"""
    try:
        transfers = file_transfer_service.get_transfers_by_status(status, limit)
        return success(data={
            "total": len(transfers),
            "transfers": transfers
        })
    except Exception as e:
        logger.error(f"获取传输任务失败: {e}")
        return server_error(message=str(e))

@router.get("/transfers/{transfer_id}")
async def get_transfer(
    transfer_id: str,
    current_user: dict = Depends(get_current_admin)
):
    """获取传输任务详情"""
    try:
        transfer = file_transfer_service.get_transfer_status(transfer_id)
        if not transfer:
            return not_found(message="传输任务不存在")
        return success(data=transfer)
    except Exception as e:
        logger.error(f"获取传输任务失败: {e}")
        return server_error(message=str(e))

@router.post("/transfers/{transfer_id}/retry")
async def retry_transfer(
    transfer_id: str,
    current_user: dict = Depends(get_current_admin)
):
    """重试失败的传输任务"""
    try:
        # 获取任务信息
        transfer = file_transfer_service.get_transfer_status(transfer_id)
        if not transfer:
            return not_found(message="传输任务不存在")
        
        if transfer['status'] != 'failed':
            return success(message="只有失败的任务可以重试")
        
        # 重新添加任务
        file_transfer_service.add_transfer_task(
            task_id=transfer['task_id'],
            device_id=transfer['device_id'],
            file_name=transfer['file_name'],
            file_size=transfer['file_size'],
            checksum=transfer['checksum'],
            remote_path=transfer['remote_path']
        )
        
        return success(message="已加入重试队列")
    except Exception as e:
        logger.error(f"重试失败: {e}")
        return server_error(message=str(e))

@router.get("/stats")
async def get_transfer_stats(
    current_user: dict = Depends(get_current_admin)
):
    """获取文件传输统计"""
    try:
        stats = file_transfer_service.get_stats()
        return success(data=stats)
    except Exception as e:
        logger.error(f"获取统计失败: {e}")
        return server_error(message=str(e))
