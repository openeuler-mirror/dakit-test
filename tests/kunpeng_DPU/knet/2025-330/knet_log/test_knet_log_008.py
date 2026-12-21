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


class TestKnetLog008(BaseTestCase):
    """
    description:修改日志转储文件大小及规格，可正常生效
    test_case_name: 修改日志转储文件大小及规格，可正常生效
    test_case_number: knet_log_008
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 2P2.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.修改系统文件的转储规格和个数
        S2.重启rystemlog服务
        S3.查看kent的的转储规格和个数
    results:
        E1.修改成功
        E2.重启成功
        E3.日志文件的转测规格和个数对应修改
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

        # 转储配置文件路径
        self.knet_rsyslog_conf = "/etc/rsyslog.d/knet_rsyslog.conf"
        self.knet_logrotate_conf = "/etc/logrotate.d/knet"
        self.knet_log_size_byte = 2097152
        self.knet_log_size = "2048k"

    def test_knet_log_008(self):
        self.info("S1.修改系统文件的转储规格和个数")
        self.server_channel.knet_send_cmd(f"sudo sed -i 's/{self.knet_log_size_byte}/524288/g' {self.knet_rsyslog_conf}")
        self.server_channel.knet_recv_output()
        self.server_channel.knet_send_cmd(f"sudo sed -i 's/{self.knet_log_size}/512k/g' {self.knet_logrotate_conf}")
        self.server_channel.knet_recv_output()
        time.sleep(1)

        self.info("E1.修改成功")
        self.server_channel.knet_send_cmd(f"tail -n 30 {self.knet_rsyslog_conf}")
        result = self.server_channel.knet_recv_output(pure_output=True)
        self.assert_that(result).contains("524288")

        self.server_channel.knet_send_cmd(f"tail -n 30 {self.knet_logrotate_conf}")
        result = self.server_channel.knet_recv_output(pure_output=True)
        self.assert_that(result).contains("512k")

        self.info("S2.重启rystemlog服务")
        self.server_channel.knet_send_cmd("systemctl restart rsyslog")
        time.sleep(3)
        self.server_channel.knet_recv_output()
        self.server_channel.knet_send_cmd("systemctl status rsyslog | cat")
        ret = self.server_channel.knet_recv_output()

        self.info("E2.重启成功")
        self.assert_that(ret).contains("active (running)")

        self.info("S3.查看kent的的转储规格和个数")
        self.server_channel.knet_send_cmd(f"tail -n 30 {self.knet_rsyslog_conf}")
        result1 = self.server_channel.knet_recv_output(pure_output=True)

        self.server_channel.knet_send_cmd(f"tail -n 30 {self.knet_logrotate_conf}")
        result2 = self.server_channel.knet_recv_output(pure_output=True)

        self.info("E3.日志文件的转测规格和个数对应修改")
        self.assert_that(result1).contains("524288")
        self.assert_that(result2).contains("512k")

        # 测试实际转储
        self.knet_comm_conf["common"]["log_level"] = "DEBUG"
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)
        self.assert_that(ret).is_not_equal_to("")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, n=10000000)
        # 每秒检查一次文件, 大小不超过512k
        for i in range(10):
            time.sleep(1)
            ret = KnetLogTest.check_log_file_size(self.server_channel2, max_size=524288)
            self.assert_that(ret).is_equal_to(0)
        self.client_channel.knet_channel_stop_process()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_send_cmd(f"sudo sed -i 's/524288/{self.knet_log_size_byte}/g' {self.knet_rsyslog_conf}")
        self.server_channel2.knet_send_cmd(f"sudo sed -i 's/512k/{self.knet_log_size}/g' {self.knet_logrotate_conf}")
        self.server_channel2.knet_send_cmd("systemctl restart rsyslog")
        self.server_channel2.knet_channel_close()
