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
import re
import time


class TestKnetCfg017(BaseTestCase):
    """
    description:配置k-net的配置文件中的dpdk参数错误，knet启动失败
    test_case_name: 配置k-net的配置文件中的dpdk参数错误，knet启动失败
    test_case_number: k-net_cfg_017
    version: 1.0
    author: TestMate
    preconditions:
        P1.k-net包已部署，环境已ready
        P2.当前环境已安装过k-net包
    steps:
        S1.配置knet中的 dpdk参数中mem大于环境可分配大页总量
        S2.启动knet，查看结果
        S3.配置网卡驱动为错误值
        S4.启动knet，查看结果
    results:
        E1.配置成功
        E2.启动失败
        E3.配置成功
        E4.启动失败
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
        self.knet_log_path = self.server_channel.knet_log_path
        self.redis_ip = self.server_channel.int_info.ip

        self.server_channel.knet_send_cmd(f"echo 0 > {self.knet_log_path}")
        time.sleep(2)
        self.server_channel.knet_send_cmd("systemctl restart rsyslog")

    def test_knet_cfg_017(self):
        self.info("S1.配置knet中的 dpdk参数中mem大于环境可分配大页总量")
        cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
        # 获取当前环境挂载的大页大小
        self.server_channel.knet_send_cmd("mount | grep /dev/hugepages")
        buff = self.server_channel.knet_recv_output(pure_output=True)
        # 一般环境挂载的大页单位都是M
        huge_size = re.search("pagesize=(\d+)M", buff)
        self.assert_that(huge_size).is_not_none()
        huge_size = int(huge_size.group(1))
        huge_size_kb = huge_size * 1024

        # 获取当前环境大页剩余总量
        cmd = f"cat /sys/devices/system/node/node0/hugepages/hugepages-{huge_size_kb}kB/free_hugepages"
        self.server_channel.knet_send_cmd(cmd)
        free_hugepage = int(self.server_channel.knet_recv_output(pure_output=True))

        # 配置的内存大小为当前环境可分配大页总量 + 100
        huge = (free_hugepage + 100) * 1024
        cur_knet_conf["dpdk"]["socket_mem"] = f"--socket-mem={huge}"

        self.info("E1.配置成功")
        ret = self.server_channel.knet_set_config(cur_knet_conf)
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动knet，查看结果")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E2.启动失败")
        self.assert_that(ret).is_equal_to("")
        log_output = self.server_channel.knet_get_log_info()
        self.assert_that(log_output).contains("ERR")
        self.assert_that(log_output).contains("Not enough memory available on socket 0")

        self.info("S3.配置网卡驱动为错误值")
        cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
        cur_knet_conf["dpdk"]["external_driver"] = "-dlibrte_net_sp6"

        self.info("E3.配置成功")
        ret = self.server_channel.knet_set_config(cur_knet_conf)
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.启动knet，查看结果")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E4.启动失败")
        self.assert_that(ret).is_equal_to("")
        log_output = self.server_channel.knet_get_log_info()
        self.assert_that(log_output).contains("ERR")
        self.assert_that(log_output).contains("cJSON get value dpdk:external_driver failed")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.info("清理环境")
