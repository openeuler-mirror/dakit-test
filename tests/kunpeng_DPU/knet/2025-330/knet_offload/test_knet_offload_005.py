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


class TestKnetOffload005(BaseTestCase):
    """
    description:vf直通 LRO使能，TSO同时使能
    test_case_name: vf直通 LRO使能，TSO同时使能
    test_case_number: knet_offload_005
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.knet配置文件中，设置开启checksum，设置LRO和TSO开关为开,有结果E1
        S2.设置mtu为最小值1500,iperf3客户端打流设置包长大小为4000，查看抓包情况,有结果E2
        S3.设置mtu为最小值1500,iperf3客户端打流设置包长大小为4000，反向打流，查看抓包情况,有结果E3
    results:
        E1.knet设置成功
        E2.抓包结果为含有比MTU值大的包
        E3.抓包结果为含有比MTU值大的包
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
        self.client_channel2 = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.ip = self.server_channel.int_info.ip
        self.port = 6379

        self.file_name = "knet_offload_005.pcap"

        self.client_channel.knet_send_cmd(f"ethtool -K {self.client_channel.int_info.logic} lro on")
        self.client_channel.knet_send_cmd(f"ethtool -K {self.client_channel.int_info.logic} tso on")

    def test_knet_offload_005(self):
        self.info("S1.knet配置文件中，设置开启checksum，设置LRO和TSO开关为开,有结果E1")
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["interface"]["mtu"] = 1500
        # 调大缓冲区，不然不会聚包
        self.knet_comm_conf["proto_stack"]["def_sendbuf"] = 1048576
        self.knet_comm_conf["proto_stack"]["def_recvbuf"] = 1048576
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.knet设置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.设置mtu为最小值1500,iperf3客户端打流设置包长大小为4000，查看抓包情况,有结果E2")
        # 启动iperf
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(3)

        # 在打流前先启动抓包进程
        file_name = self.server_channel2.knet_start_dumpcap(w=self.file_name)
        time.sleep(3)

        self.client_channel.knet_send_cmd(f"iperf3 -k 500 -l 1000 -c {self.ip} -p {self.port}")
        time.sleep(3)
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 1)

        self.server_channel2.knet_channel_stop_process()
        self.server_channel.knet_channel_stop_process()

        self.info("E2.抓包结果为含有比MTU值大的包")
        ret = self.check_pkt(self.server_channel2, file_name, f"dst {self.ip}", 1500)
        self.assert_that(ret).is_equal_to(0)


        self.info("S3.设置mtu为最小值1500,iperf3客户端打流设置包长大小为4000，反向打流，查看抓包情况,有结果E3")
        # 启动iperf
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(3)

        # 在打流前先启动抓包进程
        dump_path = self.client_channel2.test_path + "knet_offload_005.pcap"
        self.client_channel2.knet_send_cmd(f"tcpdump -i {self.client_channel.int_info.logic}  -w \"{dump_path}\"")
        time.sleep(3)

        self.client_channel.knet_send_cmd(f"iperf3 -k 500 -l 4000 -c {self.ip} -p {self.port} -R")
        time.sleep(3)
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 1)

        self.client_channel2.knet_channel_stop_process()
        self.server_channel.knet_channel_stop_process()

        self.info("E3.抓包结果为含有比MTU值大的包")
        ret = self.check_pkt(self.client_channel2, dump_path, f"dst {self.client_channel.int_info.ip}", 1500)
        self.assert_that(ret).is_equal_to(0)

    def check_pkt(self, channel: KnetChannel, file_name, str_filter, pkt_len):
        channel.knet_send_cmd(f"tcpdump -r {file_name} -n -vv -s 128 \"{str_filter}\" | tail -n 60")
        ret = channel.knet_recv_output(wait_time=5)

        match = re.findall("proto TCP \(6\), length (\d+)\)", ret)
        if match is None:
            KnetChannel.knet_print_failed("计算tcp分片报文失败: 解析报文失败")
            return -1
        for i in match:
            if int(i) > pkt_len:
                return 0
        KnetChannel.knet_print_failed("未找到有超出Pkt len的聚包")
        return -1

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_close()
        # 恢复1500 mtu
        self.client_channel.knet_send_cmd(f"ip link set mtu 1500 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        ret = self.client_channel.knet_recv_output()
        self.assert_that(ret).contains("mtu 1500")
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
