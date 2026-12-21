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


class TestKnetMuti015(BaseTestCase):
    """
    description:使能多进程的正常场景，客户端连接已关闭的从进程失败
    test_case_name: 使能多进程的正常场景，客户端连接已关闭的从进程失败
    test_case_number: knet_muti_015
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 22.03 sp4  网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.配置文件修改mod为1 使能多进程
        S2.启动主进程已经2个从进程，客户端对两个从进程进行连接打流
        S3.关闭1个从进程，查看其连接的客户端
        S4.查看未被杀掉的从进程，有预期结果E4
    results:
        E1.多进程使能成功
        E2.打流成功，2个从进程，流量正常
        E3.被关闭的进程客户端和服务端无法连接
        E4.未被杀的进程可以正常进行客户端的连接
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.os:openEuler 22.03 sp4  网卡：sp670/sp680 cpu：鲲鹏920")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格大于2u")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.server_channel3 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.iperf3_ip = self.server_channel.int_info.ip
        self.iperf3_port = self.server_channel.redis_port

    def test_knet_muti_015(self):
        self.info("S1.配置文件修改mod为1 使能多进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.多进程使能成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动主进程已经2个从进程，客户端对两个从进程进行连接打流")
        # 启动两个服务端
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port)
        self.server_channel2.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port+1)
        time.sleep(3)
        pids, _ = self.server_channel3.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(2)

        self.client_channel.knet_start_iperf3_benchmark(self.iperf3_ip, 
                                                        self.iperf3_port,
                                                        run_time=3,
                                                        pktlen=64)
        self.client_channel2.knet_start_iperf3_benchmark(self.iperf3_ip, 
                                                         self.iperf3_port + 1,
                                                         run_time=3,
                                                         pktlen=64)

        self.info("E2.打流成功，2个从进程，流量正常")
        buff = self.client_channel.knet_recv_output(wait_time=20)
        perf1 = self.client_channel.get_iperf3_performance(buff, 1)
        self.assert_that(perf1).is_greater_than(0)
        buff = self.client_channel2.knet_recv_output(wait_time=20)
        perf1 = self.client_channel2.get_iperf3_performance(buff, 1)
        self.assert_that(perf1).is_greater_than(0)

        self.info("S3.关闭1个从进程，查看其连接的客户端")
        self.server_channel2.knet_channel_stop_process()
        time.sleep(3)
        pids, _ = self.server_channel3.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(1)

        self.info("E3.被关闭的进程客户端和服务端无法连接")
        # iperf超时时间太久,使用nc测试端口是否能打通
        self.client_channel2.knet_send_cmd(f"nc -w 5 -zv {self.iperf3_ip} {self.iperf3_port + 1}")
        ret = self.client_channel2.knet_recv_output(wait_time=10)
        if "TIMEOUT" not in ret and "Connection refused" not in ret:
            self.client_channel.knet_print_failed(ret)
            self.assert_that(0).is_equal_to(1)

        self.info("S4.查看未被杀掉的从进程，有预期结果E4")
        self.client_channel.knet_start_iperf3_benchmark(self.iperf3_ip, 
                                                        self.iperf3_port,
                                                        run_time=3,
                                                        pktlen=64)

        self.info("E4.未被杀的进程可以正常进行客户端的连接")
        buff = self.client_channel.knet_recv_output(wait_time=20)
        perf1 = self.client_channel.get_iperf3_performance(buff, 1)
        self.assert_that(perf1).is_greater_than(0)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill redis-server")
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
        self.server_channel3.knet_channel_close()
