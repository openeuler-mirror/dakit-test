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


class TestKnetMuti014(BaseTestCase):
    """
    description:使能多进程的正常场景，可正常使能lro，tso，checksum，零拷贝等特性
    test_case_name: 使能多进程的正常场景，可正常使能lro，tso，checksum，零拷贝等特性
    test_case_number: knet_muti_014
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 22.03 sp4 ，x86 22.03sp1   网卡：sp670/sp680 cpu：鲲鹏920，x86
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.配置文件修改mode为1 使能多进程
        S2.不使能lro,tso情况下,iperf3抓包打流小包64,出入方向都打
        S3.不使能lro,tso情况下,抓包打流大包64000,出入方向都打
        S4.使能lro,tso情况下,抓包打流小包64,出入方向都打
        S5.使能lro,tso情况下,抓包打流大包64000,出入方向都打
    results:
        E1.配置成功
        E2.打流正常,抓包显示出入方向的报文大小不超过一个mtu
        E3.打流正常,抓包显示出入方向的报文大小不超过一个mtu
        E4.打流正常,抓包显示出入方向的报文大小超过一个mtu
        E5.打流正常,抓包显示出入方向的报文大小超过一个mtu，且大包情况下入方向性能高于没开lro的情况
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.os:openEuler 22.03 sp4 ，x86 22.03sp1   网卡：sp670/sp680 cpu：鲲鹏920，x86")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格大于2u")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.server_channel3 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.iperf3_ip = self.server_channel.int_info.ip
        self.iperf3_port = self.server_channel.redis_port

        self.client_ip = self.client_channel.int_info.ip

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.client_task_set = f"{numa_min}-{numa_max}"
        self.client_interface = self.client_channel.int_info.logic

        numa_min = self.server_channel.int_info.numaMin
        numa_max = self.server_channel.int_info.numaMax
        self.ser_task_set = f"{numa_min}-{numa_max}"

    def test_knet_muti_014(self):
        self.info("S1.配置文件修改mode为1 使能多进程")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 100000
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["proto_stack"]["def_sendbuf"] = 10485760
        self.knet_comm_conf["proto_stack"]["def_recvbuf"] = 10485760
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"

        self.knet_comm_conf["hw_offload"]["lro"] = 0
        self.knet_comm_conf["hw_offload"]["tso"] = 0
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 0
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)


        self.info("S2.不使能lro,tso情况下,iperf3抓包打流小包64,出入方向都打")
        no_lro_64, no_lro_64_r, _ = self.start_benchmark_and_dumpcap(64,
                                                                  "knet_muti_014_64.pcap",
                                                                  "knet_muti_014_64_r.pcap")

        self.info("E2.打流正常,抓包显示出入方向的报文大小不超过一个mtu")
        self.server_channel3.knet_send_cmd(f"tcpdump -r {no_lro_64} | tail -60")
        ret = self.server_channel3.knet_recv_output(wait_time=10)
        match = re.findall("IP truncated-ip - (\d+) bytes missing!", ret)
        self.assert_that(match).is_not_none()
        # 所有报文包长都小于mtu
        self.assert_that(all(int(x) <= 1448 for x in match)).is_true()

        self.server_channel3.knet_send_cmd(f"tcpdump -r {no_lro_64_r} | tail -60")
        ret = self.server_channel3.knet_recv_output(wait_time=10)
        match = re.findall("IP truncated-ip - (\d+) bytes missing!", ret)
        self.assert_that(match).is_not_none()
        self.assert_that(all(int(x) <= 1448 for x in match)).is_true()


        self.info("S3.不使能lro,tso情况下,抓包打流大包64000,出入方向都打")
        no_lro_64000, no_lro_64000_r, perf_no_lro = self.start_benchmark_and_dumpcap(64000, 
                                                                        "knet_muti_014_64000.pcap", 
                                                                        "knet_muti_014_64000_r.pcap")

        self.info("E3.打流正常,抓包显示出入方向的报文大小不超过一个mtu")
        self.server_channel3.knet_send_cmd(f"tcpdump -r {no_lro_64000} | tail -60")
        ret = self.server_channel3.knet_recv_output(wait_time=15)
        match = re.findall("IP truncated-ip - (\d+) bytes missing!", ret)
        self.assert_that(match).is_not_none()
        self.assert_that(all(int(x) <= 1448 for x in match)).is_true()

        self.server_channel3.knet_send_cmd(f"tcpdump -r {no_lro_64000_r} | tail -60")
        ret = self.server_channel3.knet_recv_output(wait_time=15)
        match = re.findall("IP truncated-ip - (\d+) bytes missing!", ret)
        self.assert_that(match).is_not_none()
        self.assert_that(all(int(x) <= 1448 for x in match)).is_true()


        self.info("S4.使能lro,tso情况下,抓包打流小包64,出入方向都打")
        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.client_channel.knet_send_cmd(f"ethtool -K {self.client_interface} lro on")
        self.client_channel.knet_send_cmd(f"ethtool -K {self.client_interface} tso on")
        self.client_channel.knet_send_cmd(f"ethtool -K {self.client_interface} rx on")
        self.client_channel.knet_send_cmd(f"ethtool -K {self.client_interface} tx on")

        lro_64, lro_64_r, _ = self.start_benchmark_and_dumpcap(64, 
                                                            "knet_muti_014_lro_64.pcap", 
                                                            "knet_muti_014_lro_64_r.pcap")

        self.info("E4.打流正常,抓包显示出入方向的报文大小超过一个mtu")
        # 过滤入方向报文
        self.server_channel3.knet_send_cmd(f"tcpdump -r {lro_64} dst host {self.iperf3_ip} | tail -60")
        ret = self.server_channel3.knet_recv_output(wait_time=15)
        match = re.findall("IP truncated-ip - (\d+) bytes missing!", ret)
        self.assert_that(match).is_not_none()
        count = 0
        for x in match:
            if int(x) > 1448:
                count += 1
        # 有聚合出来的大包
        self.assert_that(count).is_greater_than(0)

        # 过滤出方向报文
        self.server_channel3.knet_send_cmd(f"tcpdump -r {lro_64_r} dst {self.client_ip} | tail -60")
        ret = self.server_channel3.knet_recv_output(wait_time=15)
        match = re.findall("IP truncated-ip - (\d+) bytes missing!", ret)
        self.assert_that(match).is_not_none()
        count = 0
        for x in match:
            if int(x) > 1448:
                count += 1
        # 有聚合出来的大包
        self.assert_that(count).is_greater_than(0)


        self.info("S5.使能lro,tso情况下,抓包打流大包64000,出入方向都打")
        lro_64000, lro_64000_r, perf_lro = self.start_benchmark_and_dumpcap(64000, 
                                                            "knet_muti_014_lro_64000.pcap", 
                                                            "knet_muti_014_lro_64000_r.pcap")

        self.info("E5.打流正常,抓包显示出入方向的报文大小超过一个mtu")
        # 过滤入方向报文
        self.server_channel3.knet_send_cmd(f"tcpdump -r {lro_64000} dst host {self.iperf3_ip} | tail -60")
        ret = self.server_channel3.knet_recv_output(wait_time=15)
        match = re.findall("IP truncated-ip - (\d+) bytes missing!", ret)
        self.assert_that(match).is_not_none()
        count = 0
        for x in match:
            if int(x) > 1448:
                count += 1
        # 有聚合出来的大包
        self.assert_that(count).is_greater_than(0)

        # 过滤出方向报文
        self.server_channel3.knet_send_cmd(f"tcpdump -r {lro_64000_r} dst {self.client_ip} | tail -60")
        ret = self.server_channel3.knet_recv_output(wait_time=15)
        match = re.findall("IP truncated-ip - (\d+) bytes missing!", ret)
        self.assert_that(match).is_not_none()
        count = 0
        for x in match:
            if int(x) > 1448:
                count += 1
        # 有聚合出来的大包
        self.assert_that(count).is_greater_than(0)

        # 开启lro后性能高于没开启的
        for no_lro, lro in zip(perf_no_lro, perf_lro):
            self.assert_that(float(lro)).is_greater_than(float(no_lro))

    def start_benchmark_and_dumpcap(self, pktlen, file_name1, file_name2):
        if pktlen == 64:
            p = 1
        else:
            p = 4
        self.server_channel.knet_print(f"开始打流抓包{file_name1}...")
        self.start_iperf3_servers()
        name1 = self.server_channel3.knet_start_dumpcap(w=file_name1)
        self.start_iperf3_benchmark(pktlen, p, False)
        perf1, perf2 = self.get_iperf3_performance(p)
        self.server_channel3.knet_channel_stop_process()
        self.server_channel3.knet_send_cmd("")
        self.server_channel3.knet_recv_output()
        time.sleep(3)

        name2 = self.server_channel3.knet_start_dumpcap(w=file_name2)
        self.start_iperf3_benchmark(pktlen, p, True)
        perf3, perf4 = self.get_iperf3_performance(p)
        self.server_channel3.knet_channel_stop_process()
        self.server_channel3.knet_send_cmd("")
        self.server_channel3.knet_recv_output()
        time.sleep(3)

        self.stop_process()
        self.server_channel.knet_print(f"结束打流抓包{file_name1}...")

        # 计算双方平均值
        self.server_channel.knet_print(f"获取到{pktlen}包长性能: {perf1}, {perf2}, {perf3}, {perf4}")
        return name1, name2, [(perf1 + perf2) / 2, (perf3 + perf4) / 2]

    def stop_process(self):
        # 关闭进程
        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_send_cmd("")
        pids, _ = self.server_channel3.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(0)

    def get_iperf3_performance(self, p):
        # 获取iperf3打流结果
        buff = self.client_channel.knet_recv_output(wait_time=20)
        perf1 = self.client_channel.get_iperf3_performance(buff, p)

        buff = self.client_channel2.knet_recv_output(wait_time=20)
        perf2 = self.client_channel2.get_iperf3_performance(buff, p)
        return perf1, perf2

    def start_iperf3_benchmark(self, pkt_len, p, reverse=False):
        # 两个客户端同时打流
        self.client_channel.knet_start_iperf3_benchmark(self.iperf3_ip, 
                                                        self.iperf3_port,
                                                        self.client_task_set,
                                                        run_time=3,
                                                        pktlen=pkt_len,
                                                        processes=p,
                                                        reverse=reverse)
        self.client_channel2.knet_start_iperf3_benchmark(self.iperf3_ip, 
                                                        self.iperf3_port + 1,
                                                        self.client_task_set,
                                                        run_time=3,
                                                        pktlen=pkt_len,
                                                        processes=p,
                                                        reverse=reverse)

    def start_iperf3_servers(self):
        # 启动两个服务端
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port, task_set=self.ser_task_set)
        self.server_channel2.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port+1, task_set=self.ser_task_set)
        time.sleep(3)
        self.server_channel3.knet_recv_output()
        pids, _ = self.server_channel3.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(2)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill redis-server")
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
        self.server_channel3.knet_channel_close()
