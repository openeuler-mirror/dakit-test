# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from lib.dpu.get_env import env
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
import re
import time


class TestBondBifur0008(BaseTestCase):
    """
    description:内核bond配置测试
    test_case_name: 内核bond配置测试
    test_case_number: bond_bifur_0008
    version: 1.0
    author: TestMate
    preconditions:
        P1.k-net软件包安装好,配置文件bifur_enable设置为1，流分叉功能已使能
    steps:
        S1.组内核bond，mode传入3，有预期结果E1
        S2.组内核bond，xmit传入3，有预期结果E2
    results:
        E1.k-net劫持启动应用失败，mode检查失败
        E2.k-net劫持启动应用失败，mode检查失败
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 15
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.k-net软件包安装好,配置文件bifur_enable设置为1，流分叉功能已使能")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)

        self.bond_server_ip = self.server.bond_ip
        self.bond_client_ip = self.client.bond_ip
        self.port = 11111

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)
        self.server_channel2.knet_get_self_int_info_by_pci(env.attr.get("server_pf1"))

    def test_bond_bifur_0008(self):
        self.info("S1.组内核bond，mode传入3，有预期结果E1")
        self.set_bond(3, 1)

        self.info("E1.k-net劫持启动应用失败，mode检查失败")
        ret = self.server_channel.knet_start_iperf3_server(self.bond_server_ip, self.port)
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel.knet_get_log_info()
        self.assert_that(log).contains("Invalid bonding mode, expected 802.3ad")

        self.info("S2.组内核bond，xmit传入3，有预期结果E2")
        self.set_bond(4, 3)

        self.info("E2.k-net劫持启动应用失败，mode检查失败")
        ret = self.server_channel.knet_start_iperf3_server(self.bond_server_ip, self.port)
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel.knet_get_log_info()
        self.assert_that(log).contains("Invalid xmit_hash_policy")

    def set_bond(self, mode, xmit):
        self.server_channel.knet_send_cmd("echo -bond0 > /sys/class/net/bonding_masters")
        time.sleep(2)
        self.server_channel.knet_send_cmd(f"ip link set dev {self.server_channel.int_info.logic} down")
        self.server_channel.knet_send_cmd(f"ip link set dev {self.server_channel2.int_info.logic} down")
        self.server_channel.knet_send_cmd(f"ip link add bond0 type bond mode {mode} xmit_hash_policy {xmit}")
        self.server_channel.knet_send_cmd(f"ip link set dev enp1s0f0 master bond0")
        self.server_channel.knet_send_cmd(f"ip link set dev enp1s0f1 master bond0")
        self.server_channel.knet_send_cmd(f"ip link set dev bond0 up")
        self.server_channel.knet_send_cmd(f"ip addr add {self.bond_server_ip}/24 dev bond0")
        self.server_channel.knet_send_cmd(f"ip link set dev {self.server_channel.int_info.logic} up")
        self.server_channel.knet_send_cmd(f"ip link set dev {self.server_channel2.int_info.logic} up")
        self.server_channel.knet_send_cmd(f"ip link set dev bond0 up")
        time.sleep(2)
        self.server_channel.knet_send_cmd(f"ip a")
        self.server_channel.knet_recv_output()

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("echo -bond0 > /sys/class/net/bonding_masters")
        time.sleep(20)
        self.server_channel.knet_set_up_bond_bifur(self.bond_server_ip, self.server_channel.int_info.logic, self.server_channel2.int_info.logic)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
