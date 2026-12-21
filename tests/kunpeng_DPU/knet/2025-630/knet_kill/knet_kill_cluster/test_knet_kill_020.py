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
from conftest import KnetKillCluster


class TestKnetKill020(BaseTestCase):
    """
    description:集群模式下，服务端开启checksum,lro，tso，打流收到SIGINT (2)信号，redis进程中断
    test_case_name: 集群模式下，服务端开启checksum,lro，tso，打流收到SIGINT (2)信号，redis进程中断
    test_case_number: knet_kill_020
    version: 1.0
    author: TestMate
    preconditions:
        P1.已搭建好测试场景
        P2.虚机等网络相关已配置完成，可以ping通
        P3.k-net加速包等都配置完成
    steps:
        S1.redis集群模式下，一台主节点开启lro,tso，checksum,加knet劫持启动redis业务，有预期结果E1
        S2.收到SIGINT (2)信号：pkill -SIGINT 进程名，有预期结果E2
    results:
        E1.启动成功
        E2.redis进程正常中断
        E3.redis进程中断
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.已搭建好测试场景")
        self.info("P2.虚机等网络相关已配置完成，可以ping通")
        self.info("P3.k-net加速包等都配置完成")
        self.vm1, self.vm2, self.vm3, self.vm4, self.vm5, self.vm6, self.client = init_env

        self.vm1_channel = KnetChannel(self.vm1)
        self.client_channel = KnetChannel(self.client)

    def test_knet_kill_020(self):
        self.info("S1.redis集群模式下，一台主节点开启lro,tso，checksum,加knet劫持启动redis业务，有预期结果E1")
        for channel in (self.vm1, self.vm2, self.vm3, self.vm4, self.vm5, self.vm6):
            ret = self.client_channel.test_remote_tcp_port(channel.int_info.ip, channel.redis_port)
            self.info("E1.启动成功")
            self.assert_that(ret).is_equal_to(0)

        # 先退出vm1进程再修改配置启动
        self.vm1_channel.knet_send_cmd("pkill -2 redis-server")
        time.sleep(2)
        pids, _ = self.vm1_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(0)

        knet_comm_conf = self.vm1_channel.knet_comm_conf
        knet_comm_conf["hw_offload"]["lro"] = 1
        knet_comm_conf["hw_offload"]["tso"] = 1
        knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.vm1_channel.knet_set_config(knet_comm_conf)

        ret = KnetKillCluster.start_redis_master(self.vm1)

        self.info("E2.启动成功")
        self.assert_that(ret).is_equal_to(0)
        pids, _ = self.vm1_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)
        channel.redis_pid = pids[0]

        self.info("S2.收到SIGINT (2)信号：pkill -SIGINT 进程名，有预期结果E3")
        self.vm1_channel.knet_send_cmd("pkill -2 redis-server")
        time.sleep(2)

        self.info("E3.redis进程中断")
        pids, _ = self.vm1_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(0)

        KnetKillCluster.start_redis_master(self.vm1)

    def teardown_method(self):
        pids, _ = self.vm1_channel.get_process_pid("redis-server")
        if len(pids) == 0:
            KnetKillCluster.start_redis_master(self.vm1)

        self.vm1_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
