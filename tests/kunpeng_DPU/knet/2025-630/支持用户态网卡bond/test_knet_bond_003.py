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
import os


class TestKnetBond003(BaseTestCase):
    """
    description:knet配置文件中，bdf_nums配置重复等错误，其余配置正常，iperf启动失败
    test_case_name: knet配置文件中，bdf_nums配置重复等错误，其余配置正常，iperf启动失败
    test_case_number: knet_bond_003
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_mode为1，mac配置正确，bdf_nums配置错误
        S2.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S3.bdf_num1配置错误，bdf_num2配置正确，加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S4.bdf_num2配置错误，bdf_num1配置正确，加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S5.bdf_num1写pf2的pci号，bdf_num2写pf1的pci号，加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S6.客户端iperf打流
        S7.中断iperf3进程，服务端配置文件中bond_mode为1，bdf_num1和bdf_num2配置为同一个pf的pci，mac配置正确，加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
    results:
        E1.配置成功
        E2.iperf启动失败，日志有错误提示
        E3.iperf启动失败，日志有错误提示
        E4.iperf启动失败，日志有错误提示
        E5.启动成功
        E6.打流成功，无断流
        E7.iperf启动失败，日志有错误提示
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.server, self.server2, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server2)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_knet_bond_003(self):
        self.info("S1.服务端配置文件中bond_mode为1，mac配置正确，bdf_nums配置错误")
        self.knet_comm_conf["interface"]["bdf_nums"] = ["0000:bd:00.0", "0000:bd:00.1"]
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, wait_time=10)

        self.info("E2.iperf启动失败，日志有错误提示")
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel2.knet_get_log_info()
        if "Nic get device id failed" not in log and "bifur_enable is not set 1 and bdf is not bind" not in log:
            self.assert_that(0).is_equal_to(1)

        self.info("S3.bdf_num1配置错误，bdf_num2配置正确，加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        self.knet_comm_conf["interface"]["bdf_nums"] = [self.server_channel.int_info.pci, "0000:bd:00.1"]
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, wait_time=10)

        self.info("E3.iperf启动失败，日志有错误提示")
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel2.knet_get_log_info()
        if "Nic get device id failed" not in log and "bifur_enable is not set 1 and bdf is not bind" not in log:
            self.assert_that(0).is_equal_to(1)

        self.info("S4.bdf_num2配置错误，bdf_num1配置正确，加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        self.knet_comm_conf["interface"]["bdf_nums"] = ["0000:bd:00.0", self.server_channel2.int_info.pci]
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, wait_time=10)

        self.info("E4.iperf启动失败，日志有错误提示")
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel2.knet_get_log_info()
        if "Nic get device id failed" not in log and "bifur_enable is not set 1 and bdf is not bind" not in log:
            self.assert_that(0).is_equal_to(1)

        self.info("S5.bdf_num1写pf2的pci号，bdf_num2写pf1的pci号，加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        self.knet_comm_conf["interface"]["bdf_nums"] = [self.server_channel2.int_info.pci, self.server_channel.int_info.pci]
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, wait_time=10)

        self.info("E5.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S6.客户端iperf打流")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=65535, processes=1)
        time.sleep(15)

        self.info("E6.打流成功，无断流")
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 1)
        self.assert_that(perf).is_greater_than(0)

        self.info("S7.中断iperf3进程，服务端配置文件中bond_mode为1，bdf_num1和bdf_num2配置为同一个pf的pci，mac配置正确，加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        self.server_channel.knet_channel_stop_process()
        time.sleep(2)
        self.knet_comm_conf["interface"]["bdf_nums"] = [self.server_channel.int_info.pci, self.server_channel.int_info.pci]
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, wait_time=10)

        self.info("E7.iperf启动失败，日志有错误提示")
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel2.knet_get_log_info()
        self.assert_that(log).contains("K-NET conf bdf_nums[1] cannot be the same as bdf_nums[0]")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
