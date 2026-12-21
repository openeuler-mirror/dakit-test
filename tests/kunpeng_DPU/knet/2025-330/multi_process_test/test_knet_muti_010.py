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


class TestKnetMuti010(BaseTestCase):
    """
    description:使能多进程异常场景，绑核，tx，rx超出范围，启动失败
    test_case_name: 使能多进程异常场景，绑核，tx，rx超出范围，启动失败
    test_case_number: knet_muti_010
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.配置文件修改mode为1 使能多进程
        S2.配置绑核为合理范围，max_woker大于绑核个数启动kent主进程
        S3.配置绑核为部分超出虚机/host配置，启动knet主进程
        S4.配置绑核为全部超出虚机/host配置，启动knet主进程
    results:
        E1.配置成功
        E2.主进程启动失败
        E3.主进程启动失败
        E4.主进程启动失败
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格大于2u")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.log_path = self.server_channel.knet_log_path

        self.cpu_cores = self.server_channel.get_env_cpu_cores()

    def test_knet_muti_010(self):
        self.info("S1.配置文件修改mode为1 使能多进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.配置绑核为合理范围，max_woker大于绑核个数启动kent主进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 5
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E2.主进程启动失败")
        self.server_channel.knet_send_cmd("knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_send_cmd(f"tail -n 20 {self.log_path}")
        ret = self.server_channel.knet_recv_output()
        self.assert_that(ret).contains("ERR")
        self.assert_that(ret).contains("KNET conf max_worker_num 5 not equal to core num 2")

        self.info("S3.配置绑核为部分超出虚机/host配置，启动knet主进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["dpdk"]["core_list_global"] = f"{self.cpu_cores - 2}-{self.cpu_cores + 1}"
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E3.主进程启动失败")
        self.server_channel.knet_send_cmd("knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_send_cmd(f"tail -n 20 {self.log_path}")
        ret = self.server_channel.knet_recv_output()
        self.assert_that(ret).contains("ERR")
        if "Core number must be in range [0, 127]" not in ret and \
            f"core_id {self.cpu_cores} does not exist" not in ret:
            self.assert_that(0).is_equal_to(1)

        self.info("S4.配置绑核为全部超出虚机/host配置，启动knet主进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["dpdk"]["core_list_global"] = f"{self.cpu_cores + 1}-{self.cpu_cores + 4}"
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E4.主进程启动失败")
        self.server_channel.knet_send_cmd("knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_send_cmd(f"tail -n 20 {self.log_path}")
        ret = self.server_channel.knet_recv_output()
        self.assert_that(ret).contains("ERR")
        if "Core number must be in range [0, 127]" not in ret and \
            f"core_id {self.cpu_cores} does not exist" not in ret:
            self.assert_that(0).is_equal_to(1)

    def teardown_method(self):
        self.server_channel.knet_channel_close()

