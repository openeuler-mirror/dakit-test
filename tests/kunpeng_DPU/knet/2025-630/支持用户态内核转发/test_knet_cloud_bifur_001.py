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


class TestKnetCloudBifur001(BaseTestCase):
    """
    description:knet单核场景，iperf单流，kernel_fdir配置错误，用户态启动iperf3失败
    test_case_name: knet单核场景，iperf单流，kernel_fdir配置错误，用户态启动iperf3失败
    test_case_number: knet_cloud_bifur_001
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为2，bifur_enbale为1.1
        S2.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip
        S3.配置knet为单进程，mode为0，worker_num为2，bifur_enbale为3
        S4.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip
        S5.配置knet为单进程，mode为0，worker_num为2，bifur_enbale为空
        S6.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip
        S7.删除bifur_enbale配置
        S8.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip
    results:
        E1.配置成功
        E2.启动失败
        E3.配置成功
        E4.启动失败
        E5.配置成功
        E6.启动失败
        E7.配置成功
        E8.启动失败
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_knet_cloud_bifur_001(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为2，bifur_enbale为1.1")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 1.1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

        self.info("E2.启动失败")
        self.assert_that(ret).is_equal_to("")

        self.info("S3.配置knet为单进程，mode为0，worker_num为2，kernel_fdir为3")
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 3
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E3.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

        self.info("E4.启动失败")
        self.assert_that(ret).is_equal_to("")

        self.info("S5.配置knet为单进程，mode为0，worker_num为2，bifur_enable为空")
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = None
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E5.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S6.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

        self.info("E6.启动失败")
        self.assert_that(ret).is_equal_to("")

        self.info("S7.删除kernel_fdir配置")
        self.knet_comm_conf["hw_offload"].pop("bifur_enable")
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E7.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S8.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

        self.info("E8.启动失败")
        self.assert_that(ret).is_equal_to("")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
