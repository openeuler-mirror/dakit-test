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
import re


class TestKnetCollect001(BaseTestCase):
    """
    description:在knet安装路径下，执行sh knet_ctl.sh --collect comm
    test_case_name: 在knet安装路径下，执行sh knet_ctl.sh --collect comm
    test_case_number: knet_collect_001
    version: 1.0
    author: TestMate
    preconditions:
        P1.已搭建好测试场景
        P2.虚机等网络相关已配置完成，可以ping通
        P3.k-net加速包等都配置完成
    steps:
        S1.在knet安装路径下，执行sh knet_ctl.sh --collect comm,有预期结果E1
    results:
        E1.回显显示成功收集信息：包括K-NET版本信息、DPDK版本信息、运行日志、操作日志、配置文件，并存储到某压缩包
    tags:
        - pistar
    status: enable
    modify_records:
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.已搭建好测试场景")
        self.info("P2.虚机等网络相关已配置完成，可以ping通")
        self.info("P3.k-net加速包等都配置完成")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        # knet源码路径
        self.collect_sript = f"{self.server_channel.knet_deploy_path}/knet/tools/collect.sh"
        ret = self.server_channel.check_file_exist(self.collect_sript)
        if not ret:
            self.server_channel.knet_print_failed(f"{self.collect_sript} not exist")
            self.assert_that(1).is_equal_to(0)

        self.collect_path = "/var/log/knet/info_collect/"

    def test_knet_collect_001(self):
        self.info("S1.在knet安装路径下，执行sh knet_ctl.sh --collect comm,有预期结果E1")  # injected-by-migrator
        self.server_channel.knet_send_cmd(f"sh {self.collect_sript}")
        ret = self.server_channel.knet_recv_output()
        match = re.search(r"\/(\d{8}\d{6}_info_collect)\.tar\.gz", ret).group(1)

        self.server_channel.knet_send_cmd(f"cd {self.collect_path}")
        self.server_channel.knet_send_cmd(f"tar -xf {match}.tar.gz")
        self.server_channel.knet_send_cmd("ls -l")
        self.server_channel.knet_recv_output()

        self.server_channel.knet_send_cmd(f"cd {match}")
        ret = self.server_channel.knet_recv_output()
        self.info("E1.回显显示成功收集信息：包括K-NET版本信息、DPDK版本信息、运行日志、操作日志、配置文件，并存储到某压缩包")  # injected-by-migrator
        self.assert_that(ret).does_not_contain("No such file or directory")


        self.assert_that(self.server_channel.check_file_exist("hw_info.txt")).is_true()
        self.assert_that(self.server_channel.check_file_exist("sw_info.txt")).is_true()
        self.assert_that(self.server_channel.check_file_exist("log/knet_comm.log")).is_true()
        self.assert_that(self.server_channel.check_file_exist("statistic/knet_comm.conf")).is_true()
        self.assert_that(self.server_channel.check_file_exist("statistic/stats/knet-persist.json")).is_true()

        # 检查knet和dpdk版本
        self.server_channel.knet_send_cmd("cat sw_info.txt")
        ret = self.server_channel.knet_recv_output()
        knet_version = re.findall("K-NET Version : ([\.\d]+)", ret)
        dpdk_version = re.findall("DPDK Version\(so\) : (\d+)", ret)

        self.assert_that(len(knet_version)).is_equal_to(1)
        self.assert_that(len(dpdk_version)).is_equal_to(1)
        self.assert_that(knet_version[0]).is_equal_to(self.server_channel.knet_version)
        if dpdk_version[0] != "22" and dpdk_version[0] != "24":
            self.assert_that(0).is_equal_to(1)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
