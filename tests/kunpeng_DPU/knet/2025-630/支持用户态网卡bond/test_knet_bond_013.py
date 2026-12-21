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
from conftest import knetUserBond


class TestKnetBond013(BaseTestCase):
    """
    description:knet配置文件中，bond配置正常，打大于mtu的包会分片，支持tcp场景大包分片
    test_case_name: knet配置文件中，bond配置正常，打大于mtu的包会分片，支持tcp场景大包分片
    test_case_number: knet_bond_013
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_enable为1，bdf_nums，mac配置为pf1的mac，mtu值为3000
        S2.server端，使用k-net加速启动一个redis进程，并启动抓包 python3 knetdfx.py --dump -i 0000:06:00.0 -c 100 -w a.pcap -f "tcp"
        S3.对端启动redis打大包 redis-benchmark -p 6379 -c 1 -n 10 -d 5000 -r 1 -t set -h 192.168.133.100（对端ip）
        S4.保存抓包文件 并使用wireshark查看是否分片
        S5.server端，使用k-net加速启动一个iperf3进程，并启动抓包 python3 knetdfx.py --dump -i 0000:06:00.0 -c 100 -w b.pcap -f "tcp"
        S6.对端启动redis打tcp大包 iperf3 -k 10 -l 5000 -c 192.168.133.100（对端ip）
        S7.保存抓包文件 并使用wireshark查看是否分片
    results:
        E1.配置成功
        E2.redis+kent启动成功，抓包成功
        E3.打流成功
        E4.抓包查看到大包分片
        E5.iperf3+knet启动成功，抓包成功
        E6.打流成功
        E7.抓包查看到大包分片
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

        # 配置客户端mtu 3000
        self.client_channel.knet_send_cmd(f"ip link set mtu 3000 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        ret = self.client_channel.knet_recv_output()
        if "mtu 3000" not in ret:
            KnetChannel.knet_print_failed("配置客户端mtu失败!")
            self.assert_that(1).is_equal_to(0)
        self.client_channel.knet_set_temp_port(self.client_channel.int_info)
        self.client_channel.knet_send_cmd("ip a")
        self.client_channel.knet_recv_output()

    def test_knet_bond_013(self):
        self.info("S1.服务端配置文件中bond_enable为1，bdf_nums，mac配置为pf1的mac，mtu值为3000")
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["mac"] = self.server_channel.int_info.mac
        self.knet_comm_conf["interface"]["mtu"] = 3000
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server端，使用k-net加速启动一个redis进程，并启动抓包 python3 knetdfx.py --dump -i 0000:06:00.0 -c 100 -w a.pcap -f \"tcp\"")
        ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port, wait_time=10)

        self.info("E2.redis+kent启动成功，抓包成功")
        self.assert_that(ret).is_not_equal_to("")
        # 等待lacp协商
        time.sleep(60)

        # 测试大于1500的包长能否ping通
        self.client_channel.knet_send_cmd(f"ping -c 3 -M do -s 2000 {self.ip}")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        self.assert_that(ret).contains("0% packet loss")
        self.assert_that(ret).does_not_contain("100% packet loss")

        # 开启抓包
        file_name = self.server_channel2.knet_start_dumpcap(w="knet_bond_013_redis.pcap")

        self.info("S3.对端启动redis打大包 redis-benchmark -p 6379 -c 1 -n 10 -d 5000 -r 1 -t set -h 192.168.133.100（对端ip）")
        self.client_channel.knet_send_cmd(f"redis-benchmark -p {self.port} -h {self.ip} -c 1 -n 10 -d 5000 -r 1 -t set -q")

        self.info("E3.打流成功")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(1000)

        self.info("S4.保存抓包文件 并使用wireshark查看是否分片")
        self.server_channel2.knet_channel_stop_process()
        time.sleep(2)
        ret = knetUserBond.check_packets_segment(self.server_channel2, file_name, "tcp", 3000, "tcp", pktlen=5000)

        self.info("E4.抓包查看到大包分片")
        self.assert_that(ret).is_equal_to(0)

        self.info("S5.server端，使用k-net加速启动一个iperf3进程，并启动抓包 python3 knetdfx.py --dump -i 0000:06:00.0 -c 100 -w b.pcap -f \"tcp\"")
        self.server_channel.knet_channel_stop_process()
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, wait_time=10)

        self.info("E5.iperf3+knet启动成功，抓包成功")
        self.assert_that(ret).is_not_equal_to("")
        # 开启抓包
        file_name = self.server_channel2.knet_start_dumpcap(w="knet_bond_013_iperf.pcap")

        self.info("S6.对端启动redis打tcp大包 iperf3 -k 10 -l 5000 -c 192.168.133.100（对端ip）")
        self.client_channel.knet_send_cmd(f"iperf3 -c {self.ip} -p {self.port} -k 10 -l 5000")

        self.info("E6.打流成功")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_iperf3_performance(ret, p=1)
        self.assert_that(perf).is_greater_than(0)

        self.info("S7.保存抓包文件 并使用wireshark查看是否分片")
        self.server_channel2.knet_channel_stop_process()
        time.sleep(2)
        ret = knetUserBond.check_packets_segment(self.server_channel2, file_name, "tcp", 3000, "tcp", pktlen=5000)

        self.info("E7.抓包查看到大包分片")
        self.assert_that(ret).is_equal_to(0)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_send_cmd(f"ip link set mtu 1500 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        ret = self.client_channel.knet_recv_output()
        if "mtu 1500" not in ret:
            KnetChannel.knet_print_failed("恢复客户端mtu失败!")
        self.client_channel.knet_set_temp_port(self.client_channel.int_info)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()

