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
from conftest import KnetKillMasterSlave


class TestKnetKill009(BaseTestCase):
    """
    description:redis主从模式下，未打流收到SIGTERM (15)信号，redis进程中断
    test_case_name: redis主从模式下，未打流收到SIGTERM (15)信号，redis进程中断
    test_case_number: knet_kill_009
    version: 1.0
    author: TestMate
    preconditions:
        P1.已搭建好测试场景
        P2.虚机等网络相关已配置完成，可以ping通
        P3.k-net加速包等都配置完成
    steps:
        S1.redis单例模式下，加knet劫持启动redis业务
        S2.收到SIGTERM (15)信号：killall -15 进程名
        S3.开启lro，tso，checksum，反复启动redis，收到SIGTERM (15)信号：killall -15 进程名
    results:
        E1.启动成功
        E2.redis进程中断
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
        self.vm1, self.vm2, self.client = init_env

        self.vm1_channel = KnetChannel(self.vm1)
        self.vm1_channel2 = KnetChannel(self.vm1)
        self.vm2_channel = KnetChannel(self.vm2)
        self.vm2_channel2 = KnetChannel(self.vm2)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.vm1_channel.int_info.ip
        self.slave_ip = self.vm2_channel.int_info.ip
        self.redis_port = self.vm1_channel.redis_port
        self.log_path = self.vm1_channel.knet_log_path

    def test_knet_kill_009(self):
        self.info("S1.redis单例模式下，加knet劫持启动redis业务")
        ret1 = self.vm1_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        slave_cmd = (f"LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --bind {self.slave_ip} --port {self.redis_port}"
                     f" --slaveof {self.redis_ip} {self.redis_port}")
        ret2 = self.vm2_channel.knet_channel_start_process(slave_cmd, expect_output="Finished with success", wait_time=10)

        self.info("E1.启动成功")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")
        master_pids, _ = self.vm1_channel2.get_process_pid("redis-server")
        self.assert_that(len(master_pids)).is_equal_to(1)
        slave_pids, _ = self.vm2_channel2.get_process_pid("redis-server")
        self.assert_that(len(slave_pids)).is_equal_to(1)

        self.info("S2.收到SIGTERM (15)信号：killall -15 进程名")
        self.vm1_channel2.knet_send_cmd(f"kill -15 {master_pids[0]}")
        self.vm2_channel2.knet_send_cmd(f"kill -15 {slave_pids[0]}")
        time.sleep(2)

        self.info("E2.redis进程中断")
        master_pids, _ = self.vm1_channel2.get_process_pid("redis-server")
        self.assert_that(len(master_pids)).is_equal_to(0)
        slave_pids, _ = self.vm2_channel2.get_process_pid("redis-server")
        self.assert_that(len(slave_pids)).is_equal_to(0)

        self.info("S3.开启lro，tso，checksum，反复启动redis，收到SIGTERM (15)信号：killall -15 进程名")
        self.knet_comm_conf = self.vm1_channel.knet_comm_conf
        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.vm1_channel.knet_set_config(self.knet_comm_conf)

        self.knet_comm_conf2 = self.vm2_channel.knet_comm_conf
        self.knet_comm_conf2["hw_offload"]["lro"] = 1
        self.knet_comm_conf2["hw_offload"]["tso"] = 1
        self.knet_comm_conf2["hw_offload"]["tcp_checksum"] = 1
        self.vm2_channel.knet_set_config(self.knet_comm_conf2)

        # 重复启动关闭进程10次
        for i in range(10):
            self.vm1_channel.knet_send_cmd("")
            self.vm2_channel.knet_recv_output()
            ret1 = self.vm1_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
            ret2 = self.vm2_channel.knet_channel_start_process(slave_cmd, expect_output="Finished with success", wait_time=10)
            self.assert_that(ret1).is_not_equal_to("")
            self.assert_that(ret2).is_not_equal_to("")

            master_pids, _ = self.vm1_channel2.get_process_pid("redis-server")
            self.assert_that(len(master_pids)).is_equal_to(1)
            slave_pids, _ = self.vm2_channel2.get_process_pid("redis-server")
            self.assert_that(len(slave_pids)).is_equal_to(1)

            self.vm1_channel2.knet_send_cmd(f"kill -15 {master_pids[0]}")
            self.vm2_channel2.knet_send_cmd(f"kill -15 {slave_pids[0]}")
            time.sleep(2)

            master_pids, _ = self.vm1_channel2.get_process_pid("redis-server")
            self.assert_that(len(master_pids)).is_equal_to(0)
            slave_pids, _ = self.vm2_channel2.get_process_pid("redis-server")
            self.assert_that(len(slave_pids)).is_equal_to(0)

    def teardown_method(self):
        self.vm1_channel.knet_channel_close()
        self.vm1_channel2.knet_channel_close()
        self.vm2_channel.knet_channel_close()
        self.vm2_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
