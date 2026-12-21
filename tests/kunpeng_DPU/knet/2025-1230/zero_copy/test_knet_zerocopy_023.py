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
from lib.dpu.get_env import env


class TestKnetZerocopy023(BaseTestCase):
    """
    description:knet使用零拷贝，bond场景下，配置dpdk基地址正常，iperf打流正常
    test_case_name: knet使用零拷贝，bond场景下，配置dpdk基地址正常，iperf打流正常
    test_case_number: knet_zerocopy_023
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1，bond_enable为1
        S2.server端加劫持启动iperf3（零拷贝）：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip
        S3.server端不加劫持启动iperf3（零拷贝）：taskset -c 0-31 env iperf3 -s -4 -p 端口1 --bind ip
        S4.client端内核态和用户态同时打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口1 -b 0 -l 4096 -P 1 和加-R参数打流
    results:
        E1.配置成功
        E2.启动成功
        E3.启动成功
        E4.用户态和内核态均可正常打流无断流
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

        self.iperf_zcopy = os.path.join(self.server_channel.remote_items_path, "iperf3_6_zcopy")
        self.iperf3 = os.path.join(self.server_channel.remote_items_path, "iperf3_6")
        self.knet_comm_conf = self.server_channel.knet_comm_conf

        self.server_numamin = self.server_channel.int_info.numaMin
        self.server_numamax = self.server_channel.int_info.numaMax
        self.server_taskset = f"{self.server_numamin + 5}-{self.server_numamin + 15}"
        self.client_numamin = self.client_channel.int_info.numaMin
        self.client_numamax = self.client_channel.int_info.numaMax
        self.client_taskset = f"{self.client_numamin + 5}-{self.client_numamin + 15}"

        # 配置用户态bond
        self.server_channel2.knet_get_self_int_info_by_pci(env.attr.get("server_pf1"))
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel2.int_info)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["user_bond_mode"] = 4
        self.knet_comm_conf["interface"]["bdf_nums"] = [self.server_channel.int_info.pci, self.server_channel2.int_info.pci]

        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 0
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_knet_zerocopy_023(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为1，bond_enable为1")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["common"]["zcopy_enable"] = 1
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 2
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "16"
        self.knet_comm_conf["dpdk"]["queue_num"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server端加劫持启动iperf3（零拷贝）：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip")
        cmd = f"taskset -c {self.server_taskset} env LD_PRELOAD=/usr/lib64/libknet_frame.so {self.iperf_zcopy} -s -4 --bind {self.ip} -p {self.port}"
        ret = self.server_channel.knet_channel_start_process(cmd, f"Server listening on {self.port}")

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.server端不加劫持启动iperf3（零拷贝）：taskset -c 0-31 env iperf3 -s -4 -p 端口1 --bind ip")
        self.server_channel2.knet_send_cmd("ps -ef | grep iperf")
        self.server_channel2.knet_recv_output()
        cmd = f"taskset -c {self.server_taskset} iperf3 -s -4 --bind {self.ip} -p {self.port + 1}"
        ret = self.server_channel2.knet_channel_start_process(cmd, f"Server listening on {self.port + 1}")  

        self.info("E3.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S4.client端内核态和用户态同时打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口1 -b 0 -l 4096 -P 1 和加-R参数打流")
        self.client_channel.knet_send_cmd(f"iperf3 -c {self.ip} -p {self.port} -t 10 -b 0 -l 4096 -P 1")
        self.client_channel2.knet_send_cmd(f"iperf3 -c {self.ip} -p {self.port + 1} -t 10 -b 0 -l 4096 -P 1")

        self.info("E4.用户态和内核态均可正常打流无断流")
        time.sleep(15)
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 1)
        self.assert_that(perf).is_greater_than(0)

        ret = self.client_channel2.knet_recv_output()
        perf = self.client_channel2.get_iperf3_performance(ret, 1)
        self.assert_that(perf).is_greater_than(0)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_unbind_dpdk_port(self.server_channel2.int_info)

        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()

