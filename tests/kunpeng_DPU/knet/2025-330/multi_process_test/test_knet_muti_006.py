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


class TestKnetMuti006(BaseTestCase):
    """
    description:使能多进程异常场景，启动多个主进程失败
    test_case_name: 使能多进程异常场景，启动多个主进程失败
    test_case_number: knet_muti_006
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 22.03 sp4 ，x86 22.03sp1 网卡：sp670/sp680 cpu：鲲鹏920，x86
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.配置文件修改mode为1 使能多进程
        S2.启动多个主进程，查看结果
    results:
        E1.配置成功
        E2.第一个主进程启动成功，第二个主进程启动失败
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.os:openEuler 22.03 sp4 ，x86 22.03sp1 网卡：sp670/sp680 cpu：鲲鹏920，x86")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格大于2u")
        self.server, self.client = init_env
        self.info("1、os:openEuler 22.03 sp4 ，x86 22.03sp1  网卡：sp670/sp680 cpu：鲲鹏920，x86")
        self.info("2、已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("3、已配置好对应虚机并且进行vf直通场景组网")
        self.info("4、host1和host2可通信组网正常")
        self.info("5、创建虚机规格大于2u")

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.log_path = self.server_channel.knet_log_path

    def test_knet_muti_006(self):
        self.info("S1.配置文件修改mode为1 使能多进程")  # injected-by-migrator
        self.info("S2.启动多个主进程，查看结果")  # injected-by-migrator
        self.info("1、配置文件修改mode为1 使能多进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("1、配置成功")
        self.info("E1.配置成功")  # injected-by-migrator
        self.info("E2.第一个主进程启动成功，第二个主进程启动失败")  # injected-by-migrator
        self.assert_that(ret).is_equal_to(0)

        self.info("2、启动多个主进程，查看结果")
        self.server_channel.knet_send_cmd("nohup knet_mp_daemon > /dev/null 2>&1 &")
        time.sleep(5)

        pids, _ = self.server_channel.get_process_pid("knet_mp_daemon")
        self.assert_that(len(pids)).is_equal_to(1)

        time.sleep(3)
        self.server_channel2.knet_send_cmd("knet_mp_daemon")
        time.sleep(1)
        self.server_channel2.knet_send_cmd(f"tail -n 30 {self.log_path}")

        self.info("2、第一个主进程启动成功，第二个主进程启动失败")
        ret = self.server_channel2.knet_recv_output()
        self.assert_that(ret).contains("ERR")
        self.assert_that(ret).contains("Rte eal init failed")

        pids, _ = self.server_channel.get_process_pid("knet_mp_daemon")
        self.assert_that(len(pids)).is_equal_to(1)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
