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


class TestKnetZerocopy014(BaseTestCase):
    """
    description:knet使用零拷贝，非法sge_num配置，启动用户态iperf，启动失败
    test_case_name: knet使用零拷贝，非法sge_num配置，启动用户态iperf，启动失败
    test_case_number: knet_zerocopy_014
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1，sge_size为8191/8192.1/空/-1
        S2.server端加劫持启动iperf3（零拷贝）：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip 和加-R参数打流
    results:
        E1.配置成功
        E2.启动失败，日志有对应错误提示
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

    def test_knet_zerocopy_014(self):
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["common"]["zcopy_enable"] = 1
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 0
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "16"
        self.knet_comm_conf["dpdk"]["queue_num"] = 1

        self.info("S1.配置knet为单进程，mode为0，worker_num为1，sge_size为8191/8192.1/空/-1")
        for err_value in [8191, 8192.1, None, -1]:
            self.knet_comm_conf["proto_stack"]["zcopy_sge_num"] = err_value
            ret = self.server_channel.knet_set_config(self.knet_comm_conf)

            self.info("E1.配置成功")
            self.assert_that(ret).is_equal_to(0)

            self.info("S2.server端加劫持启动iperf3（零拷贝）：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip 和加-R参数打流")
            cmd = f"taskset -c {self.server_taskset} env LD_PRELOAD=/usr/lib64/libknet_frame.so {self.iperf_zcopy} -s -4 --bind {self.ip} -p {self.port}"
            ret = self.server_channel.knet_channel_start_process(cmd, f"Server listening on {self.port}")

            self.info("E2.启动失败，日志有对应错误提示")
            self.assert_that(ret).is_equal_to("")
            log = self.server_channel.knet_get_log_info()
            self.assert_that(log).contains("cJSON get value proto_stack:zcopy_sge_num failed")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
