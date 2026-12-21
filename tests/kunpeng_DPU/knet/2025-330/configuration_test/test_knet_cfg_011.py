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


class TestKnetCfg011(BaseTestCase):
    """
    description:覆盖安装k-net的配置文件验证和卸载（参数内容有变动）
    test_case_name: 覆盖安装k-net的配置文件验证和卸载（参数内容有变动）
    test_case_number: k-net_cfg_011
    version: 1.0
    author: TestMate
    preconditions:
        P1.k-net包已部署，环境已ready
        P2.当前环境已安装过k-net包
        P3.新包配置文件参数和老包一致，但内容和老包不一致
    steps:
        S1.安装k-net包
        S2.查看配置文件，查看是否生成.bak文件
        S3.卸载 k-net包
        S4.查看配置文件
        S5.卸载 k-net包，有预期结果E5
        S6.查看配置文件，有预期结果E6
    results:
        E1.可正常安装
        E2.配置文件正常生成，配置项参数为默认参数，且有.bak文件生成，内容为之前配置的参数
        E3.可正常卸载
        E4.k-net.conf和k-net.conf文件被删除
        E5.可正常卸载
        E6.配置文件和.bak文件都正常删除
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
        self.info("P3.新包配置文件参数和老包一致，但内容和老包不一致")
        self.server, self.client = init_env
        self.server_channel = KnetChannel(self.server)

        self.knet_cmc_pkt_path = self.server_channel.knet_deploy_path
        self.knet_conf_path = self.server_channel.knet_conf_path
        self.knet_conf_bak_path = self.server_channel.knet_conf_path + ".bak"
        self.knet_comm_conf = self.server_channel.knet_comm_conf

        # 获取默认配置
        self.knet_comm_conf = self.server_channel.knet_get_default_config()

        # 重新卸载安装knet,为了获取默认配置
        self.server_channel.knet_sh_ctl_scripts("uninstall")
        self.server_channel.knet_sh_ctl_scripts("install")

        # 不同版本号之间不修改参数
        self.cur_version = self.knet_comm_conf.get("version")
        self.knet_comm_conf["version"] = "0.0.9"
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_knet_cfg_011(self):
        self.info("S1.更新k-net包")
        ret = self.server_channel.knet_sh_ctl_scripts("upgrade")

        self.info("E1.可正常安装")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.查看配置文件，查看是否生成.bak文件")
        json_data_new = self.server_channel.knet_get_env_config(self.knet_conf_path)
        json_data_bak = self.server_channel.knet_get_env_config(self.knet_conf_bak_path)

        self.info("E2.配置文件正常生成，配置项参数为默认参数，且有.bak文件生成，内容为之前配置的参数")
        # bak文件为之前修改后下发的配置
        self.assert_that(json_data_bak).is_equal_to(self.knet_comm_conf)
        # 新文件仅更新了version
        self.knet_comm_conf["version"] = self.cur_version
        self.assert_that(json_data_new).is_equal_to(self.knet_comm_conf)

        self.info("S3.修改参数为非法值（如增加空格，参数改为不可启动k-net的参数），重新安装配置文件")
        # 不同版本号之间修改其他参数
        self.knet_comm_conf["version"] = "0.0.9"
        self.knet_comm_conf["interface"]["ip"] = 1
        self.server_channel.knet_send_cmd(f"\rm -f {self.knet_conf_bak_path}")
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_sh_ctl_scripts("upgrade")

        self.info("E3.可正常安装")
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.查看配置文件生成情况")
        json_data_new = self.server_channel.knet_get_env_config(self.knet_conf_path)
        json_data_bak = self.server_channel.knet_get_env_config(self.knet_conf_bak_path)

        self.info("E4.配置文件正常生成，配置项参数为默认参数，且重新生成的.bak文件覆盖之前的bak文件，内容为配置的非法值")
        # bak文件为之前修改后下发的配置
        self.assert_that(json_data_bak).is_equal_to(self.knet_comm_conf)
        # 新文件仅更新了version
        self.knet_comm_conf["version"] = self.cur_version
        self.assert_that(json_data_new).is_equal_to(self.knet_comm_conf)

        self.info("S5.卸载 k-net包，有预期结果E5")
        ret = self.server_channel.knet_sh_ctl_scripts("uninstall")

        self.info("E5.可正常卸载")
        self.assert_that(ret).is_equal_to(0)

        self.info("S6.查看配置文件，有预期结果E6")
        self.server_channel.knet_send_cmd(f"ls {self.knet_conf_path}")
        conf_exists1 = self.server_channel.knet_recv_output()
        self.server_channel.knet_send_cmd(f"ls {self.knet_conf_bak_path}")
        conf_exists2 = self.server_channel.knet_recv_output()

        self.info("E6.配置文件和.bak文件都正常删除")
        self.assert_that(conf_exists1).contains("No such file")
        self.assert_that(conf_exists2).contains("No such file")

    def teardown_method(self):
        self.server_channel.knet_sh_ctl_scripts("install")
        self.server_channel.knet_channel_close()
        self.info("清理环境")
