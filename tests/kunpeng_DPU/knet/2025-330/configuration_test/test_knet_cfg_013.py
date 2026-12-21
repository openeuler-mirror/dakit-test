# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
import copy
from resources.DPU.system_fuc.knet.knet_api import KnetChannel


class TestKnetCfg013(BaseTestCase):
    """
    description:配置k-net的配置文件中ctrl_vcpu_id 配置错误场景
    test_case_name: 配置k-net的配置文件中ctrl_vcpu_id 配置错误场景
    test_case_number: k-net_cfg_013
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.配置ctrl_vcpu_id 与 dpdk的core_list_global相同
        S2.保存并启动knet+redis
        S3.配置ctrl_vcpu_id超出cpu核数最大值
        S4.保存并启动knet+redis
    results:
        E1.可配置成功
        E2.knet+redis启动报错
        E3.可配置成功
        E4.knet+redis启动报错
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
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port
        self.redis_conf = self.server_channel.redis_conf
        self.knet_log_path = self.server_channel.knet_log_path

    def test_knet_cfg_013(self):
        self.server_channel.knet_send_cmd(f"echo 0 > {self.knet_log_path}")

        self.info("S1.配置ctrl_vcpu_id 与 dpdk的core_list_global相同")
        self.knet_comm_conf["common"]["ctrl_vcpu_ids"] = [0]
        self.knet_comm_conf["dpdk"]["core_list_global"] = "0"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.可配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.保存并启动knet+redis")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E2.knet+redis启动报错")
        self.assert_that(ret).is_equal_to("")
        log_output = self.server_channel.knet_get_log_info()
        self.assert_that(log_output).contains("ERR")
        self.assert_that(log_output).contains("which is used by worker")

        self.server_channel.knet_send_cmd(f"echo 0 > {self.knet_log_path}")

        self.info("S3.配置ctrl_vcpu_id超出cpu核数最大值")
        # 获取当前环境最大核数
        self.server_channel.knet_send_cmd("""lscpu | grep "^CPU(s):" | awk '{print $2}'""")
        core = self.server_channel.knet_recv_output(pure_output=True)
        invalid_core = int(core) + 1
        self.knet_comm_conf["common"]["ctrl_vcpu_ids"] = [invalid_core]
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E3.可配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.保存并启动knet+redis")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E4.knet+redis启动报错")
        self.assert_that(ret).is_equal_to("")
        log_output = self.server_channel.knet_get_log_info()
        self.assert_that(log_output).contains("ERR")
        if "Ctrl vcpu get failed, invalid value and out of [0, 127]" not in log_output and \
            f"core_id {invalid_core} does not exist" not in log_output:
            self.assert_that(0).is_equal_to(1)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.info("清理环境")
