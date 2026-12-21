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
import re
from conftest import TelemetrySockInfo


class TestTelemetrySockInfo0007(BaseTestCase):
    """
    description: 支持查看单个连接的详细信息sock_options字段检查
    test_case_name: 支持查看单个连接的详细信息sock_options字段检查
    test_case_number: telemetry_sock_info_0007
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.服务端劫持运行sock_options.py demo
        S2.执行/knet/stack/socket_info,pid fd检查demo创建的各个socket对应的标记位是否置上
    results:
        E1.启动成功
        E2.字段值正确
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

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.current_path = os.path.dirname(os.path.realpath(__file__))
        self.sock_option_demo = os.path.join(self.current_path, "sock_options/sock_options.py")
        # demo传到远端服务器: send_file_to_host 是实例方法(基类 SSHConnect),
        # 必须用 server_channel 实例调用, 且远端参数要具体到文件名
        remote_demo = self.server_channel.knet_deploy_path + "sock_options.py"
        self.server_channel.send_file_to_host(self.sock_option_demo, remote_demo)
        statu, _, _ = self.server_channel.ssh.execute_cmd(f"ls -l {remote_demo}")
        self.assert_that(statu).is_equal_to(0)

    def test_telemetry_sock_info_0007(self):
        self.info("S1.服务端劫持运行sock_options.py demo")
        cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so python3 {self.server_channel.knet_deploy_path}sock_options.py"
        self.server_channel.knet_send_cmd(cmd)
        buff = self.server_channel.knet_recv_output()

        self.info("E1.启动成功")
        self.assert_that(buff).contains("press any key to exit")
        pids, _ = self.telemetry_channel.get_process_pid("sock_options")
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.执行/knet/stack/socket_info,pid fd检查demo创建的各个socket对应的标记位是否置上")
        params = []
        for line in buff.splitlines():
            if "family" not in line:
                continue
            match = re.search("family=(\w+), name=(\w+): fd=(\d+), type=(\d+), option=(\d+), value=(\d+)", line)
            if match is None:
                KnetChannel.knet_print_failed(f"获取到fd失败: {line}")
                self.assert_that(1).is_equal_to(0)
            family = match.group(1)
            name = match.group(2)
            fd = int(match.group(3))
            value = int(match.group(6))
            params.append([family, name, fd, value])

        for param in params:
            KnetChannel.knet_print(f"获取到当前param: {param}")
            sock_info = TelemetrySockInfo.get_socket_info(self.telemetry_channel, pid, param[2])
            self.assert_that(sock_info).is_not_none()
            self.info("E2.字段值正确")
            if param[1] == "NOMARL":
                if sock_info["SockInfo"]["isLingerOnoff"] != 0 or\
                   sock_info["SockInfo"]["isNonblock"] != 0 or\
                   sock_info["SockInfo"]["isReuseAddr"] != 0 or\
                   sock_info["SockInfo"]["isBroadcast"] != 0 or\
                   sock_info["SockInfo"]["isKeepAlive"] != 0 or\
                   sock_info["SockInfo"]["isBindDev"] != 0 or\
                   sock_info["SockInfo"]["isDontRoute"] != 0:
                    self.assert_that(1).is_equal_to(0)
                continue

            value = sock_info.get(param[0]).get(param[1])
            if param[1] == "isLingerOnoff":
                self.assert_that(value).is_equal_to(1)
                self.assert_that(param[3]).is_equal_to(sock_info["SockInfo"]["linger"])
            elif param[1] == "ttl":
                self.assert_that(value).is_equal_to(param[3])
                self.assert_that(1).is_equal_to(sock_info["InetSkInfo"]["isTtl"])
            elif param[1] == "tos":
                self.assert_that(value).is_equal_to(param[3])
                self.assert_that(1).is_equal_to(sock_info["InetSkInfo"]["isTos"])
            else:
                self.assert_that(value).is_equal_to(param[3])

    def teardown_method(self):
        self.server_channel.knet_send_cmd("")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

