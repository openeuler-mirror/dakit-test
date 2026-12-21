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


class TestTelemetryNetStat0002(BaseTestCase):
    """
    description: 支持获取所有连接信息单进程下tcp所有连接信息10000链接测试
    test_case_name: 支持获取所有连接信息单进程下tcp所有连接信息10000链接测试
    test_case_number: telemetry_net_stat_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.服务端劫持运行redis，有预期结果E1
        S2.客户端redis 10000并发打流，打流时输入命令/knet/stack/net_stat,pid 0 256获取所有连接信息，有预期结果E2
        S3.客户端redis 10000并发打流，打流时输入命令/knet/stack/net_stat,pid 100 100获取fd为100以上的链接信息，有预期结果E3
        S4.输入命令/knet/stack/net_stat,pid 9000 100获取fd为9000以上的链接信息，有预期结果E4
        S5.等待打流完毕，再次获取所有连接信息/knet/stack/net_stat,pid 0 256，有预期结果E5
    results:
        E1.启动成功
        E2.实际返回约80个以上连接信息
        E3.获取到的链接信息个数>=80，其中fd>=100
        E4.获取到的链接信息个数>=80，其中fd>=9000
        E5.获取到1个连接信息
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
        self.knet_comm_conf["dpdk"]["tx_cache_size"] = 14840
        self.knet_comm_conf["dpdk"]["rx_cache_size"] = 14840

        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("ulimit -HSn 535313")
        self.client_channel.knet_send_cmd("ulimit -n 51026")

    def test_telemetry_net_stat_0002(self):
        self.info("S1.服务端劫持运行redis，有预期结果E1")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        pid = pids[0]

        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.客户端redis 10000并发打流，打流时输入命令/knet/stack/net_stat,pid 0 256获取所有连接信息，有预期结果E2")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=10000, n=100000000, redis_port=self.redis_port)
        time.sleep(10)
        net_diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 0, 256)

        self.info("E2.实际返回约80个以上连接信息")
        self.assert_that(len(net_diction)).is_greater_than(79)

        self.info("S3.客户端redis 10000并发打流，打流时输入命令/knet/stack/net_stat,pid 100 100获取fd为100以上的链接信息，有预期结果E3")
        net_diction, net_list = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 100, 100)

        self.info("E3.获取到的链接信息个数>=80，其中fd>=100")
        self.assert_that(len(net_diction)).is_greater_than(79)
        for fd in net_list:
            self.assert_that(fd).is_greater_than(99)

        self.info("S4.输入命令/knet/stack/net_stat,pid 9000 100获取fd为9000以上的链接信息，有预期结果E4")
        net_diction, net_list = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 9000, 100)

        self.info("E4.获取到的链接信息个数>=80，其中fd>=9000")
        self.assert_that(len(net_diction)).is_greater_than(79)
        for fd in net_list:
            self.assert_that(fd).is_greater_than(8999)

        self.info("S5.等待打流完毕，再次获取所有连接信息/knet/stack/net_stat,pid 0 256，有预期结果E5")
        ret = self.client_channel.knet_channel_stop_process()
        # 需要等待一段时间tcp断开
        time.sleep(60)
        net_diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 0, 256)

        self.info("E5.获取到1个连接信息")
        self.assert_that(len(net_diction)).is_equal_to(1)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        time.sleep(5)
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

