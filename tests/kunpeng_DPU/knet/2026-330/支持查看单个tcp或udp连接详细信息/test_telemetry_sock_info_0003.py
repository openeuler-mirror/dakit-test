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
from conftest import TelemetrySockInfo


class TestTelemetrySockInfo0003(BaseTestCase):
    """
    description: 支持查看单个连接的详细信息单进程下udp详细连接信息检查
    test_case_name: 支持查看单个连接的详细信息单进程下udp详细连接信息检查
    test_case_number: telemetry_sock_info_0003
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.服务端劫持运行iperf3，有预期结果E1
        S2.客户端iperf3 udp4并发打流，打流时输入命令/knet/stack/net_stat,pid 0 256获取所有连接信息，有预期结果E2
        S3.选择正在在打流的udp对应的osFd，进一步执行/knet/stack/socket_info,pid fd查看fd详细信息，有预期结果E3
        S4.校验详细信息里的字段，有预期结果E4
        S5.等待打流完毕，再次获取所有连接信息，有预期结果E5
        S6.再次获取刚才获取到的打流的osFd信息，有预期结果E6
    results:
        E1.启动成功
        E2.获取到4个udp连接信息
        E3.获取到该fd对应详细信息
        E4.字段无误无缺失
        E5.获取到0个udp连接信息
        E6.获取失败，返回null
    tags:
        - pistar
    status: enable
    modify_records:
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_telemetry_sock_info_0003(self):
        self.info("S1.服务端劫持运行redis，有预期结果E1")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("iperf")
        pid = pids[0]

        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.客户端iperf3 udp4并发打流，打流时输入命令/knet/stack/net_stat,pid 0 256获取所有连接信息，有预期结果E2")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=4096, processes=4, udp=True)
        time.sleep(2)
        _, udp_list = TelemetrySockInfo.get_netstat_fd_list(self.telemetry_channel, pid, 0, 256)

        self.info("E2.获取到4个udp连接信息")
        self.assert_that(len(udp_list)).is_equal_to(4)

        self.info("S3.选择正在在打流的udp对应的osFd，进一步执行/knet/stack/socket_info,pid fd查看fd详细信息，有预期结果E3")
        sock_fd = udp_list[0]
        sock_info = TelemetrySockInfo.get_socket_info(self.telemetry_channel, pid, sock_fd)

        self.info("E3.获取到1个连接信息")
        self.assert_that(sock_info).is_not_none()
        self.assert_that(sock_info["SockInfo"]["protocol"]).is_equal_to("UDP")
        self.assert_that(sock_info["SockInfo"]["options"]).is_equal_to(4)
        self.assert_that(sock_info["SockInfo"]["flags"]).is_equal_to(24)
        # self.assert_that(sock_info["SockInfo"]["state"]).is_equal_to(2)  状态会变
        self.assert_that(sock_info["TcpBaseInfo"]["state"]).is_equal_to("CLOSED")
        self.assert_that(sock_info["TcpBaseInfo"]["connType"]).is_equal_to("Active")


        self.info("S4.校验详细信息里的字段，有预期结果E4")
        for key in ["SockInfo", "InetSkInfo", "TcpBaseInfo", "TcpTransInfo"]:
            ret = TelemetrySockInfo.check_info_keys(sock_info[key], key)
            self.info("E4.字段无误无缺失")
            self.assert_that(ret).is_true()

        self.info("S5.等待打流完毕，再次获取所有连接信息，有预期结果E5")
        self.client_channel.knet_channel_stop_process()
        time.sleep(5)
        fd_list, udp_list = TelemetrySockInfo.get_netstat_fd_list(self.telemetry_channel, pid, 0, 256)

        self.info("E5.获取到1个连接信息")
        self.assert_that(len(fd_list)).is_equal_to(1)
        self.assert_that(len(udp_list)).is_equal_to(0)

        self.info("S6.再次获取刚才获取到的打流的osFd信息，有预期结果E6")
        sock_info = TelemetrySockInfo.get_socket_info(self.telemetry_channel, pid, sock_fd)

        self.info("E6.获取失败，返回null")
        self.assert_that(sock_info).is_none()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

