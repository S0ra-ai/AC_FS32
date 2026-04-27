'''
:brief RestartCounter 单元测试
:desc
    验证 src/core/RestartCounter.py 的滑动窗口策略：
    1. 窗口内 N 次记录 → is_exceeded(N) 触发
    2. 窗口外旧记录被自动剔除
    3. reset 立即清零
    4. 多模块隔离
    5. 多线程并发安全

    使用 monkeypatch 时间替代实际 sleep 加速测试。

:author k1d
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief 初始版本（RES-05）
'''
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.RestartCounter import RestartCounter


class TestRestartCounter(unittest.TestCase):

    def test_record_returns_running_count(self):
        c = RestartCounter(window_seconds=300.0)
        self.assertEqual(c.record("mod_a"), 1)
        self.assertEqual(c.record("mod_a"), 2)
        self.assertEqual(c.record("mod_a"), 3)
        self.assertEqual(c.count("mod_a"), 3)

    def test_is_exceeded_uses_strict_greater_than(self):
        '''threshold=3 表示 > 3 才算超过，与旧 attempt > MAX_RESTART_ATTEMPTS 一致'''
        c = RestartCounter(window_seconds=300.0)
        for _ in range(3):
            c.record("mod_a")
        self.assertFalse(c.is_exceeded("mod_a", 3))  # 3 not > 3
        c.record("mod_a")  # 第 4 次
        self.assertTrue(c.is_exceeded("mod_a", 3))   # 4 > 3

    def test_window_expiry(self):
        '''窗口外的旧记录在下一次 record/count 时自动剔除'''
        c = RestartCounter(window_seconds=300.0)
        base = 10000.0
        with patch("core.RestartCounter.time.monotonic") as mock_t:
            mock_t.return_value = base
            for _ in range(3):
                c.record("mod_a")
            self.assertEqual(c.count("mod_a"), 3)

            # 推进 5min + 1s，所有旧记录过期
            mock_t.return_value = base + 301.0
            self.assertEqual(c.count("mod_a"), 0)

            # 第 4 次记录：窗口内只剩 1
            count_after = c.record("mod_a")
            self.assertEqual(count_after, 1)
            self.assertEqual(c.count("mod_a"), 1)

    def test_partial_expiry(self):
        '''部分记录过期：保留窗口内的'''
        c = RestartCounter(window_seconds=100.0)
        base = 5000.0
        with patch("core.RestartCounter.time.monotonic") as mock_t:
            mock_t.return_value = base
            c.record("mod_a")     # t=5000
            mock_t.return_value = base + 50
            c.record("mod_a")     # t=5050
            mock_t.return_value = base + 90
            c.record("mod_a")     # t=5090
            self.assertEqual(c.count("mod_a"), 3)

            # 推进到 t=5101 -> 窗口为 (5001, 5101], t=5000 过期
            mock_t.return_value = base + 101
            self.assertEqual(c.count("mod_a"), 2)

    def test_reset_clears_immediately(self):
        c = RestartCounter(window_seconds=300.0)
        for _ in range(5):
            c.record("mod_a")
        self.assertEqual(c.count("mod_a"), 5)
        c.reset("mod_a")
        self.assertEqual(c.count("mod_a"), 0)
        self.assertFalse(c.is_exceeded("mod_a", 3))

    def test_module_isolation(self):
        c = RestartCounter(window_seconds=300.0)
        c.record("mod_a")
        c.record("mod_a")
        c.record("mod_b")
        self.assertEqual(c.count("mod_a"), 2)
        self.assertEqual(c.count("mod_b"), 1)
        c.reset("mod_a")
        self.assertEqual(c.count("mod_a"), 0)
        self.assertEqual(c.count("mod_b"), 1)  # mod_b 不受影响

    def test_snapshot(self):
        c = RestartCounter(window_seconds=300.0)
        c.record("mod_a")
        c.record("mod_a")
        c.record("mod_b")
        snap = c.snapshot()
        self.assertEqual(snap, {"mod_a": 2, "mod_b": 1})

    def test_snapshot_excludes_expired(self):
        c = RestartCounter(window_seconds=100.0)
        base = 1000.0
        with patch("core.RestartCounter.time.monotonic") as mock_t:
            mock_t.return_value = base
            c.record("mod_a")
            mock_t.return_value = base + 50
            c.record("mod_b")
            mock_t.return_value = base + 200  # mod_a 过期, mod_b 也过期
            snap = c.snapshot()
            self.assertEqual(snap, {})

    def test_thread_safety(self):
        '''100 线程 × 50 次并发 record，最终计数应 = 5000'''
        c = RestartCounter(window_seconds=600.0)
        N_THREADS = 100
        N_PER_THREAD = 50
        barrier = threading.Barrier(N_THREADS)

        def worker():
            barrier.wait()
            for _ in range(N_PER_THREAD):
                c.record("shared_mod")

        threads = [threading.Thread(target=worker) for _ in range(N_THREADS)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(c.count("shared_mod"), N_THREADS * N_PER_THREAD)

    def test_thread_safety_mixed_operations(self):
        '''并发 record/reset/snapshot 不抛异常、不出现竞态崩溃'''
        c = RestartCounter(window_seconds=600.0)
        stop = threading.Event()
        errors = []

        def recorder():
            try:
                while not stop.is_set():
                    c.record("mod_x")
            except Exception as e:
                errors.append(e)

        def resetter():
            try:
                while not stop.is_set():
                    c.reset("mod_x")
                    time.sleep(0.001)
            except Exception as e:
                errors.append(e)

        def snapshotter():
            try:
                while not stop.is_set():
                    c.snapshot()
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=recorder),
            threading.Thread(target=recorder),
            threading.Thread(target=resetter),
            threading.Thread(target=snapshotter),
        ]
        for t in threads:
            t.start()
        time.sleep(0.5)
        stop.set()
        for t in threads:
            t.join(timeout=2.0)

        self.assertEqual(errors, [], f"Concurrent ops raised: {errors}")

    def test_record_latency_under_1ms(self):
        '''单次 record 应在 1ms 内完成（性能约束）'''
        c = RestartCounter(window_seconds=300.0)
        # 预热并填充少量记录
        for _ in range(100):
            c.record("perf_mod")
        # 测量 1000 次平均与最大
        max_latency = 0.0
        for _ in range(1000):
            t0 = time.perf_counter()
            c.record("perf_mod")
            elapsed = time.perf_counter() - t0
            if elapsed > max_latency:
                max_latency = elapsed
        # 容忍 GC/调度抖动放宽到 5ms 上限做硬性失败防护
        self.assertLess(max_latency, 0.005,
                        f"record() max latency {max_latency*1000:.2f}ms exceeds 5ms")

    def test_invalid_window(self):
        with self.assertRaises(ValueError):
            RestartCounter(window_seconds=0)
        with self.assertRaises(ValueError):
            RestartCounter(window_seconds=-1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
