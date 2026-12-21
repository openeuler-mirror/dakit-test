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
import copy
import re


class TestKnetMuti033(BaseTestCase):
    """
    description:使能多进程的正常场景，core_list_global正常配置验证
    test_case_name: 使能多进程的正常场景，core_list_global正常配置验证
    test_case_number: knet_muti_033
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.配置文件修改mod为1 使能多进程
        S2.配置core_list_global为多段 3-4,9（rx，tx，workid等配置正常为3）
        S3.启动主进程及从进程
        S4.配置core_list_global为多段 3,4,9（rx，tx，workid等配置正常为3）
        S5.启动主进程及从进程
    results:
        E1.配置正常
        E2.配置正常
        E3.可正常启动主进程及4个从进程，实际使用核为1,2,4,5
        E4.配置正常
        E5.可正常主进程及启动3个从进程，实际使用核为3,4,9
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格大于2u")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.log_path = self.server_channel.knet_log_path

        self.cpu_cores = self.server_channel.get_env_cpu_cores()
        if self.cpu_cores < 8:
            self.server_channel.knet_print_failed("cpu核数小于8，无法进行多进程测试")
            raise Exception

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

    def test_knet_muti_033(self):
        self.info("S1.配置文件修改mod为1 使能多进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置正常")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.配置core_list_global为多段 1-2,4-5（rx，tx，workid等配置正常为4）")
        cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
        cur_knet_conf["proto_stack"]["max_worker_num"] = 4
        cur_knet_conf["dpdk"]["core_list_global"] = "1-2,4-5"
        ret = self.server_channel.knet_set_config(cur_knet_conf)

        self.info("E2.配置正常")
        self.assert_that(ret).is_equal_to(0)

        self.info("S3.启动主进程及从进程，可正常主进程及启动4个从进程")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        self.start_redis(self.redis_port)
        self.start_redis(self.redis_port+1)
        self.start_redis(self.redis_port+2)
        self.start_redis(self.redis_port+3)
        time.sleep(3)

        self.info("E3.可正常启动主进程及4个从进程，实际使用核为1,2,4,5")
        pids, _ = self.server_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(4)
        cores = [1, 2, 4, 5]
        for pid, core in zip(pids, cores):
            lcore = self.get_lcores_threads_by_pid(pid)
            self.assert_that(lcore).is_equal_to(core)

        # 关闭进程
        self.server_channel.knet_send_cmd("pkill redis-server")
        time.sleep(2)
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        pids, _ = self.server_channel.get_process_pid("redis-server")
        self.assert_that(pids).is_empty()

        self.info("S4.配置core_list_global为多段 3,4,9（rx，tx，workid等配置正常为3）")
        cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
        cur_knet_conf["proto_stack"]["max_worker_num"] = 3
        cur_knet_conf["dpdk"]["core_list_global"] = "9,3-4"
        ret = self.server_channel.knet_set_config(cur_knet_conf)

        self.info("E4.配置正常")
        self.assert_that(ret).is_equal_to(0)

        self.info("S5.启动主进程及从进程")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        self.start_redis(self.redis_port)
        self.start_redis(self.redis_port+1)
        self.start_redis(self.redis_port+2)

        self.info("E5.可正常主进程及启动3个从进程，实际使用核为3,4,9")
        pids, _ = self.server_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(3)
        cores = [3, 4, 9]
        for pid, core in zip(pids, cores):
            lcore = self.get_lcores_threads_by_pid(pid)
            # 进程按顺序 1,2,4 绑核
            self.assert_that(lcore).is_equal_to(core)

    def get_lcores_threads_by_pid(self, pid):
        """
            查看redis进程下的lcore线程对应的核
        """
        self.server_channel.knet_send_cmd(f"ps -T -p {pid} -o comm= | grep lcore")
        ret = self.server_channel.knet_recv_output(pure_output=True)

        match = re.search("lcore-worker-(\d+)", ret)
        if match is None:
            # dpdk 23版本改成了 dpdk-worker0
            self.server_channel.knet_send_cmd(f"ps -T -p {pid} -o comm= | grep dpdk-worker")
            ret = self.server_channel.knet_recv_output(pure_output=True)
            match = re.search("dpdk-worker(\d+)", ret)
        self.assert_that(match).is_not_none()

        return int(match.group(1))

    def start_redis(self, port):
        cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --bind {self.redis_ip} --port {port} &"
        self.server_channel.knet_send_cmd(cmd)
        time.sleep(3)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill redis-server")
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
