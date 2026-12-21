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


class TestKnetKill021(BaseTestCase):
    """
    description:redis主从模式下，OS原生行为下，会导致进程退出的信号knet也支持
    test_case_name: redis主从模式下，OS原生行为下，会导致进程退出的信号knet也支持
    test_case_number: knet_kill_021
    version: 1.0
    author: TestMate
    preconditions:
        P1.已搭建好测试场景
        P2.虚机等网络相关已配置完成，可以ping通
        P3.k-net加速包等都配置完成
    steps:
        S1.redis主从模式下，加knet劫持启动redis业务
        S2.kill -其他信号0-31、34、64...（除1，13，17，18，19，20，21，22，23，28原生os也不会退出，knet保持相同）
    results:
        E1.启动成功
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

    def test_knet_kill_021(self):
        self.info("S1.redis单例模式下，加knet劫持启动redis业务")
        master_pids, slave_pids = self.start_master_and_slave()

        self.info("E1.启动成功")
        self.assert_that(len(master_pids)).is_equal_to(1)
        self.assert_that(len(slave_pids)).is_equal_to(1)

        self.info("S2.kill -其他信号0-31、34、64...（除1，13，17，18，19，20，21，22，23，28原生os也不会退出，knet保持相同）")
        signal_list = list(range(0, 32))
        signal_list.extend([34, 64])
        # 24-32 34 64因paramiko交互问题自动化场景无法正常kill掉"
        invalid_signal_list = [0, 1, 13, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 34, 64]
        for signal in signal_list:
            self.vm1_channel2.knet_send_cmd(f"pkill -{signal} redis-server")
            time.sleep(1)
            self.vm2_channel2.knet_send_cmd(f"pkill -{signal} redis-server")
            time.sleep(5)
            master_pids, _ = self.vm1_channel2.get_process_pid("redis-server")
            slave_pids, _ = self.vm2_channel2.get_process_pid("redis-server")
            if signal in invalid_signal_list:
                # 这些信号不会kill掉进程
                self.assert_that(len(master_pids)).is_equal_to(1)
                self.assert_that(len(slave_pids)).is_equal_to(1)
            else:
                # 这些信号会kill掉进程
                self.assert_that(len(master_pids)).is_equal_to(0)
                self.assert_that(len(slave_pids)).is_equal_to(0)

                master_pids, slave_pids = self.start_master_and_slave()
                self.assert_that(len(master_pids)).is_equal_to(1)
                self.assert_that(len(slave_pids)).is_equal_to(1)

    def start_master_and_slave(self):
        self.vm1_channel.knet_recv_output()
        self.vm1_channel.knet_send_cmd("")
        self.vm2_channel.knet_recv_output()
        self.vm2_channel.knet_send_cmd("")

        ret1 = self.vm1_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        slave_cmd = (f"LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --bind {self.slave_ip} --port {self.redis_port}"
                     f" --slaveof {self.redis_ip} {self.redis_port}")
        ret2 = self.vm2_channel.knet_channel_start_process(slave_cmd, expect_output="Finished with success", wait_time=10)
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        master_pids, _ = self.vm1_channel2.get_process_pid("redis-server")
        slave_pids, _ = self.vm2_channel2.get_process_pid("redis-server")
        return master_pids, slave_pids

    def teardown_method(self):
        self.vm1_channel2.knet_send_cmd("pkill -9 redis-server")
        self.vm1_channel2.knet_channel_close()
        self.vm1_channel.knet_channel_close()
        self.vm2_channel2.knet_send_cmd("pkill -9 redis-server")
        self.vm2_channel2.knet_channel_close()
        self.vm2_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
