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
import json


class TestKnetCfg009(BaseTestCase):
    """
    description:未安装过/卸载后首次安装k-net的配置文件验证和卸载
    test_case_name: 未安装过/卸载后首次安装k-net的配置文件验证和卸载
    test_case_number: k-net_cfg_009
    version: 1.0
    author: TestMate
    preconditions:
        P1.knet包已部署，环境已ready
        P2.未安装过k-net或卸载已有的k-net的包
    steps:
        S1.安装k-net包
        S2.查看配置文件
        S3.卸载k-net包
        S4.查看配置文件
    results:
        E1.可正常安装
        E2.配置文件正常生成，配置项参数为默认参数，且无.bak文件生成
        E3.可正常卸载
        E4.k-net.conf文件被删除
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.knet包已部署，环境已ready")
        self.info("P2.未安装过k-net或卸载已有的k-net的包")
        self.server, self.client = init_env
        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_cmc_pkt_path = self.server_channel.knet_deploy_path
        self.knet_conf_path = self.server_channel.knet_conf_path
        self.knet_conf_bak_path = self.server_channel.knet_conf_path + ".bak"

        # 先卸载Knet
        ret = self.server_channel.knet_open_rpm_uninstall()

    def test_knet_cfg_009(self):
        self.info("S1.安装k-net包")
        ret = self.server_channel.knet_open_rpm_install()

        self.info("E1.可正常安装")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.查看配置文件")
        json_data = self.server_channel.knet_get_env_config()

        self.info("E2.配置文件正常生成，配置项参数为默认参数，且无.bak文件生成")
        self.assert_that(json_data).is_not_none()
        self.assert_that(json_data).is_equal_to(self.server_channel.knet_get_default_config())
        # 无.bak文件生成
        self.server_channel.knet_send_cmd(f"cat {self.knet_conf_bak_path}")
        ret = self.server_channel.knet_recv_output(pure_output=True)
        self.assert_that(ret).contains("No such file")

        self.info("S3.卸载 k-net包")
        ret = self.server_channel.knet_open_rpm_uninstall()

        self.info("E3.可正常卸载")
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.查看配置文件")
        self.server_channel.knet_send_cmd(f"ls {self.knet_conf_path}")
        output = self.server_channel.knet_recv_output(pure_output=True)

        self.info("E4.k-net,conf文件被删除")
        self.assert_that(output).contains("No such file")

    def teardown_method(self):
        self.server_channel.knet_open_rpm_install()
        self.server_channel.knet_recv_output()
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.info("清理环境")
