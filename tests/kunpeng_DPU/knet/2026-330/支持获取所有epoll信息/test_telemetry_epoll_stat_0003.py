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
from conftest import TelemetryEpollStat


class TestTelemetryEpollStat0003(BaseTestCase):
    """
    description: 支持获取所有epoll信息多进程下所有epoll信息范围检查
    test_case_name: 支持获取所有epoll信息多进程下所有epoll信息范围检查
    test_case_number: telemetry_epoll_stat_0003
    version: 1.0
    author: TestMate
    preconditions:
        P1.多进程劫持场景
    steps:
        S1.服务端劫持运行redis进程1和进程2，有预期结果E1
        S2.输入命令/knet/stack/epoll_stat,进程2pid 0 256 0 256，有预期结果E2
        S3.客户端redis 10并发对进程2打流，打流时输入命令/knet/stack/net_stat,进程2pid 0 256 0 256，有预期结果E3
        S4.客户端redis 10并发对进程2打流，打流时输入命令/knet/stack/net_stat,进程1pid 0 256 0 256，有预期结果E4
        S5.客户端对进程1打流1000并发，打流时输入命令/knet/stack/epoll_stat,pid 0 1 0 100，有预期结果E5
        S6.客户端对进程1打流1000并发，打流时输入命令/knet/stack/epoll_stat,pid 0 1 100 100，有预期结果E6
        S7.客户端redis 10000并发对进程1打流，打流时候输入命令/knet/stack/epoll_stat,pid 0 1 0 100，有预期结果E7
        S8.客户端redis 10000并发对进程1打流，打流时候输入命令/knet/stack/epoll_stat,pid 0 1 8000 100，有预期结果E8
        S9.等待打流结束，输入命令/knet/stack/epoll_stat,进程2pid 0 256 0 256和/knet/stack/epoll_stat,进程1pid 0 256 0 256，有预期结果E9
    results:
        E1.启动成功
        E2.获取到1个epoll信息，该epoll下有一个sock fd
        E3.获取到1个epoll信息，该epoll下获取到11个sock fd
        E4.获取到1个epoll信息，该epoll下有一个sock fd
        E5.获取到1个epoll信息，该epoll下获取到80个以上sock fd
        E6.获取到1个epoll信息，该epoll下获取到80个以上sock fd，其中fd>=100
        E7.获取到1个epoll信息，该epoll下获取到80个以上sock fd
        E8.获取到1个epoll信息，该epoll下获取到80个以上sock fd，其中fd>=8000
        E9.均获取到1个epoll信息，该epoll下有一个sock fd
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
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["proto_stack"]["max_tcpcb"] = 12480
        self.knet_comm_conf["dpdk"]["tx_cache_size"] = 10240
        self.knet_comm_conf["dpdk"]["rx_cache_size"] = 10240
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("ulimit -HSn 535313")
        self.server_channel2.knet_send_cmd("ulimit -HSn 535313")
        self.client_channel.knet_send_cmd("ulimit -n 51026")

    def test_telemetry_epoll_stat_0003(self):
        self.info("S1.服务端劫持运行redis进程1和进程2，有预期结果E1")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.server_channel2.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        pid1 = pids[0]
        pid2 = pids[1]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.输入命令/knet/stack/epoll_stat,进程2pid 0 256 0 256，有预期结果E2")
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid2, 0, 256, 0, 256)

        self.info("E2.获取到1个epoll信息，该epolll下有一个sock fd")
        self.assert_that(len(diction)).is_equal_to(1)
        for key, value in diction.items():
            fd_count = TelemetryEpollStat.check_epoll_details(value.get("details"))
            self.assert_that(fd_count).is_equal_to(1)

        self.info("S3.客户端redis 10并发对进程2打流，打流时输入命令/knet/stack/net_stat,进程2pid 0 256 0 256，有预期结果E3")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=10, n=10000000, redis_port=self.redis_port + 1)
        time.sleep(2)
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid2, 0, 256, 0, 256)

        self.info("E3.获取到1个epoll信息，该epolll下获取到11个sock fd")
        self.assert_that(len(diction)).is_equal_to(1)
        for key, value in diction.items():
            if key == "Attention":
                continue
            fd_count = TelemetryEpollStat.check_epoll_details(value.get("details"))
            self.assert_that(fd_count).is_equal_to(11)

        self.info("S4.客户端redis 10并发对进程2打流，打流时输入命令/knet/stack/net_stat,进程1pid 0 256 0 256，有预期结果E4")
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid1, 0, 256, 0, 256)

        self.info("E4.获取到1个epoll信息，该epoll下有一个sock fd")
        self.assert_that(len(diction)).is_equal_to(1)
        for key, value in diction.items():
            fd_count = TelemetryEpollStat.check_epoll_details(value.get("details"))
            self.assert_that(fd_count).is_equal_to(1)

        self.client_channel.knet_channel_stop_process()
        time.sleep(3)

        self.info("S5.客户端对进程1打流1000并发，打流时输入命令/knet/stack/epoll_stat,pid 0 1 0 100，有预期结果E5")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1000, n=100000000, redis_port=self.redis_port)
        time.sleep(2)
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid1, 0, 1, 0, 100)

        self.info("E5.获取到1个epoll信息，该epoll下获取到80个以上sock fd")
        self.assert_that(len(diction)).is_equal_to(1)
        for key, value in diction.items():
            fd_count = TelemetryEpollStat.check_epoll_details(value.get("details"))
            self.assert_that(fd_count).is_greater_than(80)


        self.info("S6.客户端对进程1打流1000并发，打流时输入命令/knet/stack/epoll_stat,pid 0 1 100 100，有预期结果E6")
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid1, 0, 1, 100, 100)

        self.info("E6.获取到1个epoll信息，该epoll下获取到80个以上sock fd，其中fd>=100")
        self.assert_that(len(diction)).is_equal_to(1)
        for key, value in diction.items():
            fd_count = TelemetryEpollStat.check_epoll_details(value.get("details"))
            self.assert_that(fd_count).is_equal_to(100)
            # 遍历details下的socket
            last_fd = 99
            for fd_socket, _ in value.get("details").items():
                match = re.search("fd_(\d+)", fd_socket).group(1)
                match = int(match)
                self.assert_that(match).is_greater_than(last_fd)
                last_fd = match

        self.client_channel.knet_channel_stop_process()
        time.sleep(3)

        self.info("S7.客户端redis 10000并发打流，打流时候输入命令/knet/stack/epoll_stat,pid 0 1 0 100，有预期结果E7")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=10000, n=100000000, redis_port=self.redis_port)
        time.sleep(10)
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid1, 0, 1, 0, 100)

        self.info("E7.获取到1个epoll信息，该epolll下获取到80个以上sock fd")
        self.assert_that(len(diction)).is_equal_to(1)
        for key, value in diction.items():
            fd_count = TelemetryEpollStat.check_epoll_details(value.get("details"))
            self.assert_that(fd_count).is_equal_to(100)

        self.info("S8.客户端redis 10000并发打流，打流时候输入命令/knet/stack/epoll_stat,pid 0 1 8000 100，有预期结果E8")
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid1, 0, 1, 8000, 100)

        self.info("E8.获取到1个epoll信息，该epolll下获取到80个以上sock fd，其中fd>=8000")
        self.assert_that(len(diction)).is_equal_to(1)
        for key, value in diction.items():
            fd_count = TelemetryEpollStat.check_epoll_details(value.get("details"))
            self.assert_that(fd_count).is_equal_to(100)
            # 遍历details下的socket
            last_fd = 7999
            for run_socket, _ in value.get("details").items():
                match = re.search("fd_(\d+)", run_socket).group(1)
                match = int(match)
                self.assert_that(match).is_greater_than(last_fd)
                last_fd = match

        self.info("S9.等待打流结束，输入命令/knet/stack/epoll_stat,pid 0 256 0 256，有预期结果E9")
        self.client_channel.knet_channel_stop_process()
        time.sleep(3)
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid1, 0, 256, 0, 256)

        self.info("E9.获取到1个epoll信息，该epolll下有一个sock fd")
        self.assert_that(len(diction)).is_equal_to(1)
        for key, value in diction.items():
            fd_count = TelemetryEpollStat.check_epoll_details(value.get("details"))
            self.assert_that(fd_count).is_equal_to(1)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
