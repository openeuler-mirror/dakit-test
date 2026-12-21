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


class TestKnetZerocopy001(BaseTestCase):
    """
    description:knet非法零拷贝开关配置，启动用户态iperf，启动失败
    test_case_name: knet非法零拷贝开关配置，启动用户态iperf，启动失败
    test_case_number: knet_zerocopy_001
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1，零拷贝开关配置为1.1/2/空
        S2.server端加劫持启动iperf3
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

        self.tperf_knetzcopy = os.path.join(self.server_channel.remote_items_path, "tperf_knetzcopy")
        self.tperf_os = os.path.join(self.server_channel.remote_items_path, "tperf_os")

        self.knet_comm_conf = self.server_channel.knet_comm_conf

    def test_knet_zerocopy_001(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为1，零拷贝开关配置为1.1/2/空")
        for param in [1.1, 2, None, -1]:
            self.server_channel.knet_print("配置zcopy_enable为{}".format(param))
            self.knet_comm_conf["common"]["zcopy_enable"] = param
            ret = self.server_channel.knet_set_config(self.knet_comm_conf)

            self.info("E1.配置成功")
            self.assert_that(ret).is_equal_to(0)

            self.info("S2.server端加劫持启动iper3")
            ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

            self.info("E2.启动失败，日志有对应错误提示")
            self.assert_that(ret).is_equal_to("")
            ret = self.server_channel.knet_get_log_info()
            self.assert_that(ret).contains("ERR")
            self.assert_that(ret).contains("cJSON get value common:zcopy_enable failed")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
