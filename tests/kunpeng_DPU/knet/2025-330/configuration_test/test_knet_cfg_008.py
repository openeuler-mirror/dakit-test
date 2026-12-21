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


class TestKnetCfg008(BaseTestCase):
    """
    description:配置文件k-net被删除，权限被修改等情况
    test_case_name: 配置文件k-net被删除，权限被修改等情况
    test_case_number: k-net_cfg_008
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.删除配置文件，并重启redis服务，查看结果
        S2.修改配置文件权限属主等操作，重启redis服务，查看结果
    results:
        E1.日志报错，redis启动失败
        E2.日志报错，redis启动失败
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
        self.server_channel_cap = KnetChannel(self.server, user="cap")
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.knet_conf_path = self.server_channel.knet_conf_path
        self.knet_log_path = self.server_channel.knet_log_path
        self.redis_conf = self.server_channel.redis_conf
        self.knet_comm_conf = self.server_channel.knet_comm_conf

        self.server_channel.knet_send_cmd(f"\cp -f {self.knet_conf_path} {self.knet_conf_path}.bak")

        self.server_channel_cap.knet_init_common_user(self.server_channel_cap.int_info.pci)

    def test_knet_cfg_008(self):
        self.info("S1.删除配置文件，并重启redis服务，查看结果")
        self.server_channel.knet_send_cmd(f"\\rm -f {self.knet_conf_path}")
        self.server_channel.knet_send_cmd(f"ls {self.knet_conf_path}")
        ret = self.server_channel.knet_recv_output(pure_output=True)
        self.assert_that(ret).contains("No such file")

        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E1.日志报错，redis启动失败")
        self.assert_that(ret).is_equal_to("")

        self.server_channel.knet_send_cmd(f"tail -n 20 {self.knet_log_path}")
        ret = self.server_channel.knet_recv_output()
        self.assert_that(ret).contains("ERR")
        self.assert_that(ret).contains("Open K-NET conf file failed, errno 2")

        self.info("S2.修改配置文件权限属主等操作，重启redis服务，查看结果")
        self.server_channel.knet_send_cmd(f"cp {self.knet_conf_path}.bak {self.knet_conf_path}")
        # 配置普通用户
        self.knet_comm_conf["dpdk"]["huge_dir"] = "--huge-dir=/home/cap/hugepages"
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd(f"chmod 600 {self.knet_conf_path}")
        self.server_channel.knet_recv_output()
        ret = self.server_channel_cap.knet_start_redis_server(self.redis_ip)

        self.info("E2.日志报错，redis启动失败")
        self.assert_that(ret).is_equal_to("")

        self.server_channel.knet_send_cmd(f"tail -n 20 {self.knet_log_path}")
        ret = self.server_channel.knet_recv_output()
        self.assert_that(ret).contains("ERR")
        self.assert_that(ret).contains("Open K-NET conf file failed, errno 13")

    def teardown_method(self):
        self.server_channel_cap.knet_channel_close()
        self.server_channel.knet_send_cmd(f"\\mv -f {self.knet_conf_path}.bak {self.knet_conf_path}")
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
