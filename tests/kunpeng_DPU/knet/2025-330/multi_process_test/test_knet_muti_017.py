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
import re


class TestKnetMuti017(BaseTestCase):
    """
    description:使能多进程的正常场景，配置绑核和实际使用一致
    test_case_name: 使能多进程的正常场景，配置绑核和实际使用一致
    test_case_number: knet_muti_017
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 22.03 sp4 ，x86 22.03sp1  网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.配置文件修改mode为1 使能多进程
        S2.启动knet主进程以及多个从进程
        S3.查看进程使用核
    results:
        E1.配置成功
        E2.启动正常
        E3.业务实际使用核和配置一致
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.os:openEuler 22.03 sp4 ，x86 22.03sp1  网卡：sp670/sp680 cpu：鲲鹏920")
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

        self.iperf3_ip = self.server_channel.int_info.ip
        self.iperf3_port = self.server_channel.redis_port

    def test_knet_muti_017(self):
        self.info("S1.配置文件修改mode为1 使能多进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["common"]["ctrl_vcpu_ids"] = [1]
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "0,2"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动knet主进程以及多个从进程")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port, back=True)
        self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port + 1, back=True)
        time.sleep(3)

        self.info("E2.启动正常")
        pids, _ = self.server_channel.get_process_pid("iperf3")
        self.assert_that(len(pids)).is_equal_to(2)

        self.info("S3.查看进程使用核")
        cores = [0, 2]
        for pid, core in zip(pids, cores):
            lcore = self.get_lcores_threads_by_pid(pid)
            self.info("E3.业务实际使用核和配置一致")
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

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill redis-server")
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
