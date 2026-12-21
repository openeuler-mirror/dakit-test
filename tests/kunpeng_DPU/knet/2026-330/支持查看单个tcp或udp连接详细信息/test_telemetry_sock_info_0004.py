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


class TestTelemetrySockInfo0004(BaseTestCase):
    """
    description: 支持查看单个连接的详细信息多进程下tcp详细连接信息检查
    test_case_name: 支持查看单个连接的详细信息多进程下tcp详细连接信息检查
    test_case_number: telemetry_sock_info_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.多进程劫持场景
    steps:
        S1.服务端劫持启动redis进程1，有预期结果E1
        S2.客户端redis 10并发打流，打流时输入命令/knet/stack/net_stat,pid 0 256获取所有连接信息，有预期结果E2
        S3.选择正在在打流的osFd，进一步执行/knet/stack/socket_info,pid fd查看fd详细信息，有预期结果E3
        S4.校验详细信息里的字段，有预期结果E4
        S5.等待打流完毕，再次获取所有连接信息，有预期结果E5
        S6.再次获取刚才获取到的打流的osFd信息，有预期结果E6
        S7.退出进程1，再尝试获取进程的监听fd信息/knet/stack/socket_info,pid fd，有预期结果E7
    results:
        E1.启动成功
        E2.获取到10+1个连接信息
        E3.获取到该fd对应详细信息
        E4.字段无误无缺失
        E5.获取到1个连接信息
        E6.获取失败，返回null
        E7.获取失败，返回null
    tags:
        - pistar
    status: enable
    modify_records:
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.多进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,2"
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_telemetry_sock_info_0004(self):
        self.info("S1.服务端劫持启动redis进程1，有预期结果E1")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        pid1 = pids[0]
        pid2 = pids[1]

        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.客户端redis 10并发打流，打流时输入命令/knet/stack/net_stat,pid 0 256获取所有连接信息，有预期结果E2")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=10, n=1000000, redis_port=self.redis_port)
        fd_list, _ = TelemetrySockInfo.get_netstat_fd_list(self.telemetry_channel, pid1, 0, 256)

        self.info("E2.获取到10+1个连接信息")
        self.assert_that(len(fd_list)).is_equal_to(11)

        self.info("S3.选择正在在打流的osFd，进一步执行/knet/stack/socket_info,pid fd查看fd详细信息，有预期结果E3")
        sock_fd = fd_list[9]
        sock_info = TelemetrySockInfo.get_socket_info(self.telemetry_channel, pid1, sock_fd)

        self.info("E3.获取到1个连接信息")
        self.assert_that(sock_info).is_not_none()
        self.assert_that(sock_info["SockInfo"]["protocol"]).is_equal_to("TCP")
        self.assert_that(sock_info["SockInfo"]["options"]).is_equal_to(38)
        self.assert_that(sock_info["SockInfo"]["flags"]).is_equal_to(11)
        # self.assert_that(sock_info["SockInfo"]["state"]).is_equal_to(3) 状态会变
        self.assert_that(sock_info["TcpBaseInfo"]["state"]).is_equal_to("ESTABLISHED")
        self.assert_that(sock_info["TcpBaseInfo"]["connType"]).is_equal_to("Passive")

        self.info("S4.校验详细信息里的字段，有预期结果E4")
        for key in ["SockInfo", "InetSkInfo", "TcpBaseInfo", "TcpTransInfo"]:
            ret = TelemetrySockInfo.check_info_keys(sock_info[key], key)
            self.info("E4.字段无误无缺失")
            self.assert_that(ret).is_true()

        self.info("S5.等待打流完毕，再次获取所有连接信息，有预期结果E5")
        self.client_channel.knet_channel_stop_process()
        time.sleep(5)
        fd_list, _ = TelemetrySockInfo.get_netstat_fd_list(self.telemetry_channel, pid1, 0, 256)

        self.info("E5.获取到1个连接信息")
        self.assert_that(len(fd_list)).is_equal_to(1)

        self.info("S6.再次获取刚才获取到的打流的osFd信息，有预期结果E6")
        sock_info = TelemetrySockInfo.get_socket_info(self.telemetry_channel, pid1, sock_fd)

        self.info("E6.获取失败，返回null")
        self.assert_that(sock_info).is_none()

        # 额外测试: 查看监听fd的一些字段
        listen_fd = fd_list[0]
        sock_info = TelemetrySockInfo.get_socket_info(self.telemetry_channel, pid1, listen_fd)
        self.assert_that(sock_info).is_not_none()
        self.assert_that(sock_info["SockInfo"]["protocol"]).is_equal_to("TCP")
        self.assert_that(sock_info["SockInfo"]["options"]).is_equal_to(6)
        self.assert_that(sock_info["SockInfo"]["flags"]).is_equal_to(80)
        self.assert_that(sock_info["SockInfo"]["state"]).is_equal_to(0)
        self.assert_that(sock_info["TcpBaseInfo"]["state"]).is_equal_to("LISTEN")
        self.assert_that(sock_info["TcpBaseInfo"]["connType"]).is_equal_to("Active")

        self.info("S7.退出进程1，再尝试获取进程的监听fd信息/knet/stack/socket_info,pid fd，有预期结果E7")
        self.server_channel.knet_channel_stop_process()
        time.sleep(3)
        sock_info = TelemetrySockInfo.get_socket_info(self.telemetry_channel, pid1, listen_fd)

        self.info("E7.获取失败，返回null")
        self.assert_that(sock_info).is_none()

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

