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


class TestKnetMuti004(BaseTestCase):
    """
    description:使能多进程异常场景，修改配置文件为错误，非法值，主进程启动失败，并且日志报错
    test_case_name: 使能多进程异常场景，修改配置文件为错误，非法值，主进程启动失败，并且日志报错
    test_case_number: knet_muti_004
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 22.03 sp4 ，x86 22.03sp1 网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.配置文件修改mode为1 使能多进程
        S2.配置ip/mac/网卡驱动/设备号等参数为非法值,启动主进程，查看结果
    results:
        E1.配置成功
        E2.启动失败，有日志报错
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.os:openEuler 22.03 sp4 ，x86 22.03sp1 网卡：sp670/sp680 cpu：鲲鹏920")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格大于2u")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)

        # 测试参数配置
        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port
        self.log_path = self.server_channel.knet_log_path

    def test_knet_muti_004(self):
        self.info("S1.配置文件修改mode为1 使能多进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["common"]["ctrl_vcpu_ids"] = [0]
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,2"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.配置ip/mac/网卡驱动/设备号等参数为非法值")
        bad_params = {
            "ip": "192.168.1.25a",
            "mac": "ff:ff:ff:ff:ff:fg",
            "bdf_nums": ["-0000:01:00.0"]
        }
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E2.启动失败，有日志报错")
        for key, param in bad_params.items():
            self.knet_comm_conf["interface"][key] = param
            ret = self.server_channel.knet_set_config(self.knet_comm_conf)
            self.assert_that(ret).is_equal_to(0)
            self.server_channel.knet_send_cmd("knet_mp_daemon")
            time.sleep(2)
            ret = self.server_channel.knet_get_log_info()
            self.assert_that(ret).contains(f"cJSON get value interface:{key} failed")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
