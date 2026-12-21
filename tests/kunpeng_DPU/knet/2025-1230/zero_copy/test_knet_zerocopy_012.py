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
import os


class TestKnetZerocopy012(BaseTestCase):
    """
    description:knet使用零拷贝，内核态和用户态启动iperf3，打流正常中断正常
    test_case_name: knet使用零拷贝，内核态和用户态启动iperf3，打流正常中断正常
    test_case_number: knet_zerocopy_012
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1，bifur_enable为2
        S2.server端加劫持启动iperf3（零拷贝）：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip
        S3.server端不加劫持启动iperf3（零拷贝）：taskset -c 0-31 env iperf3 -s -4 -p 端口1 --bind ip
        S4.client端内核态和用户态同时打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口1 -b 0 -l 4096 -P 1 和加-R参数打流
        S5.中断内核态iperf服务端进程，只保留用户态进程
        S6.再次启动内核态进程，打流
        S7.中断用户态iperf服务端进程，只保留内核态进程
    results:
        E1.配置成功
        E2.启动成功
        E3.启动成功
        E4.用户态和内核态均可正常打流无断流
        E5.内核态iperf进程断开，打流断开，用户态进程打流正常
        E6.内核态进程和用户态进程正常打流无断流
        E7.用户态iperf进程断开，打流断开，内核态进程不断开，打流流量为0
        E8.内核态流量正常拉起
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 17
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)
        self.client_channel3 = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001
        self.client_ip = self.client_channel.int_info.ip

        self.iperf_zcopy = os.path.join(self.server_channel.remote_items_path, "iperf3_6_zcopy")
        self.iperf3 = os.path.join(self.server_channel.remote_items_path, "iperf3_6")
        self.knet_comm_conf = self.server_channel.knet_comm_conf

        self.server_numamin = self.server_channel.int_info.numaMin
        self.server_numamax = self.server_channel.int_info.numaMax
        self.server_taskset = f"{self.server_numamin + 5}-{self.server_numamin + 15}"
        self.client_numamin = self.client_channel.int_info.numaMin
        self.client_numamax = self.client_channel.int_info.numaMax
        self.client_taskset = f"{self.client_numamin + 5}-{self.client_numamin + 15}"

    def test_knet_zerocopy_012(self):
        self.info("P1.配置knet为单进程，mode为0，worker_num为1，bifur_enable为2")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["common"]["zcopy_enable"] = 1
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 2

        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "16"
        self.knet_comm_conf["dpdk"]["queue_num"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S1.server端加劫持启动iperf3（零拷贝）：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip")
        cmd = f"taskset -c {self.server_taskset} env LD_PRELOAD=/usr/lib64/libknet_frame.so {self.iperf_zcopy} -s -4 --bind {self.ip} -p {self.port}"
        ret = self.server_channel.knet_channel_start_process(cmd, f"Server listening on {self.port}")  

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.server端不加劫持启动iperf3（零拷贝）：taskset -c 0-31 env iperf3 -s -4 -p 端口1 --bind ip")
        cmd = f"taskset -c {self.server_taskset} iperf3 -s -4 --bind {self.ip} -p {self.port + 1}"
        ret = self.server_channel2.knet_channel_start_process(cmd, f"Server listening on {self.port + 1}")  

        self.info("E3.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.client端内核态和用户态同时打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口1 -b 0 -l 4096 -P 1 和加-R参数打流")
        self.client_channel.knet_send_cmd(f"iperf3 -c {self.ip} -p {self.port} -t 60 -b 0 -l 4096 -P 1")
        self.client_channel2.knet_send_cmd(f"iperf3 -c {self.ip} -p {self.port + 1} -t 60 -b 0 -l 4096 -P 1")

        self.info("E4.用户态和内核态均可正常打流无断流")
        time.sleep(2)
        pids, _ = self.client_channel3.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(2)

        self.info("S4.中断内核态iperf服务端进程，只保留用户态进程")
        self.server_channel2.knet_channel_stop_process()

        self.info("E5.内核态iperf进程断开，打流断开，用户态进程打流正常")
        time.sleep(2)
        pids, _ = self.client_channel3.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(1)

        self.info("S5.再次启动内核态进程，打流")
        cmd = f"taskset -c {self.server_taskset} iperf3 -s -4 --bind {self.ip} -p {self.port + 1}"
        ret = self.server_channel2.knet_channel_start_process(cmd, f"Server listening on {self.port + 1}")
        self.assert_that(ret).is_not_equal_to("")
        self.client_channel2.knet_send_cmd(f"iperf3 -c {self.ip} -p {self.port + 1} -t 60 -b 0 -l 4096 -P 1")

        self.info("E6.内核态进程和用户态进程正常打流无断流")
        time.sleep(2)
        pids, _ = self.client_channel3.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(2)

        self.info("S6.中断用户态iperf服务端进程，只保留内核态进程")
        self.server_channel.knet_channel_stop_process()

        self.info("E7.用户态iperf进程断开，打流断开，内核态进程不断开，打流流量为0")
        time.sleep(2)
        pids, _ = self.client_channel3.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(1)
        self.client_channel2.knet_recv_output(wait_time=3)
        ret = self.client_channel2.knet_recv_output(wait_time=5)
        perf = self.client_channel2.get_iperf3_performance(ret, 1)
        self.assert_that(perf).is_equal_to(0)

        self.info("S7.继续启动用户态服务端")
        cmd = f"taskset -c {self.server_taskset} env LD_PRELOAD=/usr/lib64/libknet_frame.so {self.iperf_zcopy} -s -4 --bind {self.ip} -p {self.port}"
        ret = self.server_channel.knet_channel_start_process(cmd, f"Server listening on {self.port}")
        self.assert_that(ret).is_not_equal_to("")  
        self.client_channel.knet_send_cmd(f"iperf3 -c {self.ip} -p {self.port} -t 60 -b 0 -l 4096 -P 1")

        self.info("E8.内核态流量正常拉起")
        time.sleep(2)
        pids, _ = self.client_channel3.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(2)
        self.client_channel2.knet_recv_output(wait_time=3)
        ret = self.client_channel2.knet_recv_output(wait_time=5)
        perf = self.client_channel2.get_iperf3_performance(ret, 1)
        self.assert_that(perf).is_greater_than(0)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
        self.client_channel3.knet_channel_close()
