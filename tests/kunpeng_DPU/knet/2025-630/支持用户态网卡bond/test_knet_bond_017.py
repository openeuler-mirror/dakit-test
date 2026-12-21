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


class TestKnetBond017(BaseTestCase):
    """
    description:knet配置文件中，bond配置正常，开启多进程，多进程启动后从进程启动失败
    test_case_name: knet配置文件中，bond配置正常，开启多进程，多进程启动后从进程启动失败
    test_case_number: knet_bond_017
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_enable为1，bdf_nums配置正常，mac配置为pf1的mac，开启多进程mode为1
        S2.启动knet_mp_daemon主进程，启动加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
    results:
        E1.配置成功
        E2.主进程启动失败
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.server, self.server2, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server2)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_knet_bond_017(self):
        self.info("S1.服务端配置文件中bond_enable为1，bdf_nums配置正常，mac配置为pf1的mac，开启多进程mode为1")
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["user_bond_mode"] = 4
        self.knet_comm_conf["interface"]["mac"] = self.server_channel.int_info.mac
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动knet_mp_daemon主进程，启动加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")

        self.info("E2.主进程启动失败")
        self.server_channel.knet_recv_output()
        pids, _ = self.server_channel.get_process_pid("knet_mp_daemon")
        self.assert_that(len(pids)).is_equal_to(0)

        log = self.server_channel.knet_get_log_info()
        self.assert_that(log).contains("K-NET multi-process mode not support bond")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
