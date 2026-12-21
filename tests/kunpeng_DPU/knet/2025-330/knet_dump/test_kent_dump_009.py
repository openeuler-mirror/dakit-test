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
import re
from conftest import knet_dump_test


class TestKentDump009(BaseTestCase):
    """
    description:支持用户态协议栈抓包功能  vf场景多进程抓包
    test_case_name: 支持用户态协议栈抓包功能  vf场景多进程抓包
    test_case_number: kent_dump_009
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.host1作为server端，在vm1使用k-net加速启动redis主进程，及多个从进程
        S2.对每个从进程进行抓包，查看结果
        S3.host2作为client端，使用普通用户进行redis客户端连接多个redis从进程，进行redis打流，不同从进程包长不同
        S4.再次对每个从进程进行抓包（过滤项增加端口过滤-f），查看结果
    results:
        E1.vm1启动服务多进程成功，
        E2.抓包启动正常，因未打流暂无数据
        E3.多进程打流成功，数据正常
        E4.只能抓到过滤的端口
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境cpu为920型号，网卡为sp670/680")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格大于2u")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        # 虚机环境
        self.assert_that(self.server_channel.is_vm).is_equal_to(True)

        self.server_channel2 = KnetChannel(self.server)
        self.server_channel3 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        # 配置使能多进程,telmetry和tcp chksum
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["telemetry"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2

        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

    def test_kent_dump_009(self):
        self.info("S1.host1作为server端，在vm1使用k-net加速启动redis主进程，及多个从进程")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(5)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1)


        self.info("E1.vm1启动服务多进程成功，")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        self.info("S2.对每个从进程进行抓包，查看结果")
        file_name = self.server_channel3.knet_start_dumpcap(c=600)

        self.info("E2.抓包启动正常，因未打流暂无数据")
        ret = self.server_channel3.knet_recv_output(wait_time=5)
        match = re.search("Packets captured: (\d+)", ret)
        self.assert_that(match).is_not_none()
        match = int(match.group(1))
        # 可能会收到些杂包
        self.assert_that(match).is_less_than(20)

        self.info("S3.host2作为client端，使用普通用户进行redis客户端连接多个redis从进程，进行redis打流，不同从进程包长不同")
        # 同时对两个进程打流
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, t="set", c=1, n=100, d=100, r=1, threads=1, redis_port=self.redis_port)
        self.client_channel2.knet_start_redis_benchmark(self.redis_ip, t="set", c=1, n=100, d=200, r=1, threads=1, redis_port=(self.redis_port + 1))

        self.info("E3.多进程打流成功，数据正常")
        buff = self.client_channel.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_redis_performance(buff)
        self.assert_that(perf).is_greater_than(0)

        buff = self.client_channel2.knet_recv_output(wait_time=30)
        perf = self.client_channel2.get_redis_performance(buff)
        self.assert_that(perf).is_greater_than(0)

        # 获取抓包个数
        ret = self.server_channel3.knet_channel_stop_process()
        self.assert_that(ret).contains("Capture finished")
        pkts = knet_dump_test.get_tcpdump_total_pkt(self.server_channel3, file_name)
        # -n一共发送200个包,实际来回x2,加上一些杂包月450个左右
        self.assert_that(pkts).is_between(400, 500)

        self.info("S4.再次对每个从进程进行抓包（过滤项增加端口过滤-f），查看结果")
        file_name = self.server_channel3.knet_start_dumpcap(c=600, extra=f'-f "port {self.redis_port}"')
        # 同时对两个进程打流
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, t="set", c=1, n=100, d=100, r=1, threads=1, redis_port=self.redis_port)
        self.client_channel2.knet_start_redis_benchmark(self.redis_ip, t="set", c=1, n=100, d=200, r=1, threads=1, redis_port=(self.redis_port + 1))

        # 打流正常结束
        buff = self.client_channel.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_redis_performance(buff)
        self.assert_that(perf).is_greater_than(0)
        buff = self.client_channel2.knet_recv_output(wait_time=30)
        perf = self.client_channel2.get_redis_performance(buff)
        self.assert_that(perf).is_greater_than(0)

        self.info("E4.只能抓到过滤的端口")
        # 获取抓包个数
        ret = self.server_channel3.knet_channel_stop_process()
        self.assert_that(ret).contains("Capture finished")
        pkts = knet_dump_test.get_tcpdump_total_pkt(self.server_channel3, file_name)
        # 只会抓到过滤的端口号,约250个左右
        self.assert_that(pkts).is_between(200, 300)

        # 解析报文内容,没有redis_port + 1的端口报文
        self.server_channel3.knet_send_cmd(f"tcpdump -r {file_name} tcp -nn")
        ret = self.server_channel3.knet_recv_output(print=False)
        self.assert_that(ret).contains(f"{self.redis_ip}.{self.redis_port}")
        self.assert_that(ret).does_not_contain(f"{self.redis_ip}.{self.redis_port + 1}")

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.server_channel3.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
