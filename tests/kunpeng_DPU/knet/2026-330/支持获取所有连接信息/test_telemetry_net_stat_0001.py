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
from conftest import TelemetryNetStat


class TestTelemetryNetStat0001(BaseTestCase):
    """
    description: 支持获取所有连接信息单进程下tcp所有连接信息范围检查
    test_case_name: 支持获取所有连接信息单进程下tcp所有连接信息范围检查
    test_case_number: telemetry_net_stat_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.服务端劫持运行redis，有预期结果E1
        S2.客户端redis 10并发打流，打流时输入命令/knet/stack/net_stat,pid 0 256获取所有连接信息，有预期结果E2
        S3.等待打流完毕，再次获取所有连接信息，有预期结果E3
        S4.客户端redis 1000并发打流，打流时输入命令/knet/stack/net_stat,pid 1 1获取fd为1以上的链接信息，有预期结果E4
        S5.客户端redis 1000并发打流，打流时输入命令/knet/stack/net_stat,pid 100 100获取fd为100以上的100个链接信息，有预期结果E5
        S6.客户端redis 1000并发打流，打流时输入命令/knet/stack/net_stat,pid 8000 256获取fd为2000以上的链接信息，有预期结果E6
        S7.等待打流完毕，再次获取所有连接信息/knet/stack/net_stat,pid 0 256，有预期结果E7
    results:
        E1.启动成功
        E2.获取到10+1个连接信息
        E3.获取到1个连接信息
        E4.获取到的链接信息个数为1，其中fd>=1
        E5.获取到的链接信息个数为80以上，其中fd>=100
        E6.没获取到，返回空
        E7.获取到1个连接信息
    tags:
        - pistar
    status: enable
    modify_records:
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["proto_stack"]["max_tcpcb"] = 12480
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("ulimit -HSn 535313")
        self.client_channel.knet_send_cmd("ulimit -n 51026")

        numa_min = self.server_channel.int_info.numaMin
        numa_max = self.server_channel.int_info.numaMax
        self.server_task_set = f"{numa_min}-{numa_max}"

    def test_telemetry_net_stat_0001(self):
        self.info("S1.服务端劫持运行redis，有预期结果E1")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, task_set=self.server_task_set, redis_port=self.redis_port)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        pid = pids[0]

        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.客户端redis 10并发打流，打流时输入命令/knet/stack/net_stat,pid 0 255获取所有连接信息，有预期结果E2")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=10, n=5000000, redis_port=self.redis_port)
        diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 0, 256)

        self.info("E2.获取到10+1个连接信息")
        self.assert_that(len(diction)).is_equal_to(11)

        self.info("S3.等待打流完毕，再次获取所有连接信息，有预期结果E3")
        ret = self.client_channel.knet_recv_output(wait_time=60)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(0)
        diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 0, 255)

        self.info("E3.获取到1个连接信息")
        self.assert_that(len(diction)).is_equal_to(1)

        self.info("S4.客户端redis 1000并发打流，打流时输入命令/knet/stack/net_stat,pid 1 1获取fd为1以上的链接信息，有预期结果E4")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1000, n=5000000, redis_port=self.redis_port)
        diction, net_list = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 1, 1)

        self.info("E4.获取到的链接信息个数为1，其中fd>=1")
        self.assert_that(len(diction)).is_equal_to(1)
        self.assert_that(net_list[0]).is_greater_than(1)

        self.info("S5.客户端redis 1000并发打流，打流时输入命令/knet/stack/net_stat,pid 100 100获取fd为100以上的100个链接信息，有预期结果E5")
        diction, net_list = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 100, 100)

        self.info("E5.获取到的链接信息个数为80以上，其中fd>=100")
        self.assert_that(len(net_list)).is_greater_than(80)
        for fd in net_list:
            self.assert_that(fd).is_greater_than(99)

        self.info("S6.客户端redis 1000并发打流，打流时输入命令/knet/stack/net_stat,pid 8000 256获取fd为2000以上的链接信息，有预期结果E6")
        diction, net_list = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 8000, 256)

        self.info("E6.没获取到，返回空")
        self.assert_that(diction).is_empty()

        self.info("S7.等待打流完毕，再次获取所有连接信息/knet/stack/net_stat,pid 0 256，有预期结果E7")
        ret = self.client_channel.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(0)
        diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 0, 256)

        self.info("E7.获取到1个连接信息")
        self.assert_that(len(diction)).is_equal_to(1)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

