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


class TestKnetZerocopy005(BaseTestCase):
    """
    description:knet使用零拷贝，多核场景，用户态iperf正常启动，打流正常
    test_case_name: knet使用零拷贝，多核场景，用户态iperf正常启动，打流正常
    test_case_number: knet_zerocopy_005
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为2，kernel_fdir为0
        S2.server端加劫持启动iperf3（零拷贝）：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip
        S3.客户端打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口 -b 0 -l 4096 -P 1 和加-R参数打流
        S4.中断iperf进程，server端加劫持启动iperf3（非零拷贝）：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip
        S5.客户端打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口 -b 0 -l 4096 -P 1 和加-R参数打流
    results:
        E1.配置成功
        E2.启动成功
        E3.使用零拷贝功能iperf用户态可正常打流，得出性能数据
        E4.启动成功
        E5.非零拷贝功能iperf用户态可正常打流，得出性能数据，比不开启零拷贝性能较低或相近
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
        self.client_channel = KnetChannel(self.client)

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

    def test_knet_zerocopy_005(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为1")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["common"]["zcopy_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "16-17"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server端启动iperf3（零拷贝）：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip")
        cmd = f"taskset -c {self.server_taskset} env LD_PRELOAD=/usr/lib64/libknet_frame.so {self.iperf_zcopy} -s -4 --bind {self.ip} -p {self.port}"
        ret = self.server_channel.knet_channel_start_process(cmd, f"Server listening on {self.port}")

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.客户端打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口 -b 0 -l 4096 -P 1 和加-R参数打流")
        self.client_channel.knet_send_cmd("ip a")
        self.client_channel.knet_recv_output()
        perf1 = self.iperf3_benchmark(reverse=False)
        perf1_r = self.iperf3_benchmark(reverse=True)

        self.info("E3.使用零拷贝功能iperf用户态可正常打流，得出性能数据")
        self.assert_that(perf1).is_greater_than(0)
        self.assert_that(perf1_r).is_greater_than(0)

        self.info("S4.中断iperf进程，server端启动iperf3（非零拷贝）：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip")
        self.server_channel.knet_channel_stop_process()
        time.sleep(3)
        self.knet_comm_conf["common"]["zcopy_enable"] = 0
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        cmd = f"taskset -c {self.server_taskset} env LD_PRELOAD=/usr/lib64/libknet_frame.so {self.iperf3} -s -4 --bind {self.ip} -p {self.port}"
        ret = self.server_channel.knet_channel_start_process(cmd, f"Server listening on {self.port}")

        self.info("E4.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S5.客户端打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口 -b 0 -l 4096 -P 1 和加-R参数打流")
        perf2 = self.iperf3_benchmark(reverse=False)
        perf2_r = self.iperf3_benchmark(reverse=True)

        self.info("E5.非零拷贝功能iperf用户态可正常打流，得出性能数据，比不开启零拷贝性能较低或相近")
        self.assert_that(perf1).is_greater_than(perf2 * 0.9)
        self.assert_that(perf1_r).is_greater_than(perf2_r * 0.9)

    def iperf3_benchmark(self, reverse=False):
        if reverse:
            self.client_channel.knet_send_cmd(f"taskset -c {self.client_taskset} iperf3 -c {self.ip} -p {self.port} -R -b 0 -l 4096 -P 1")
        else:
            self.client_channel.knet_send_cmd(f"taskset -c {self.client_taskset} iperf3 -c {self.ip} -p {self.port} -b 0 -l 4096 -P 1")
        ret = self.client_channel.knet_recv_output(wait_time=20)
        perf = self.client_channel.get_iperf3_performance(ret, 1)
        self.assert_that(perf).is_greater_than(0)
        return perf

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.knet_comm_conf["common"]["zcopy_enable"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

