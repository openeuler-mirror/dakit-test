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


class TestTelemetryUsagePort0004(BaseTestCase):
    """
    description: 网卡带宽包率单进程劫持下，开启共线程零拷贝打流包率和带宽一致性校验
    test_case_name: 网卡带宽包率单进程劫持下，开启共线程零拷贝打流包率和带宽一致性校验
    test_case_number: knet_usage_port_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持下，单进程劫持模式,开启tso,lro,chksum，开启共线程零拷贝
    steps:
        S1.服务端劫持启动tperf_cozcopy，客户端不劫持用tperf_os打流10秒4096包长1并发，有预期结果E1
        S2.服务端劫持启动tperf_cozcopy，客户端不劫持用tperf_os打流10秒4096包长1并发，在打流中统计其中5秒带宽包率，有预期结果E2
    results:
        E1.获取到当前带宽性能
        E2.tperf打流带宽性能与统计的一致，且性能无明显下降(0.9系数)
    tags:
        - pistar
    status: enable
    modify_records:
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持下，单进程劫持模式,开启tso,lro,chksum，开启共线程零拷贝")
        self.server, self.client, self.server2 = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.tperf_ip = self.server_channel.int_info.ip
        self.tperf_port = self.server_channel.redis_port
        self.tperf_client_ip = self.client_channel.int_info.ip

        numa_min = self.server_channel.int_info.numaMin
        numa_max = self.server_channel.int_info.numaMax
        self.server_task_set = f"{numa_min}-{numa_max}"

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.client_task_set = f"{numa_min}-{numa_max}"

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["zcopy_enable"] = 1
        self.knet_comm_conf["common"]["cothread_enable"] = 1
        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1

        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 1204800
        self.knet_comm_conf["proto_stack"]["def_sendbuf"] = 1048576
        self.knet_comm_conf["proto_stack"]["def_recvbuf"] = 1048576
        self.knet_comm_conf["proto_stack"]["zcopy_sge_len"] = 4096
        self.knet_comm_conf["proto_stack"]["zcopy_sge_num"] = 1048576

        self.knet_comm_conf["dpdk"]["tx_cache_size"] = 1024
        self.knet_comm_conf["dpdk"]["rx_cache_size"] = 1024
        self.knet_comm_conf["dpdk"]["socket_mem"] = "--socket-mem=4096"
        self.knet_comm_conf["dpdk"]["socket_limit"] = "--socket-limit=4096"
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.tperf_cozcopy = self.server_channel.remote_items_path + "tperf_knetcozcopy"
        self.tperf_os = self.server_channel.remote_items_path + "tperf_os"

    def test_telemetry_usage_port_0004(self):
        self.info("S1.服务端劫持启动tperf_cozcopy，客户端不劫持用tperf_os打流10秒4096包长1并发，有预期结果E1")
        ret = self.server_channel.knet_start_tperf(self.tperf_ip, self.tperf_port, self.tperf_cozcopy, 1, 1, task_set=self.server_task_set)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")
        client_cmd = f"{self.tperf_os} -l {self.tperf_client_ip} -c {self.tperf_ip} -p {self.tperf_port} -m 4096 -n 1 -N 1 -S 1 -t write -d 10"
        self.client_channel.knet_send_cmd(client_cmd)
        time.sleep(10)

        self.info("E1.获取到当前带宽性能")
        ret = self.client_channel.knet_recv_output()
        perf1 = self.client_channel.get_tperf_performance(ret)
        self.assert_that(perf1).is_greater_than(0)

        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()

        self.info("S2.服务端劫持启动tperf_cozcopy，客户端不劫持用tperf_os打流10秒4096包长1并发，在打流中统计其中5秒带宽包率，有预期结果E2")
        ret = self.server_channel.knet_start_tperf(self.tperf_ip, self.tperf_port, self.tperf_cozcopy, 1, 1, task_set=self.server_task_set)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")
        self.client_channel.knet_send_cmd(client_cmd)
        time.sleep(2)

        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 5)
        self.assert_that(ret).is_not_none()
        avgs = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret)
        self.assert_that(avgs).is_not_none()

        self.info("E2.tperf打流带宽性能与统计的一致，且性能无明显下降(0.9系数)")
        ret = self.client_channel.knet_recv_output()
        perf2 = self.client_channel.get_tperf_performance(ret)
        self.assert_that(perf2).is_greater_than(0)

        # 获取到0~5秒的平均rx性能与iperf打流性能基本一致
        self.assert_that(avgs[2]).is_between(0.9 * perf2, 1.1 * perf2)
        # 第二次打流与第一次性能基本一致
        self.assert_that(perf2).is_greater_than(0.9 * perf1)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
