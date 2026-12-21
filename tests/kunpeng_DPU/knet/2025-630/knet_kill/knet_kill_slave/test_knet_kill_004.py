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


class TestKnetKill004(BaseTestCase):
    """
    description:redis主从模式下，加knet劫持启动redis业务，收到SIGQUIT (3)信号
    test_case_name: redis主从模式下，加knet劫持启动redis业务，收到SIGQUIT (3)信号
    test_case_number: knet_kill_004
    version: 1.0
    author: TestMate
    preconditions:
        P1.已搭建好测试场景
        P2.虚机等网络相关已配置完成，可以ping通
        P3.k-net加速包等都配置完成
    steps:
        S1.knet多进程模式,redis在同一台虚机开启主从模式
        S2.打流时，加速主时，收到SIGQUIT (3)信号：Ctrl + \；kill -3 进程id；kill -SIGQUIT 进程id；pkill -SIGQUIT 进程名；pkill -3 进程名；pkill -3 -x 进程名
        S3.打流时，加速从时，收到SIGINT (2)信号：Ctrl + C；kill -2 进程id；kill -SIGINT 进程id；pkill -2 进程名；pkill -SIGINT 进程名
        S4.打流时，加速从时，收到SIGTERM (15)信号：pkill 进程名；pkill -15 进程名；kill -15 进程id；kill  进程id；killall -15 进程名；killall 进程名
    results:
        E1.启动成功
        E2.服务端和客户端成功断链，再次打流流量不通
        E3.服务端和客户端成功断链，再次打流流量不通
        E4.服务端和客户端成功断链，再次打流流量不通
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

        self.vm1_master = KnetChannel(self.vm1)
        self.vm1_slave = KnetChannel(self.vm1)
        self.vm1_channel2 = KnetChannel(self.vm1)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.vm1_master.int_info.ip
        self.slave_ip = self.vm1_slave.int_info.ip
        self.redis_port = self.vm1_master.redis_port
        self.slave_port = self.redis_port + 1

    def test_knet_kill_004(self):
        self.info("S1.knet多进程模式,redis在同一台虚机开启主从模式")
        self.knet_comm_conf = self.vm1_channel2.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        self.vm1_channel2.knet_set_config(self.knet_comm_conf)

        self.vm1_channel2.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        ret1 = self.vm1_master.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        slave_cmd = (f"LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --bind {self.slave_ip} --port {self.slave_port}"
                     f" --slaveof {self.redis_ip} {self.redis_port}")
        ret2 = self.vm1_slave.knet_channel_start_process(slave_cmd, expect_output="Finished with success", wait_time=10)

        self.info("E1.启动成功")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")
        pids, _ = self.vm1_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(2)

        self.info("S2.打流时，加速主时，收到SIGQUIT (3)信号：Ctrl + \；kill -3 进程id；kill -SIGQUIT 进程id；pkill -SIGQUIT 进程名；pkill -3 进程名；pkill -3 -x 进程名")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=10, redis_port=self.redis_port)
        time.sleep(3)
        self.vm1_channel2.knet_send_cmd(f"kill -3 {pids[0]}")
        time.sleep(2)

        self.info("E2.服务端和客户端成功断链，再次打流流量不通")
        ret = KnetKillMasterSlave.check_master_or_slave_down(True,
                                                             self.vm1_master,
                                                             self.vm1_slave,
                                                             self.client_channel,
                                                             self.redis_ip,
                                                             self.redis_port)
        self.assert_that(ret).is_equal_to(0)

        # 重启master,等待master与slave重新链接
        self.restart_master_or_slave(self.vm1_master, None)

        pids, _ = self.vm1_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(2)

        self.info("S3.打流时，加速从时，收到SIGINT (2)信号：Ctrl + C；kill -2 进程id；kill -SIGINT 进程id；pkill -2 进程名；pkill -SIGINT 进程名")
        # 第二次往从打流,然后杀掉从进程
        self.client_channel.knet_start_redis_benchmark(self.slave_ip, c=10, redis_port=self.slave_port)
        time.sleep(3)
        self.vm1_channel2.knet_send_cmd(f"kill -3 {pids[0]}")   # 主进程后起来,从进程变成了第一个
        time.sleep(2)

        self.info("E3.服务端和客户端成功断链，再次打流流量不通")
        ret = KnetKillMasterSlave.check_master_or_slave_down(False,
                                                             self.vm1_master,
                                                             self.vm1_slave,
                                                             self.client_channel,
                                                             self.slave_ip,
                                                             self.slave_port)
        self.assert_that(ret).is_equal_to(0)

        # 重启slave,等待master与slave重新链接
        self.restart_master_or_slave(None, self.vm1_slave)

        pids, _ = self.vm1_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(2)

        self.info("S4.打流时，加速从时，收到SIGTERM (15)信号：pkill 进程名；pkill -15 进程名；kill -15 进程id；kill  进程id；killall -15 进程名；killall 进程名")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=10, redis_port=self.redis_port)
        time.sleep(3)
        self.vm1_channel2.knet_send_cmd(f"kill -15 {pids[0]}")
        time.sleep(2)

        self.info("E4.服务端和客户端成功断链，再次打流流量不通")
        ret = KnetKillMasterSlave.check_master_or_slave_down(True,
                                                             self.vm1_master,
                                                             self.vm1_slave,
                                                             self.client_channel,
                                                             self.redis_ip,
                                                             self.redis_port)
        self.assert_that(ret).is_equal_to(0)

    def restart_master_or_slave(self, master: KnetChannel, slave: KnetChannel):
        if master:
            master.knet_recv_output()
            ret = master.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port, wait_time=10)
            self.assert_that(ret).is_not_equal_to("")
            self.assert_that(ret).contains(f"Synchronization with replica {self.slave_ip}:{self.slave_port} succeeded")
        elif slave:
            slave_cmd = (f"LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --bind {self.slave_ip} --port {self.slave_port}"
                         f" --slaveof {self.redis_ip} {self.redis_port}")
            self.vm1_slave.knet_recv_output()
            ret2 = self.vm1_slave.knet_channel_start_process(slave_cmd, expect_output="Master accepted a Partial Resynchronization", wait_time=10)
            self.assert_that(ret2).is_not_equal_to("")
            self.assert_that(ret2).contains("Master accepted a Partial Resynchronization")

    def teardown_method(self):
        self.vm1_master.knet_channel_stop_process()
        self.vm1_master.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.vm1_master.knet_set_config(self.vm1.knet_comm_conf)
        self.vm1_master.knet_channel_close()
        self.vm1_slave.knet_channel_close()
        self.vm1_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
