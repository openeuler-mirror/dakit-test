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


class TestKnetCfg019(BaseTestCase):
    """
    description:配置dpdk telemetry使能情况
    test_case_name: 配置dpdk telemetry使能情况
    test_case_number: k-net_cfg_019
    version: 1.0
    author: TestMate
    preconditions:
        P1.k-net包已部署，环境已ready
        P2.当前环境已安装过k-net包
    steps:
        S1.修改为未使能状态，knet及启动dpdk telemetry
        S2.修改为使能状态，启动dpdk telemetry
    results:
        E1.启动knet成功，打流正常，无法启动dpdk telemetry
        E2.修改成功，启动knet成功，打流正常，可以启动dpdk telemetry进行抓包及网卡信息统计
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
        self.server_channel2 = KnetChannel(self.server)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.redis_ip = self.server_channel.int_info.ip
        self.knet_log_path = self.server_channel.knet_log_path

    def test_knet_cfg_019(self):
        self.info("S1.修改为未使能状态，knet及启动dpdk telemetry")
        self.knet_comm_conf["dpdk"]["telemetry"] = 0
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.启动knet成功，打流正常，无法启动dpdk telemetry")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)
        self.assert_that(ret).is_not_equal_to("")
        # 启动telemetry
        ret = self.server_channel2.knet_telemetry_start()
        self.assert_that(ret).is_equal_to("")

        # 退出redis
        self.server_channel.knet_channel_stop_process()
        time.sleep(2)

        self.info("S2.修改为使能状态，启动dpdk telemetry")
        self.knet_comm_conf["dpdk"]["telemetry"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)


        self.info("E2.修改成功，启动knet成功，打流正常，可以启动dpdk telemetry进行抓包及网卡信息统计")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)
        self.assert_that(ret).is_not_equal_to("")
        # 启动telemetry
        ret = self.server_channel2.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")
        # 获取telemetry参数
        json_data = self.server_channel2.knet_telemetry_get_item("/ethdev/xstats", 0)
        self.assert_that(json_data).is_not_none()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.info("清理环境")
