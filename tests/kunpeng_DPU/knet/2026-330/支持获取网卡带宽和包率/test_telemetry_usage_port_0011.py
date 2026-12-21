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


class TestTelemetrytUsagePort0011(BaseTestCase):
    """
    description:不同交换机环境指定的cport也会不一样
    test_case_name: 不同交换机环境指定的cport也会不一样
    test_case_number: knet_usage_port_0011
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫双网口用户态bond
    steps:
        S1.服务端劫持启动iperf，有预期结果E1
        S2.构造只往端口0打的流量10s，分别获取其中3秒端口0和端口1的流量/knet/ethdev/usage,0 3; /knet/ethdev/usage,1 3，有预期结果E2
        S3.构造只往端口1打的流量10s，分别获取其中3秒端口0和端口1的流量/knet/ethdev/usage,0 3; /knet/ethdev/usage,1 3，有预期结果E3
        S4.构造两个端口都打的流量20s，分别获取其中5秒端口0和端口1和端口2的流量/knet/ethdev/usage,0 5; /knet/ethdev/usage,1 5; /knet/ethdev/usage,2 5，有预期结果E4
    results:
        E1.启动成功
        E2.0端口统计与软件打流结果一致，端口1统计为0
        E3.1端口统计与软件打流结果一致，端口0统计为0
        E4.端口0,1,2均有流量，端口2流量为端口0,1的和
    tags:
        - pistar
    status: enable
    modify_records:
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫双网口用户态bond")
        self.server, self.client, self.server2 = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.iperf3_ip = self.server_channel.int_info.ip
        self.iperf3_port = self.server_channel.redis_port

        numa_min = self.server_channel.int_info.numaMin
        numa_max = self.server_channel.int_info.numaMax
        self.server_task_set = f"{numa_min}-{numa_max}"

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.client_task_set = f"{numa_min}-{numa_max}"

        # 配置用户态bond
        self.server_channel.knet_set_dpdk_bind_port(self.server.int_info)
        self.server_channel.knet_set_dpdk_bind_port(self.server2.int_info)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["user_bond_mode"] = 4
        self.knet_comm_conf["interface"]["bdf_nums"] = [self.server.int_info.pci, self.server2.int_info.pci]

        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 0
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_telemetry_usage_port_0011(self):
        self.info("S1.服务端劫持启动iperf，有预期结果E1")
        ret = self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port, wait_time=20, task_set=self.server_task_set)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.构造只往端口0打的流量10s，分别获取其中3秒端口0和端口1的流量/knet/ethdev/usage,0 3; /knet/ethdev/usage,1 3，有预期结果E2")
        cmd = f"taskset -c {self.client_task_set} iperf3 -c {self.iperf3_ip} -p {self.iperf3_port} -b 0 -t 10  -l 4096 -P 1 --cport 33350"
        self.client_channel.knet_send_cmd(cmd)
        time.sleep(2)
        ret1 = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 3, port=0)
        self.assert_that(ret).is_not_none()
        ret2 = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 3, port=1)
        self.assert_that(ret).is_not_none()

        avgs1 = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret1)
        self.assert_that(avgs1).is_not_none()
        avgs2 = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret2)
        self.assert_that(avgs2).is_not_none()

        self.info("E2.0端口统计与软件打流结果一致，端口1统计为0")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_iperf3_performance(ret, 1)
        self.assert_that(perf).is_greater_than(0)
        self.assert_that(avgs1[2]).is_between(0.9 * perf, 1.1 * perf)
        # 会有一些杂包,统计小于500即可
        self.assert_that(avgs2[3]).is_less_than(500)

        self.info("S3.构造只往端口1打的流量10s，分别获取其中3秒端口0和端口1的流量/knet/ethdev/usage,0 3; /knet/ethdev/usage,1 3，有预期结果E3")
        cmd = f"taskset -c {self.client_task_set} iperf3 -c {self.iperf3_ip} -p {self.iperf3_port} -b 0 -t 10  -l 4096 -P 1 --cport 33351"
        self.client_channel.knet_send_cmd(cmd)
        time.sleep(2)
        ret1 = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 3, port=0)
        self.assert_that(ret).is_not_none()
        ret2 = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 3, port=1)
        self.assert_that(ret).is_not_none()

        avgs1 = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret1)
        self.assert_that(avgs1).is_not_none()
        avgs2 = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret2)
        self.assert_that(avgs2).is_not_none()

        self.info("E3.1端口统计与软件打流结果一致，端口0统计为0")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_iperf3_performance(ret, 1)
        self.assert_that(perf).is_greater_than(0)
        # 会有一些杂包,统计小于500即可
        self.assert_that(avgs1[3]).is_less_than(500)
        self.assert_that(avgs2[2]).is_between(0.9 * perf, 1.1 * perf)

        self.info("S4.构造两个端口都打的流量20s，分别获取其中5秒端口0和端口1和端口2的流量/knet/ethdev/usage,0 5; /knet/ethdev/usage,1 5; /knet/ethdev/usage,2 5，有预期结果E4")
        cmd = f"taskset -c {self.client_task_set} iperf3 -c {self.iperf3_ip} -p {self.iperf3_port} -b 0 -t 20  -l 4096 -P 2 --cport 33350"
        self.client_channel.knet_send_cmd(cmd)
        time.sleep(2)
        ret1 = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 3, port=0)
        self.assert_that(ret).is_not_none()
        ret2 = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 3, port=1)
        self.assert_that(ret).is_not_none()
        ret3 = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 3, port=2)
        self.assert_that(ret).is_not_none()

        avgs1 = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret1)
        self.assert_that(avgs1).is_not_none()
        avgs2 = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret2)
        self.assert_that(avgs2).is_not_none()
        avgs3 = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret3)
        self.assert_that(avgs3).is_not_none()

        self.info("E4.端口0,1,2均有流量，端口2流量为端口0,1的和")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_iperf3_performance(ret, 2)
        self.assert_that(perf).is_greater_than(0)

        self.assert_that(avgs1[2] + avgs2[2]).is_between(0.9 * perf, 1.1 * perf)
        self.assert_that(avgs3[2]).is_between(0.9 * perf, 1.1 * perf)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_unbind_dpdk_port(self.server2.int_info)
        # 等待bond lacp连接超时
        time.sleep(60)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
