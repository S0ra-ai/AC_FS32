#!/bin/bash

echo "========================================="
echo "🎥 视频管理API测试"
echo "========================================="

# 获取教师token
TEACHER_TOKEN=$(curl -s -X POST "http://localhost:8000/api/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"username":"teacher_zhang","password":"123456","type":"teacher"}' | grep -o '"token":"[^"]*"' | cut -d'"' -f4)

echo "教师Token: ${TEACHER_TOKEN:0:20}..."

# 测试上传视频（需要有一个测试视频文件）
# 先创建一个测试视频文件（如果没有）
if [ ! -f "test_video.mp4" ]; then
    echo "创建测试视频文件..."
    ffmpeg -f lavfi -i testsrc=duration=5:size=1280x720 -f mp4 test_video.mp4 -y 2>/dev/null
fi

# 上传视频
echo -e "\n📤 上传视频..."
curl -X POST "http://localhost:8000/api/video/upload" \
  -H "Authorization: Bearer $TEACHER_TOKEN" \
  -F "file=@test_video.mp4" \
  -F "task_id=task_123456" \
  -F "student_id=123456" \
  -F "exercise_type=仰卧起坐" \
  -F "exercise_count=30" | python3 -m json.tool

# 获取视频列表
echo -e "\n📋 获取视频列表..."
curl -X GET "http://localhost:8000/api/video/list?page=1&limit=10" \
  -H "Authorization: Bearer $TEACHER_TOKEN" | python3 -m json.tool

# 获取视频统计
echo -e "\n📊 获取视频统计..."
curl -X GET "http://localhost:8000/api/video/stats/overview" \
  -H "Authorization: Bearer $TEACHER_TOKEN" | python3 -m json.tool

echo -e "\n✅ 测试完成！"
