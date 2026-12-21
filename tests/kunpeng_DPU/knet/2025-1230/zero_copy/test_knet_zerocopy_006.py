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


class TestKnetZerocopy006(BaseTestCase):
    """
    description:knet使用零拷贝，开启流量分叉，用户态iperf正常启动，打流正常
    test_case_name: knet使用零拷贝，开启流量分叉，用户态iperf正常启动，打流正常
    test_case_number: knet_zerocopy_006
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1，kernel_fdir为1
        S2.server端加劫持启动iperf3（零拷贝功能）：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip
        S3.server端不加劫持启动iperf3（零拷贝功能）：iperf3 -s -4 -p 端口2 --bind ip
        S4.客户端iperf同时打流用户态和内核态iperf：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口 -b 0 -l 4096 -P 2 和加-R参数打流
    results:
        E1.配置成功
        E2.启动成功
        E3.启动成功
        E4.非零拷贝功能iperf用户态可正常打流，得出性能数据，比不开启零拷贝性能较低或相近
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

        self.ip = self.server_channel.int_info.ip
        self.port = 10001
        self.client_ip = self.client_channel.int_info.ip

        self.iperf3_zcopy = os.path.join(self.server_channel.remote_items_path, "iperf3_6_zcopy")
        self.iperf3 = os.path.join(self.server_channel.remote_items_path, "iperf3_6")

        self.knet_comm_conf = self.server_channel.knet_comm_conf

        self.server_numamin = self.server_channel.int_info.numaMin
        self.server_numamax = self.server_channel.int_info.numaMax
        self.server_taskset = f"{self.server_numamin + 5}-{self.server_numamin + 15}"
        self.client_numamin = self.client_channel.int_info.numaMin
        self.client_numamax = self.client_channel.int_info.numaMax
        self.client_taskset = f"{self.client_numamin + 5}-{self.client_numamin + 15}"

        # 解绑网口
        self.server_channel.knet_unbind_dpdk_port(self.server_channel.int_info)

        # 为不影响一些环境的虚机,需要手动使能流分叉,这里检测没使能直接退出
        ret = self.server_channel.check_env_bifur_enable()
        self.assert_that(ret).is_equal_to(True)

        self.server_channel.knet_set_temp_port(self.server_channel.int_info)

    def test_knet_zerocopy_006(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为1，kernel_fdir为1")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["common"]["zcopy_enable"] = 1
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "16"
        self.knet_comm_conf["dpdk"]["queue_num"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server端加劫持启动iperf3（零拷贝功能）：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip")
        cmd = f"taskset -c {self.server_taskset} env LD_PRELOAD=/usr/lib64/libknet_frame.so {self.iperf3_zcopy} -s -4 --bind {self.ip} -p {self.port}"
        ret = self.server_channel.knet_channel_start_process(cmd, F"Server listening on {self.port}")

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.server端不加劫持启动iperf3（零拷贝功能）：iperf3 -s -4 -p 端口2 --bind ip")
        cmd = f"taskset -c {self.server_taskset} /home/images/iperf/src/iperf3 -s -4 --bind {self.ip} -p {self.port + 1}"
        ret = self.server_channel2.knet_channel_start_process(cmd, f"Server listening on {self.port + 1}")

        self.info("E3.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S4.客户端iperf同时打流用户态和内核态iperf：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口 -b 0 -l 4096 -P 2 和加-R参数打流")
        self.iperf3_benchmark(reverse=False)
        ret = self.client_channel.knet_recv_output(wait_time=20)
        knet_perf = self.client_channel.get_iperf3_performance(ret, 1)
        self.assert_that(knet_perf).is_greater_than(0)

        ret = self.client_channel2.knet_recv_output(wait_time=20)
        os_perf = self.client_channel2.get_iperf3_performance(ret, 1)
        self.assert_that(os_perf).is_greater_than(0)

        self.iperf3_benchmark(reverse=True)
        ret = self.client_channel.knet_recv_output(wait_time=20)
        knet_perf_r = self.client_channel.get_iperf3_performance(ret, 1)
        self.assert_that(knet_perf_r).is_greater_than(0)

        ret = self.client_channel2.knet_recv_output(wait_time=20)
        os_perf_r = self.client_channel2.get_iperf3_performance(ret, 1)
        self.assert_that(os_perf_r).is_greater_than(0)

        self.info("E4.非零拷贝功能iperf用户态可正常打流，得出性能数据，比不开启零拷贝性能较低或相近")
        self.assert_that(knet_perf).is_greater_than(os_perf - 2)
        self.assert_that(knet_perf_r).is_greater_than(os_perf_r - 2)

    def iperf3_benchmark(self, reverse=False):
        if reverse:
            self.client_channel.knet_send_cmd(f"taskset -c {self.client_taskset} iperf3 -c {self.ip} -p {self.port} -t 10 -R -b 0 -l 4096 -P 1")
            self.client_channel2.knet_send_cmd(f"taskset -c {self.client_taskset} iperf3 -c {self.ip} -p {self.port + 1} -t 10 -R -b 0 -l 4096 -P 1")
        else:
            self.client_channel.knet_send_cmd(f"taskset -c {self.client_taskset} iperf3 -c {self.ip} -p {self.port} -t 10 -b 0 -l 4096 -P 1")
            self.client_channel2.knet_send_cmd(f"taskset -c {self.client_taskset} iperf3 -c {self.ip} -p {self.port + 1} -t 10 -b 0 -l 4096 -P 1")

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        # 绑定网口
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel2.knet_channel_close()

