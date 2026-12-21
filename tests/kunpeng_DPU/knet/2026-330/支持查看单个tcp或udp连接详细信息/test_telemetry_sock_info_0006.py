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
from conftest import TelemetrySockInfo


class TestTelemetrySockInfo0006(BaseTestCase):
    """
    description: 支持查看单个连接单进程下共线程检查
    test_case_name: 支持查看单个连接单进程下共线程检查
    test_case_number: telemetry_sock_info_0006
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.服务端1woker,1queue运行tper_knetco
        S2.top -n 1 -H -p pid查看进程下的线程信息
        S3./knet/stack/net_stat,pid 0 256查看当前fd
        S4./knet/stack/socket_info,pid fd查看fd详细信息
        S5.服务端4woker,4queue运行tper_knetco
        S6.top -n 1 -H -p pid查看进程下的线程信息
        S7./knet/stack/net_stat,pid 0 256查看当前fd
        S8./knet/stack/socket_info,pid fd查看4个fd详细信息
    results:
        E1.启动成功
        E2.获取到2个tperf_knetco线程，1个为主线程一个为创建的woker线程
        E3.获取到1个fd，tid对应woker线程的tid
        E4.wid为0
        E5.启动成功
        E6.获取到5个tperf_knetco线程，1个为主线程4个为创建的woker线程
        E7.获取到4个fd，tid对应woker线程的tid
        E8.4个fd对应的wid为0,1,2,3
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
        self.server_channel2 = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.tperf_co = f"{self.server_channel.remote_items_path}tperf_knetco"

        self.server_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")
        self.client_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")

    def test_telemetry_sock_info_0006(self):
        self.info("S1.服务端1woker,1queue运行tper_knetco")
        self.knet_comm_conf["common"]["cothread_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_tperf(self.ip, self.port, self.tperf_co, 1, 16)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("tperf")
        pid = pids[0]

        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.top -n 1 -H -p pid查看进程下的线程信息")
        self.server_channel2.knet_send_cmd(f"top -n 1 -H -p {pid}")
        ret = self.server_channel2.knet_recv_output()

        self.info("E2.获取到2个tperf_knetco线程，1个为主线程一个为创建的woker线程")
        pattern = "(\d+)\s+.*tperf_k+"
        matches = re.findall(pattern, ret)
        self.assert_that(len(matches)).is_equal_to(2)

        self.info("S3./knet/stack/net_stat,pid 0 256查看当前fd")
        net_stat = self.get_net_stat(self.telemetry_channel, pid)

        self.info("E3.获取到1个fd，tid对应woker线程的tid")
        self.assert_that(len(net_stat)).is_equal_to(1)
        for key, value in net_stat.items():
            fd = re.search("osFd(\d+)", key).group(1)
            tid = value.get("tid")
            # 判断这个fd的tid 在之前top看到的tperf pid里
            if tid not in matches:
                KnetChannel.knet_print_failed(f"tid {tid} not in worker thread list {matches}")
                self.assert_that(0).is_equal_to(1)

        self.info("S4./knet/stack/socket_info,pid fd查看fd详细信息")
        sock_info = TelemetrySockInfo.get_socket_info(self.telemetry_channel, pid, fd)

        self.info("E4.wid为0")
        self.assert_that(sock_info["SockInfo"]["wid"]).is_equal_to(0)

        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()
        time.sleep(3)

        self.info("S5.服务端4woker,4queue运行tper_knetco")
        self.knet_comm_conf["common"]["cothread_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,2,3,4"
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_tperf(self.ip, self.port, self.tperf_co, 4, 16)

        self.info("E5.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("tperf")
        pid = pids[0]

        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S6.top -n 1 -H -p pid查看进程下的线程信息")
        self.server_channel2.knet_send_cmd(f"top -n 1 -H -p {pid}")
        ret = self.server_channel2.knet_recv_output()

        self.info("E6.获取到5个tperf_knetco线程，1个为主线程4个为创建的woker线程")
        matches = re.findall(pattern, ret, re.MULTILINE)
        self.assert_that(len(matches)).is_equal_to(5)

        self.info("S7./knet/stack/net_stat,pid 0 256查看当前fd")
        net_stat = self.get_net_stat(self.telemetry_channel, pid)

        self.info("E7.获取到4个fd，tid对应woker线程的tid")
        self.assert_that(len(net_stat)).is_equal_to(4)
        fd_list = []
        for key, value in net_stat.items():
            fd = re.search("osFd(\d+)", key).group(1)
            fd_list.append(int(fd))
            tid = value.get("tid")
            # 判断这个fd的tid 在之前top看到的tperf pid里
            if tid not in matches:
                KnetChannel.knet_print_failed(f"tid {tid} not in worker thread list {matches}")
                self.assert_that(0).is_equal_to(1)

        self.info("S8./knet/stack/socket_info,pid fd查看4个fd详细信息")
        count = 0
        for fd in fd_list:
            sock_info = TelemetrySockInfo.get_socket_info(self.telemetry_channel, pid, fd)
            self.info("E8.4个fd对应的wid为0,1,2,3")
            self.assert_that(sock_info["SockInfo"]["wid"]).is_equal_to(count)
            count += 1

    def get_net_stat(self, channel: KnetChannel, pid):
        key = "/knet/stack/net_stat"
        value = f"{pid} 0 256"
        json_data = channel.knet_telemetry_get_item(key, value)
        if json_data is None:
            KnetChannel.knet_print_failed("获取所有连接信息失败")
            return None
        return json_data

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

