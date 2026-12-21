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


class TestKnetMuti023(BaseTestCase):
    """
    description:虚拟机场景 CPU5 网卡队列5 启动失败
    test_case_name: 虚拟机场景 CPU5 网卡队列5 启动失败
    test_case_number: knet_muti_023
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.knet配置文件中网卡队列数为8，多进程为使能，有预期结果E1
        S2.启动knet_mp_daemon的主进程，有预期结果E2
    results:
        E1.配置成功
        E2.主进程启动失败，日志报错
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.配置好相关用户态协议栈")
        self.info("P2.配置好redis服务，相关组网已搭建完成")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.knet_comm_conf = self.server_channel.knet_comm_conf

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        ret = self.server_channel.get_env_cpu_cores()
        # 实际需要9个核,一个控制核,8个转发核
        if ret > 9:
            self.server_channel.knet_print_failed("cpu core bigger than 9")
            raise Exception()

    def test_knet_muti_023(self):
        self.info("S1.knet配置文件中网卡队列数为8，多进程为使能，有预期结果E1")
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["common"]["ctrl_vcpu_ids"] = [0]
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 8
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-8"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动knet_mp_daemon的主进程，有预期结果E2")
        self.server_channel.knet_send_cmd("knet_mp_daemon")
        time.sleep(3)
        output = self.server_channel.knet_get_log_info()

        self.info("E2.主进程启动失败，日志报错")
        ret = self.server_channel.get_hinic_type()
        # 1872网卡队列数有超过8个因此不会报错
        if "hinic3" == ret:
            self.assert_that(output).contains("Ethdev port_id=0 nb_rx_queues=8 > 4")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
