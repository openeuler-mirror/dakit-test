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
import copy


class TestKnetCfg018(BaseTestCase):
    """
    description:配置mbuf小于tx，rx时，启动knet，启动失败 日志报错
    test_case_name: 配置mbuf小于tx，rx时，启动knet，启动失败 日志报错
    test_case_number: k-net_cfg_018
    version: 1.0
    author: TestMate
    preconditions:
        P1.k-net包已部署，环境已ready
        P2.当前环境已安装过k-net包
    steps:
        S1.修改knet.conf配置文件，修改rx和rx为2048，mbuf为1024（tx，rx小于mbuf）
        S2.启动knet，查看结果
    results:
        E1.配置成功
        E2.启动失败，日志有相关报错
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.k-net包已部署，环境已ready")
        self.info("P2.当前环境已安装过k-net包")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.redis_ip = self.server_channel.int_info.ip
        self.knet_log_path = self.server_channel.knet_log_path

        self.server_channel.knet_send_cmd(f"echo 0 > {self.knet_log_path}")

    def test_knet_cfg_018(self):
        self.info("S1.修改knet.conf配置文件，修改rx和rx为2048，mbuf为1024（tx，rx小于mbuf）")
        cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
        max_mbuf = cur_knet_conf.get("proto_stack").get("max_mbuf")
        cur_knet_conf["dpdk"]["tx_cache_size"] = max_mbuf + 1
        cur_knet_conf["dpdk"]["rx_cache_size"] = max_mbuf + 1

        self.info("E1.配置成功")
        ret = self.server_channel.knet_set_config(cur_knet_conf)
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动knet，查看结果")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E2.启动失败，日志有相关报错")
        self.assert_that(ret).is_equal_to("")
        log_output = self.server_channel.knet_get_log_info()
        self.assert_that(log_output).contains("ERR")
        self.assert_that(log_output).contains("cJSON get value dpdk:tx_cache_size failed")

        ret = self.server_channel.knet_set_config(cur_knet_conf)
        self.assert_that(ret).is_equal_to(0)

        ret = self.server_channel.knet_start_redis_server(self.redis_ip)
        self.assert_that(ret).is_equal_to("")

        log_output = self.server_channel.knet_get_log_info()
        return log_output

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.info("清理环境")
