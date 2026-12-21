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


class TestKnetMuti016(BaseTestCase):
    """
    description:使能多进程的正常场景，杀掉主进程，无法启动新的从进程，已有从进程流量不断
    test_case_name: 使能多进程的正常场景，杀掉主进程，无法启动新的从进程，已有从进程流量不断
    test_case_number: knet_muti_016
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 22.03 sp4 ，x86 22.03sp1   网卡：sp670/sp680 cpu：鲲鹏920，x86
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.配置文件修改mode为1 使能多进程
        S2.启动多进程主进程，以及从进程，客户端进行打流
        S3.杀掉主进程，查看从进程流量，并且启动一个新的从进程，查看结果
        S4.客户端打流结束后重新打流，查看结果
    results:
        E1.配置成功
        E2.打流正常
        E3.主进程正常被杀掉，从进程流量不变，无法启动新的从进程
        E4.打流失败
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.os:openEuler 22.03 sp4 ，x86 22.03sp1   网卡：sp670/sp680 cpu：鲲鹏920，x86")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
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

        self.log_path = self.server_channel.knet_log_path

        numa_min = self.server_channel.int_info.numaMin
        numa_max = self.server_channel.int_info.numaMax
        self.ser_task_set = f"{numa_min}-{numa_max}"

    def test_knet_muti_016(self):
        self.info("S1.配置文件修改mode为1 使能多进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动多进程主进程，以及从进程，客户端进行打流")
        # 启动两个服务端
        self.server_channel.knet_send_cmd("knet_mp_daemon")
        time.sleep(3)
        self.server_channel2.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port, task_set=self.ser_task_set, back=True)
        self.server_channel2.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port+1, task_set=self.ser_task_set, back=True)
        time.sleep(3)
        pids, _ = self.server_channel3.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(2)

        self.client_channel.knet_start_iperf3_benchmark(self.iperf3_ip, 
                                                        self.iperf3_port,
                                                        run_time=999,
                                                        pktlen=4096)
        self.client_channel2.knet_start_iperf3_benchmark(self.iperf3_ip, 
                                                         self.iperf3_port + 1,
                                                         run_time=999,
                                                         pktlen=4096)

        self.info("E2.打流正常")
        buff = self.client_channel.knet_recv_output(wait_time=5)
        perf1 = self.client_channel.get_iperf3_performance(buff, 1)
        self.assert_that(perf1).is_greater_than(0)
        buff = self.client_channel2.knet_recv_output(wait_time=5)
        perf2 = self.client_channel2.get_iperf3_performance(buff, 1)
        self.assert_that(perf2).is_greater_than(0)

        self.info("S3.杀掉主进程，查看从进程流量，并且启动一个新的从进程，查看结果")
        self.server_channel.knet_channel_stop_process()
        pids, _ = self.server_channel3.get_process_pid("knet_mp_daemon")

        self.info("E3.主进程正常被杀掉，从进程流量不变，无法启动新的从进程")
        self.assert_that(len(pids)).is_equal_to(0)
        buff = self.client_channel.knet_recv_output(wait_time=5)
        perf3 = self.client_channel.get_iperf3_performance(buff, 1)
        buff = self.client_channel2.knet_recv_output(wait_time=5)
        perf4 = self.client_channel2.get_iperf3_performance(buff, 1)

        # 杀掉主进程前后流量不变
        self.assert_that(perf3).is_greater_than(perf1 * 0.95)
        self.assert_that(perf4).is_greater_than(perf2 * 0.95)

        self.info("S4.客户端打流结束后重新打流，查看结果")
        self.client_channel.knet_channel_stop_process()
        self.client_channel2.knet_channel_stop_process()

        # 重新打流会卡主很久,这里用nc发送syn报文一样的
        self.client_channel.knet_send_cmd(f"nc -w 5 -zv {self.iperf3_ip} {self.iperf3_port}")
        self.client_channel2.knet_send_cmd(f"nc -w 5 -zv {self.iperf3_ip} {self.iperf3_port + 1}")

        self.info("E4.打流失败")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        self.assert_that(ret).contains("TIMEOUT")
        ret = self.client_channel2.knet_recv_output(wait_time=10)
        self.assert_that(ret).contains("TIMEOUT")

        # 无法启动新的进程
        self.server_channel3.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port+2)
        pids, _ = self.server_channel3.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(0)

        self.server_channel3.knet_send_cmd(f"tail -n 30 {self.log_path}")
        ret = self.server_channel3.knet_recv_output()
        if "K-NET rpc client socket failed to be connected" not in ret and \
            "K-NET rpc client socket get sockfd failed" not in ret:
            self.assert_that(0).is_equal_to(1)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill redis-server")
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
        self.server_channel3.knet_channel_close()
