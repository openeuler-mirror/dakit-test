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


class TestKnetMuti007(BaseTestCase):
    """
    description:使能多进程异常场景，启动子进程后修改配置文件，启动一个新的配置不同的子进程失败
    test_case_name: 使能多进程异常场景，启动子进程后修改配置文件，启动一个新的配置不同的子进程失败
    test_case_number: knet_muti_007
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
        S2.启动多进程主进程，以及从进程
        S3.不关闭主进程及从进程，修改配置文件配置如mtu等，再次启动一个新的从进程，并查看结果
    results:
        E1.配置成功
        E2.启动成功
        E3.修改成功，启动不同配置从进程失败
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
        self.server_channel2 = KnetChannel(self.server)

        # 测试参数配置
        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port
        self.log_path = self.server_channel.knet_log_path

    def test_knet_muti_007(self):
        self.info("S1.配置文件修改mode为1 使能多进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["common"]["ctrl_vcpu_ids"] = [0]
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,2"
        self.knet_comm_conf["interface"]["mtu"] = 1500
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动多进程主进程，以及从进程")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(10)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.不关闭主进程及从进程，修改配置文件配置如mtu等，再次启动一个新的从进程，并查看结果")
        self.knet_comm_conf["interface"]["mtu"] = 3000
        self.server_channel2.knet_set_config(self.knet_comm_conf)

        self.info("E3.修改成功，启动不同配置从进程失败")
        ret = self.server_channel2.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1)
        self.assert_that(ret).is_equal_to("")
        ret = self.server_channel2.knet_get_log_info()
        self.assert_that(ret).contains("K-NET conf differs from knet_mp_daemon conf. Please check the conf file")
        pids, _ = self.server_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()

