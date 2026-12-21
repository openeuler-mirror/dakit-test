# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
import time
from conftest import TelemetryEpollStat


class TestTelemetryFdCount0005(BaseTestCase):
    """
    description: 支持获取句柄个数多进程下获取tcp句柄个数检查
    test_case_name: 支持获取句柄个数多进程下获取tcp句柄个数检查
    test_case_number: telemetry_fd_count_0005
    version: 1.0
    author: TestMate
    preconditions:
        P1.多进程劫持场景
    steps:
        S1.服务端劫持运行redis进程1和进程2，有预期结果E1
        S2.查看tcp个数/knet/stack/fd_count,进程1pid tcp，有预期结果E2
        S3.客户端对进程2打流1000并发，打流时查看tcp个数/knet/stack/fd_count,进程1pid tcp，有预期结果E3
        S4.打流时查看tcp个数/knet/stack/fd_count,进程2pid tcp，有预期结果E4
        S5.等待客户端打完，查看tcp个数/knet/stack/fd_count,进程2pid tcp，有预期结果E5
        S6.客户端对进程2打流10000并发，打流时查看tcp个数/knet/stack/fd_count,进程2pid tcp，有预期结果E6
        S7.等待客户端打完，查看tcp个数/knet/stack/fd_count,进程2pid tcp，有预期结果E7
    results:
        E1.启动成功
        E2.个数为1
        E3.个数为1
        E4.个数为1001
        E5.个数为1
        E6.个数为10001
        E7.个数为1
    tags:
        - pistar
    status: enable
    modify_records:
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.多进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,2"
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["proto_stack"]["max_tcpcb"] = 12480
        self.knet_comm_conf["proto_stack"]["msl_time"] = 15
        self.knet_comm_conf["dpdk"]["tx_cache_size"] = 10240
        self.knet_comm_conf["dpdk"]["rx_cache_size"] = 10240
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("ulimit -HSn 535313")
        self.server_channel2.knet_send_cmd("ulimit -HSn 535313")
        self.client_channel.knet_send_cmd("ulimit -n 51026")
        self.taskset = f"{self.server_channel.int_info.numaMin}-{self.server_channel.int_info.numaMax}"

    def test_telemetry_fd_count_0005(self):
        self.info("S1.服务端劫持运行redis进程1和进程2，有预期结果E1")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, task_set=self.taskset, redis_port=self.redis_port)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.server_channel2.knet_start_redis_server(self.redis_ip, task_set=self.taskset, redis_port=self.redis_port + 1)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        pid1 = pids[0]
        pid2 = pids[1]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.查看tcp个数/knet/stack/fd_count,进程1pid tcp，有预期结果E2")
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid1, "tcp")

        self.info("E2.个数为1")
        self.assert_that(count).is_equal_to(1)

        self.info("S3.客户端对进程2打流1000并发，打流时查看tcp个数/knet/stack/fd_count,进程1pid tcp，有预期结果E3")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1000, n=5000000, redis_port=self.redis_port + 1)
        time.sleep(2)
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid1, "tcp")

        self.info("E3.个数为1")
        self.assert_that(count).is_equal_to(1)

        self.info("S4.打流时查看tcp个数/knet/stack/fd_count,进程2pid tcp，有预期结果E4")
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid2, "tcp")

        self.info("E4.个数为1001")
        self.assert_that(count).is_equal_to(1001)

        self.info("S5.等待客户端打完，查看tcp个数/knet/stack/fd_count,进程2pid tcp，有预期结果E5")
        self.client_channel.knet_channel_stop_process()
        time.sleep(3)
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid2, "tcp")

        self.info("E5.个数为1")
        self.assert_that(count).is_equal_to(1)

        self.info("S6.客户端对进程2打流10000并发，打流时查看tcp个数/knet/stack/fd_count,进程2pid tcp，有预期结果E6")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=10000, n=5000000, redis_port=self.redis_port + 1)
        time.sleep(12)
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid2, "tcp")

        self.info("E6.个数为10001")
        self.assert_that(count).is_equal_to(10001)

        self.info("S7.等待客户端打完，查看tcp个数/knet/stack/fd_count,进程2pid tcp，有预期结果E7")
        self.client_channel.knet_channel_stop_process()
        # 太多链接数需要一段时间才能全部清除
        time.sleep(31)
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid2, "tcp")

        self.info("E7.个数为1")
        self.assert_that(count).is_equal_to(1)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

