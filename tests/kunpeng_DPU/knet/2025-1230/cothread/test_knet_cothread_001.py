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


class TestKnetCothread001(BaseTestCase):
    """
    description:knet单核场景，cothread配置错误，运行共线程demo，业务启动失败
    test_case_name: knet单核场景，cothread配置错误，运行共线程demo，业务启动失败
    test_case_number: knet_cothread_001
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1，kernel_fdir为0，cothread为1.1/2/空/-1
        S2.接管后启动共线程demo服务：tperf_knetco -s -l <ip> -p <port> -n 1
    results:
        E1.配置成功
        E2.启动失败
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

        self.tperf_knetco = os.path.join(self.server_channel.remote_items_path, "tperf_knetco")
        self.tperf_os = os.path.join(self.server_channel.remote_items_path, "tperf_os")

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["common"]["cothread_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_knet_cothread_001(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为1，kernel_fdir为0，cothread为1.1/2/空/-1")
        for param in [1.1, 2, None, -1]:
            self.server_channel.knet_print("配置cothread为{}".format(param))
            self.knet_comm_conf["common"]["cothread_enable"] = param
            ret = self.server_channel.knet_set_config(self.knet_comm_conf)

            self.info("E1.配置成功")
            self.assert_that(ret).is_equal_to(0)

            self.info("S2.接管后启动共线程demo服务：tperf_knetco -s -l <ip> -p <port> -n 1")
            cmd = f"{self.tperf_knetco} -s -l {self.ip} -p {self.port} -n 1"
            ret = self.server_channel.knet_channel_start_process(cmd, "Listening on")

            self.info("E2.启动失败")
            self.assert_that(ret).is_equal_to("")
            ret = self.server_channel.knet_get_log_info()
            self.assert_that(ret).contains("ERR")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
