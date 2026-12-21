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
from conftest import KnetLogTest


class TestKnetLog006(BaseTestCase):
    """
    description:日志小于2m不会转储，大于2m会进行转储
    test_case_name: 日志小于2m不会转储，大于2m会进行转储
    test_case_number: knet_log_006
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 2P2.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.配置日志为INFO级别 vim /etc/knet/knet.conf中的"log_level" 为debug
        S2.启动knet，对端进行redis打流，查看回显及日志结果
        S3.在日志小于2m时查看日志
        S4.使日志大于2m时查看日志
    results:
        E1.配置成功
        E2.启动正常
        E3.只有一个knet.log文件 无转储文件
        E4.有转储文件，kent.log文件大小小于2m
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 12
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.os:openEuler 2P2.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格为2u8g")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.redis_ip = self.server_channel.int_info.ip
        self.server_channel.knet_send_cmd(f"echo 0 > {self.server_channel.knet_log_path}")
        # 删除转储的文件
        self.server_channel.knet_send_cmd(f"rm -f {self.server_channel2.knet_log_abs_path}knet_comm.log.*")
        self.server_channel.knet_send_cmd("systemctl restart rsyslog")


    def test_knet_log_006(self):
        self.info("S1.配置日志为INFO级别 vim /etc/knet/knet.conf中的\"log_level\" 为debug")
        self.knet_comm_conf["common"]["log_level"] = "DEBUG"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动knet，对端进行redis打流，查看回显及日志结果")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E2.启动正常")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.在日志小于2m时查看日志")
        count = KnetLogTest.check_log_dump_file(self.server_channel2)
        ret = KnetLogTest.check_log_file_size(self.server_channel2)

        self.info("E3.只有一个knet.log文件 无转储文件")
        self.assert_that(count).is_equal_to(0)
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.使日志大于2m时查看日志")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1000)
        time.sleep(20)
        self.client_channel.knet_recv_output(wait_time=20)
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1000)
        time.sleep(20)
        count = KnetLogTest.check_log_dump_file(self.server_channel2)
        ret = KnetLogTest.check_log_file_size(self.server_channel2)

        self.info("E4.有转储文件，kent.log文件大小小于2m")
        self.assert_that(count).is_greater_than(0)
        self.assert_that(ret).is_equal_to(0)


    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()

