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


class TestKnetOffload006(BaseTestCase):
    """
    description:vf直通 TSO不使能 抓包
    test_case_name: vf直通 TSO不使能 抓包
    test_case_number: knet_offload_006
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.knet配置文件中，设置开启checksum，设置TSO为不使能，有结果E1
        S2.设置mtu为3000，启动iperf3客户端打流设置包长大小为6000，查看抓包情况，有结果E2
        S3.设置mtu为2000，启动iperf3客户端打流设置包长大小为6000，查看抓包情况，有结果E3
    results:
        E1.knet设置成功
        E2.抓包结果为按照mtu切片
        E3.抓包结果为按照mtu切片
    tags:
        - pistar
    status: enable
    modify_records:
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境cpu为920型号，网卡为sp670/680")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格为2u8g")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.ip = self.server_channel.int_info.ip
        self.port = 6379

        self.file_name = "knet_offload_006.pcap"

    def test_knet_offload_006(self):
        self.info("S1.knet配置文件中，设置开启checksum，设置TSO为不使能，有结果E1")
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 0
        self.knet_comm_conf["hw_offload"]["tso"] = 0
        self.knet_comm_conf["hw_offload"]["lro"] = 0
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置正常，启动knet正确")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.设置mtu为3000，启动iperf3客户端打流设置包长大小为6000，查看抓包情况，有结果E2")
        self.knet_comm_conf["interface"]["mtu"] = 3000
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        # 客户端也需要配置相同大小mtu
        self.client_channel.knet_send_cmd(f"ip link set mtu 3000 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        ret = self.client_channel.knet_recv_output()
        self.assert_that(ret).contains("mtu 3000")

        # 启动iperf
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(3)

        # 在打流前先启动抓包进程
        file_name = self.server_channel2.knet_start_dumpcap(w=self.file_name)
        time.sleep(3)

        self.client_channel.knet_send_cmd(f"iperf3 -k 100 -l 6000 -c {self.ip} -p {self.port}")
        time.sleep(3)
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 1)

        self.server_channel2.knet_channel_stop_process()
        self.server_channel.knet_channel_stop_process()

        self.info("E2.协议栈抓包包长为3000")
        ret = self.check_pkt(self.server_channel2, file_name, f"dst {self.ip}", 3000)
        self.assert_that(ret).is_equal_to(0)



        self.info("S3.设置mtu为2000，启动iperf3客户端打流设置包长大小为6000，查看抓包情况，有结果E3")
        self.knet_comm_conf["interface"]["mtu"] = 2000
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        # 客户端也需要配置相同大小mtu
        self.client_channel.knet_send_cmd(f"ip link set mtu 2000 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        ret = self.client_channel.knet_recv_output()
        self.assert_that(ret).contains("mtu 2000")

        # 启动iperf
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(3)

        # 在打流前先启动抓包进程
        file_name = self.server_channel2.knet_start_dumpcap(w=self.file_name)
        time.sleep(3)

        self.client_channel.knet_send_cmd(f"iperf3 -k 100 -l 6000 -c {self.ip} -p {self.port}")
        time.sleep(3)
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 1)

        self.server_channel2.knet_channel_stop_process()
        self.server_channel.knet_channel_stop_process()

        self.info("E3.协议栈抓包包长为2000")
        ret = self.check_pkt(self.server_channel2, file_name, f"dst {self.ip}", 2000)
        self.assert_that(ret).is_equal_to(0)

    def check_pkt(self, channel: KnetChannel, file_name, str_filter, mtu):
        channel.knet_send_cmd(f"tcpdump -r {file_name} -n -vv \"{str_filter}\" | tail -n 60")
        ret = channel.knet_recv_output(wait_time=5)

        match = re.findall("proto TCP \(6\), length (\d+)\)", ret)
        if match is None:
            KnetChannel.knet_print_failed("计算tcp分片报文失败: 解析报文失败")
            return -1
        for i in match:
            if int(i) > mtu:
                KnetChannel.knet_print_failed("计算tcp分片报文失败: 报文大于mtu")
                return -1
        return 0

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_close()
        # 恢复1500 mtu
        self.client_channel.knet_send_cmd(f"ip link set mtu 1500 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        ret = self.client_channel.knet_recv_output()
        self.assert_that(ret).contains("mtu 1500")
        self.client_channel.knet_channel_close()
