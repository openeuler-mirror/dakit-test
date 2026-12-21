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


class TestKnetCfg012(BaseTestCase):
    """
    description:覆盖安装k-net的配置文件验证和卸载（参数内容有变动，对比上个版本有增加或减少参数）
    test_case_name: 覆盖安装k-net的配置文件验证和卸载（参数内容有变动，对比上个版本有增加或减少参数）
    test_case_number: k-net_cfg_012
    version: 1.0
    author: TestMate
    preconditions:
        P1.k-net包已部署，环境已ready
        P2.当前环境已安装过k-net包
        P3.新包配置文件参数和老包不一致，有增加或减少参数情况
    steps:
        S1.更新k-net包
        S2.查看配置文件，查看是否生成.bak文件
        S3.卸载k-net包
        S4.查看配置文件
    results:
        E1.可正常安装
        E2.配置文件正常生成，配置项参数为默认参数，有新增或减少参数内容，参数为默认值，有.bak文件生成，内容为之前配置的参数，无新增或减少内容
        E3.可正常卸载
        E4.k-net.conf和k-net.conf文件被删除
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
        self.info("P3.新包配置文件参数和老包不一致，有增加或减少参数情况")
        self.server, self.client = init_env
        self.server_channel = KnetChannel(self.server)

        self.knet_cmc_pkt_path = self.server_channel.knet_deploy_path
        self.knet_conf_path = self.server_channel.knet_conf_path
        self.knet_conf_bak_path = self.server_channel.knet_conf_path + ".bak"

        # 重新卸载安装knet,为了获取默认配置
        self.server_channel.knet_sh_ctl_scripts("uninstall")
        self.server_channel.knet_sh_ctl_scripts("install")
        self.knet_comm_conf = self.server_channel.knet_get_env_config(self.knet_conf_path)
        self.knet_default_comm_conf = self.server_channel.knet_get_default_config()

        # 修改版本号,删除socket_limit参数,新增一条参数
        self.knet_comm_conf["version"] = "0.0.9"
        del self.knet_comm_conf["dpdk"]["socket_limit"]
        self.knet_comm_conf["dpdk"]["new_add"] = "new_add"
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_knet_cfg_012(self):
        self.info("S1.更新k-net包")
        ret = self.server_channel.knet_sh_ctl_scripts("upgrade")

        self.info("E1.可正常安装")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.查看配置文件，查看是否生成.bak文件")
        json_data_new = self.server_channel.knet_get_env_config(self.knet_conf_path)
        json_data_bak = self.server_channel.knet_get_env_config(self.knet_conf_bak_path)

        self.info("E2.配置文件正常生成，配置项参数为默认参数，有新增或减少参数内容，参数为默认值，有.bak文件生成，内容为之前配置的参数，无新增或减少内容")
        # bak文件为之前修改的文件
        self.assert_that(json_data_bak).is_equal_to(self.knet_comm_conf)
        # 新conf文件不会保留new_add参数,会补充被删掉的socket_limit参数,值为默认值,同时更新当前版本号
        self.assert_that(json_data_new["version"]).is_equal_to(self.knet_default_comm_conf["version"])
        self.assert_that(json_data_new["dpdk"]["socket_limit"]).is_equal_to(self.knet_default_comm_conf["dpdk"]["socket_limit"])
        self.assert_that(json_data_new["dpdk"].get("new_add", None)).is_none()

        self.info("S3.卸载k-net包")
        ret = self.server_channel.knet_sh_ctl_scripts("uninstall")

        self.info("E3.可正常卸载")
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.查看配置文件生成情况")
        self.server_channel.knet_send_cmd(f"ls {self.knet_conf_path}")
        conf_exists1 = self.server_channel.knet_recv_output()
        self.server_channel.knet_send_cmd(f"ls {self.knet_conf_bak_path}")
        conf_exists2 = self.server_channel.knet_recv_output()

        self.info("E4.k-net.conf和k-net.conf文件被删除")
        self.assert_that(conf_exists1).contains("No such file")
        self.assert_that(conf_exists2).contains("No such file")

    def teardown_method(self):
        self.server_channel.knet_sh_ctl_scripts("install")
        self.server_channel.knet_channel_close()
        self.info("清理环境")
