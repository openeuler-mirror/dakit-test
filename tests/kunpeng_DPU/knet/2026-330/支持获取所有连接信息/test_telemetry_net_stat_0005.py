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


class TestTelemetryNetStat0005(BaseTestCase):
    """
    description: 支持获取所有连接信息多进程下tcp所有连接信息检查
    test_case_name: 支持获取所有连接信息多进程下tcp所有连接信息检查
    test_case_number: telemetry_net_stat_0005
    version: 1.0
    author: TestMate
    preconditions:
        P1.多进程劫持场景
    steps:
        S1.服务端劫持启动redis进程1和进程2，有预期结果E1
        S2.客户端redis 1000并发打流进程2，打流时输入命令/knet/stack/net_stat,进程2pid 100 100获取fd为100以上的链接信息，有预期结果E2
        S3.打流时输入命令/knet/stack/net_stat,进程2pid 0 256获取所有连接信息，有预期结果E3
        S4.打流时输入命令/knet/stack/net_stat,进程1pid 0 256获取所有连接信息，有预期结果E4
        S5.等待打流打完，获取进程2信息/knet/stack/net_stat,进程2pid 0 256，有预期结果E5
    results:
        E1.启动成功
        E2.获取到的链接信息个数>=80，其中fd>=100
        E3.获取到80个以上fd
        E4.获取到1个连接信息
        E5.获取到1个连接信息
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
        self.server_channel.knet_set_config(self.knet_comm_conf)
        self.taskset = f"{self.server_channel.int_info.numaMin}-{self.server_channel.int_info.numaMax}"


    def test_telemetry_net_stat_0005(self):
        self.info("S1.服务端劫持启动redis进程1和进程2，有预期结果E1")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, task_set=self.taskset, redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip, task_set=self.taskset, redis_port=self.redis_port + 1)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        pid1 = pids[0]
        pid2 = pids[1]

        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.客户端redis 1000并发打流进程2，打流时输入命令/knet/stack/net_stat,进程2pid 100 100获取fd为100以上的链接信息，有预期结果E2")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1000, n=5000000, redis_port=self.redis_port + 1)
        net_diction, net_list = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid2, 100, 100)

        self.info("E2.获取到的链接信息个数>=80，其中fd>=100")
        self.assert_that(len(net_diction)).is_greater_than(79)
        for fd in net_list:
            self.assert_that(fd).is_greater_than(99)

        self.info("S3.打流时输入命令/knet/stack/net_stat,进程2pid 0 256获取所有连接信息，有预期结果E3")
        net_diction, net_list = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid2, 0, 256)

        self.info("E3.获取到80个以上fd")
        self.assert_that(len(net_diction)).is_greater_than(79)
        for fd in net_list:
            self.assert_that(fd).is_greater_than(0)

        self.info("S4.打流时输入命令/knet/stack/net_stat,进程1pid 0 256获取所有连接信息，有预期结果E4")
        net_diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid1, 0, 256)

        self.info("E4.获取到1个连接信息")
        self.assert_that(len(net_diction)).is_equal_to(1)

        self.info("S5.等待打流打完，获取进程2信息/knet/stack/net_stat,进程2pid 0 256，有预期结果E5")
        ret = self.client_channel.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(0)
        net_diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid2, 0, 256)

        self.info("E5.获取到1个连接信息")
        self.assert_that(len(net_diction)).is_equal_to(1)


    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

