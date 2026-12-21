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


class TestKnetCfg016(BaseTestCase):
    """
    description:覆盖安装k-net包之前删除配置文件，安装后配置文件可正常生成
    test_case_name: 覆盖安装k-net包之前删除配置文件，安装后配置文件可正常生成
    test_case_number: k-net_cfg_016
    version: 1.0
    author: TestMate
    preconditions:
        P1.k-net包已部署，环境已ready
        P2.当前环境已安装过k-net包
    steps:
        S1.删除knet_comm.conf配置文件和.bak备份文件
        S2.重新安装knet包
        S3.查看配置文件
    results:
        E1.删除成功
        E2.安装正常
        E3.产生新的配置文件，配置内容为默认值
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

        self.knet_conf_path = self.server_channel.knet_conf_path
        self.knet_conf_bak_path = self.server_channel.knet_conf_path + ".bak"

        self.knet_default_comm_conf = self.server_channel.knet_get_default_config()

    def test_knet_cfg_016(self):
        self.info("S1.删除knet_comm.conf配置文件和.bak备份文件")
        self.server_channel.knet_send_cmd(f"\\rm -f {self.knet_conf_path}")
        self.server_channel.knet_send_cmd(f"\\rm -f {self.knet_conf_bak_path}")

        self.info("E1.删除成功")
        self.server_channel.knet_send_cmd(f"ls {self.knet_conf_path}")
        ret = self.server_channel.knet_recv_output()
        self.assert_that(ret).contains("No such file")
        self.server_channel.knet_send_cmd(f"ls {self.knet_conf_bak_path}")
        ret = self.server_channel.knet_recv_output()
        self.assert_that(ret).contains("No such file")

        self.info("S2.重新安装knet包")
        ret = self.server_channel.knet_sh_ctl_scripts("upgrade")

        self.info("E2.安装正常")
        self.assert_that(ret).is_equal_to(0)

        self.info("S3.查看配置文件")
        json_data_new = self.server_channel.knet_get_env_config()

        self.info("E3.产生新的配置文件，配置内容为默认值")
        self.assert_that(json_data_new).is_equal_to(self.knet_default_comm_conf)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.info("清理环境")
