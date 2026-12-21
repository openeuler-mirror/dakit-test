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
import copy


class TestKnetMuti034(BaseTestCase):
    """
    description:使能多进程的异常场景，core_list_global异常配置验证
    test_case_name: 使能多进程的异常场景，core_list_global异常配置验证
    test_case_number: knet_muti_034
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.配置文件修改mod为1 使能多进程
        S2.配置core_list_global为错误配置 2-1，启动主进程
        S3.配置core_list_global为部分超出 127-128（127在范围内，128不在），启动主进程
        S4.配置core_list_global为非法值 1-a，启动主进程
        S5.配置core_list_global为小数 1-1.5，启动主进程
    results:
        E1.配置成功
        E2.启动失败
        E3.启动失败
        E4.启动失败
        E5.启动失败
        E6.启动失败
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
        self.assert_that(self.cpu_cores).is_not_equal_to(-1)

    def test_knet_muti_034(self):
        self.info("P1.配置文件修改mod为1 使能多进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S1.配置core_list_global为错误配置 2-1，启动主进程")
        cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
        cur_knet_conf["dpdk"]["core_list_global"] = "2-1"
        self.server_channel.knet_set_config(cur_knet_conf)
        self.start_knet_daemon()
        log = self.get_log_output()

        self.info("E2.启动失败")
        self.assert_that(log).contains("ERR")
        self.assert_that(log).contains("RightNum must be greater than leftNum")

        self.info("S2.配置core_list_global为部分超出 127-128（127在范围内，128不在），启动主进程")
        # 配置绑核超出cpu最大核数
        cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
        cur_knet_conf["dpdk"]["core_list_global"] = f"{self.cpu_cores - 1}-{self.cpu_cores}"
        self.server_channel.knet_set_config(cur_knet_conf)
        self.start_knet_daemon()
        log = self.get_log_output()

        self.info("E3.启动失败")
        self.assert_that(log).contains("ERR")
        if "Core number must be in range [0, 127]" not in log and \
            f"core_id {self.cpu_cores} does not exist" not in log:
            self.assert_that(0).is_equal_to(1)

        self.info("S3.配置core_list_global为非法值 1-a，启动主进程")
        cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
        cur_knet_conf["dpdk"]["core_list_global"] = "1-a"
        self.server_channel.knet_set_config(cur_knet_conf)
        self.start_knet_daemon()
        log = self.get_log_output()

        self.info("E4.启动失败")
        self.assert_that(log).contains("ERR")
        self.assert_that(log).contains("Trans str to num failed")

        self.info("S4.配置core_list_global为小数 1-1.5，启动主进程")
        cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
        cur_knet_conf["dpdk"]["core_list_global"] = "1-1.5"
        self.server_channel.knet_set_config(cur_knet_conf)
        self.start_knet_daemon()
        log = self.get_log_output()

        self.info("E5.启动失败")
        self.assert_that(log).contains("ERR")
        self.assert_that(log).contains("Trans str to num failed")


        self.info("S5.配置core_list_global为正确+错误 1-2,3-a，启动主进程")
        cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
        cur_knet_conf["dpdk"]["core_list_global"] = "1-2,3-a"
        self.server_channel.knet_set_config(cur_knet_conf)
        self.start_knet_daemon()
        log = self.get_log_output()

        self.info("E6.启动失败")
        self.assert_that(log).contains("ERR")
        self.assert_that(log).contains("Trans str to num failed")

    def start_knet_daemon(self):
        self.server_channel.knet_send_cmd(f"echo 0 > {self.log_path}")
        time.sleep(3)
        self.server_channel.knet_send_cmd("knet_mp_daemon")
        self.server_channel.knet_recv_output()
        time.sleep(1)
        return

    def get_log_output(self):
        self.server_channel.knet_send_cmd(f"tail -n 30 {self.log_path}")
        ret = self.server_channel.knet_recv_output()
        return ret

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill redis-server")
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
