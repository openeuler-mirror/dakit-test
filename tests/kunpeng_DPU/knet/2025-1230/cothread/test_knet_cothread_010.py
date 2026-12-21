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
import os
import time
from lib.dpu.get_env import env


class TestKnetCothread010(BaseTestCase):
    """
    description:knet多核场景，bond场景下，开启cothread，业务启动成功
    test_case_name: knet多核场景，bond场景下，开启cothread，业务启动成功
    test_case_number: knet_cothread_010
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
        P3.配置用户态bond
    steps:
        S1.配置knet为单进程，mode为0，worker_num为4，cothread为1
        S2.接管后启动共线程demo服务：tperf_knetco -s -l <ip> -p <port> -n 4
        S3.客户端启动共线程demo打流：tperf_os -l <local_ip> -c <remote_ip> -p <remote_port> -n 4 -N 4 -m 4096 -t write -d 15 -i
    results:
        E1.配置成功
        E2.启动成功
        E3.可以正常打流
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 17
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.info("P3.配置用户态bond")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.tperf_knetco = os.path.join(self.server_channel.remote_items_path, "tperf_knetco")
        self.tperf_os = os.path.join(self.server_channel.remote_items_path, "tperf_os")

        self.server_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")
        self.client_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")

        # 配置用户态bond
        self.server_channel2.knet_get_self_int_info_by_pci(env.attr.get("server_pf1"))
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel2.int_info)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["user_bond_mode"] = 4
        self.knet_comm_conf["interface"]["bdf_nums"] = [self.server_channel.int_info.pci, self.server_channel2.int_info.pci]

        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 0
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_knet_cothread_010(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为4，cothread为1")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["common"]["cothread_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.接管后启动共线程demo服务：tperf_knetco -s -l <ip> -p <port> -n 4")
        cmd = f"taskset -c 8-15 {self.tperf_knetco} -s -l {self.ip} -p {self.port} -n 4"
        ret = self.server_channel.knet_channel_start_process(cmd, "Listening on")

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        # 等待lacp协商
        time.sleep(20)

        self.info("S3.客户端启动共线程demo打流：tperf_os -l <local_ip> -c <remote_ip> -p <remote_port> -n 4 -N 4 -m 4096 -t write -d 15 -i")
        self.client_channel.knet_send_cmd(f"{self.tperf_os} -l {self.client_channel.int_info.ip} -c {self.ip} -p {self.port} -n 4 -N 4 -m 4096 -t write -d 15 -i")

        self.info("E3.打流成功")
        ret = self.client_channel.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_tperf_performance(ret)
        self.assert_that(perf).is_greater_than(0)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_unbind_dpdk_port(self.server_channel2.int_info)
        # 等待bond链接失效
        time.sleep(60)
        self.server_channel.ping_remote(self.client_channel.int_info.ip)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
