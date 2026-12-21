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
from conftest import TelemetryPortUsage


class TestTelemetryUsagePort0010(BaseTestCase):
    """
    description: 网卡带宽包率单进程劫单网口流分叉，内核流量校验
    test_case_name: 网卡带宽包率单进程劫单网口流分叉，内核流量校验
    test_case_number: knet_usage_port_0010
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫单网口开启流分叉
    steps:
        S1.服务端起一个用户态iperf和内核态iperf，有预期结果E1
        S2.客户端对用户态iperf打流10秒4096包长1并发，打流时记录其中5秒统计，有预期结果E2
        S3.客户端对内核态iperf打流10秒4096包长1并发，打流时记录其中5秒统计，有预期结果E3
        S4.使用hping3发送100000个报文间隔1包/微秒,总共约10秒icmp报文hping3 --icmp -c 100000 -i u1000，打流时记录其中5秒，有预期结果E4
        S5.使用工具发送100000个报文间隔1包/微秒,总共约10秒arp报文，打流时记录其中5秒，有预期结果E5
    results:
        E1.启动成功
        E2.软件打流结果与统计信息一致
        E3.内核流量没经过knet，因此统计为0
        E4.内核流量没经过knet，因此统计为0
        E5.内核流量没经过knet，因此统计为0
    tags:
        - pistar
    status: enable
    modify_records:
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫单网口开启流分叉")
        self.server, self.client, self.server2 = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        if not self.server_channel.check_env_bifur_enable():
            self.server_channel.knet_print_failed("环境未使能流分叉功能!")

        if self.server_channel.knet_set_single_bifur(self.server_channel.int_info):
            self.server_channel.knet_print_failed("环境使能单网口流分叉功能失败!")

        self.iperf3_ip = self.server_channel.int_info.ip
        self.iperf3_port = self.server_channel.redis_port

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.client_task_set = f"{numa_min}-{numa_max}"

        numa_min = self.server_channel.int_info.numaMin
        numa_max = self.server_channel.int_info.numaMax
        self.server_task_set = f"{numa_min}-{numa_max}"

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["proto_stack"]["def_sendbuf"] = 1048576
        self.knet_comm_conf["proto_stack"]["def_recvbuf"] = 1048576
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_telemetry_usage_port_0010(self):
        self.info("S1.服务端起一个用户态iperf和内核态iperf，有预期结果E1")
        ret = self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port, task_set=self.server_task_set)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        ret = self.server_channel2.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port+1, task_set=self.server_task_set, hijack=False)
        self.assert_that(ret).is_not_equal_to("")

        # arpping一下
        time.sleep(10)
        self.telemetry_channel.knet_send_cmd("ip a")
        self.telemetry_channel.knet_recv_output()
        self.client_channel.knet_send_cmd("ip a")
        self.client_channel.knet_recv_output()
        ret = self.telemetry_channel.arping(self.client_channel.int_info.ip, self.server_channel.int_info.logic)
        self.assert_that(ret).is_equal_to(0)
        ret = self.client_channel.arping(self.server_channel.int_info.ip, self.client_channel.int_info.logic)
        self.assert_that(ret).is_equal_to(0)

        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.客户端对用户态iperf打流10秒4096包长1并发，打流时记录其中5秒统计，有预期结果E2")
        self.client_channel.knet_start_iperf3_benchmark(self.iperf3_ip,
                                                        self.iperf3_port,
                                                        self.client_task_set,
                                                        run_time=10,
                                                        pktlen=4096,
                                                        processes=1)
        time.sleep(2)
        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 5)
        self.assert_that(ret).is_not_none()
        avgs = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret)
        self.assert_that(avgs).is_not_none()

        self.info("E2.软件打流结果与统计信息一致")
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 1)
        self.assert_that(perf).is_greater_than(0)
        # 获取到0~5秒的平均rx性能与iperf打流性能基本一致
        self.assert_that(avgs[2]).is_between(0.9 * perf, 1.1 * perf)

        self.info("S3.客户端对内核态iperf打流10秒4096包长1并发，打流时记录其中5秒统计，有预期结果E3")
        self.client_channel.knet_start_iperf3_benchmark(self.iperf3_ip,
                                                        self.iperf3_port+1,
                                                        self.client_task_set,
                                                        run_time=10,
                                                        pktlen=4096,
                                                        processes=1)
        time.sleep(2)
        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 5)
        self.assert_that(ret).is_not_none()
        avgs = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret)
        self.assert_that(avgs).is_not_none()

        self.info("E3.内核流量没经过knet，因此统计为0")
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 1)
        if perf < 0:
            self.server_channel2.knet_send_cmd("ps -ef | grep redis")
            self.server_channel2.knet_recv_output()
        self.assert_that(perf).is_greater_than(0)
        # 可能有一些杂包
        self.assert_that(avgs[2]).is_between(0, 10)
        self.assert_that(avgs[3]).is_between(0, 10)

        self.info("S4.使用hping3发送100000个报文间隔1包/微秒,总共约10秒icmp报文hping3 --icmp -c 100000 -i u1000，打流时记录其中5秒，有预期结果E4")
        self.client_channel.knet_send_cmd(f"hping3 --icmp -c 10000 -i u1000 {self.iperf3_ip}")
        time.sleep(2)

        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 5)
        self.assert_that(ret).is_not_none()
        avgs = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret)
        self.assert_that(avgs).is_not_none()

        self.info("E4.内核流量没经过knet，因此统计为0")
        self.assert_that(avgs[2]).is_between(0, 10)
        self.assert_that(avgs[3]).is_between(0, 10)

        self.client_channel.knet_recv_output(print=False)

        self.info("S5.使用工具发送10000个报文间隔1包/微秒,总共约10秒arp报文，打流时记录其中5秒，有预期结果E4")
        self.client_channel.knet_send_cmd(f"nping --arp --arp-type ARP-request --count 10000 --rate 1000 {self.iperf3_ip}")
        time.sleep(2)

        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 5)
        self.assert_that(ret).is_not_none()
        avgs = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret)
        self.assert_that(avgs).is_not_none()

        self.info("E5.内核流量没经过knet，因此统计为0")
        self.assert_that(avgs[2]).is_between(0, 10)
        self.assert_that(avgs[3]).is_between(0, 10)

        self.client_channel.knet_recv_output(print=False)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_recv_output(print=False)
        self.client_channel.knet_channel_close()
