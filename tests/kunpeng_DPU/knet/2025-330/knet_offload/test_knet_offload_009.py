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
import os


class TestKnetOffload009(BaseTestCase):
    """
    description:使能checksum+LRO+TSO+零拷贝
    test_case_name: 使能checksum+LRO+TSO+零拷贝
    test_case_number: knet_offload_009
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.knet配置文件中，设置LRO，TSO，零拷贝和checksum开关为开，mtu设置3000,有预期结果E1
        S2.启动knet+tperf,有预期结果E2
        S3.另起一窗口启动抓包工具用tperf客户端打流,有预期结果E3
        S4.进行反向打流，查看客户端的抓包,有预期结果E4
    results:
        E1.设置成功
        E2.启动成功
        E3.抓包结果有超过mtu值的包，抓包观察checksum，卸载了报文后checksum为错误值，服务端往客户端有超过mtu值的大包
        E4.服务端往客户端有超过mtu值的大包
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
        self.client_ip = self.client_channel.int_info.ip
        self.port = 6379

        self.tperf_knetzcopy = os.path.join(self.server_channel.remote_items_path, "tperf_knetzcopy")
        self.tperf_os = os.path.join(self.server_channel.remote_items_path, "tperf_os")

        self.file_name = "knet_offload_009.pcap"

    def test_knet_offload_009(self):
        self.info("S1.knet配置文件中，设置LRO，TSO，零拷贝和checksum开关为开，mtu设置3000,有预期结果E1")
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["interface"]["mtu"] = 3000
        self.knet_comm_conf["common"]["zcopy_enable"] = 1
        # 配置以下配置项不然零拷贝起不来
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 1204800
        self.knet_comm_conf["proto_stack"]["def_sendbuf"] = 1048576
        self.knet_comm_conf["proto_stack"]["def_recvbuf"] = 1048576
        self.knet_comm_conf["proto_stack"]["zcopy_sge_len"] = 4096
        self.knet_comm_conf["proto_stack"]["zcopy_sge_num"] = 1048576

        self.knet_comm_conf["dpdk"]["tx_cache_size"] = 1024
        self.knet_comm_conf["dpdk"]["rx_cache_size"] = 1024
        self.knet_comm_conf["dpdk"]["socket_mem"] = "--socket-mem=4096"
        self.knet_comm_conf["dpdk"]["socket_limit"] = "--socket-limit=4096"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.设置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动knet+tperf,有预期结果E2")
        server_cmd = (f"{self.tperf_knetzcopy} -s -l {self.ip} -p {self.port} -n 1 -S 1")
        ret = self.server_channel.knet_channel_start_process(server_cmd, f"Listening on {self.ip}:{self.port}")

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.另起一窗口启动抓包工具用tperf客户端打流,有预期结果E3")
        file_name = self.server_channel2.knet_start_dumpcap(w=self.file_name)
        time.sleep(3)

        client_cmd = (f"{self.tperf_os} -l {self.client_ip} -c {self.ip} -p {self.port} -m 1000 -n 1 -N 1 -S 1 -t write -d 10")
        self.client_channel.knet_send_cmd(client_cmd)
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_tperf_performance(ret, "write")
        self.assert_that(perf).is_greater_than(0)

        self.info("E3.抓包结果有超过mtu值的包，抓包观察checksum，卸载了报文后checksum为错误值，服务端往客户端有超过mtu值的大包")
        self.server_channel2.knet_channel_stop_process()
        ret = self.check_pkt(self.server_channel2, file_name, f"dst {self.ip}", 3000)
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.进行反向打流，查看客户端的抓包,有预期结果E4")
        dump_path = self.client_channel2.test_path + self.file_name
        self.client_channel2.knet_send_cmd(f"tcpdump -i {self.client_channel.int_info.logic}  -w \"{dump_path}\"")
        time.sleep(3)

        client_cmd = (f"{self.tperf_os} -l {self.client_ip} -c {self.ip} -p {self.port} -m 1000 -n 1 -N 1 -S 1 -t read -d 10")
        self.client_channel.knet_send_cmd(client_cmd)
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_tperf_performance(ret, "read")
        self.assert_that(perf).is_greater_than(0)

        self.info("E4.服务端往客户端有超过mtu值的大包")
        self.client_channel2.knet_channel_stop_process()
        ret = self.check_pkt(self.client_channel2, file_name, f"dst {self.client_ip}", 3000)
        self.assert_that(ret).is_equal_to(0)

    def check_pkt(self, channel: KnetChannel, file_name, str_filter, pkt_len):
        channel.knet_send_cmd(f"tcpdump -r {file_name} -n -vv \"{str_filter}\" | tail -n 60")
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
        self.client_channel.knet_channel_stop_process()
        self.client_channel.knet_send_cmd(f"ip link set mtu 1500 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        ret = self.client_channel.knet_recv_output()
        self.assert_that(ret).contains("mtu 1500")
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
