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
from conftest import knetJumoboFrame


class TestKnetJumboFrame011(BaseTestCase):
    """
    description:使用knet加速iperf3，udp多流+对端发包场景
    test_case_name: 使用knet加速iperf3，udp多流+对端发包场景
    test_case_number: knet_jumbo_frame_011
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境信息 os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
        P6.已编译好抓包工具且可正常使用，且修改客户端mtu，本端host的mtu，虚机网口mtu均为3000
    steps:
        S1.配置knet配置文件中，mtu值为3000（大于dpdk的默认值2048）
        S2.对端启动iperf3打udp小包64，2并发,-R
        S3.对端重新启动iperf3打udp大包5000，3并发,-R
        S4.对端重新启动iperf3打udp大包64000，4并发,-R
    results:
        E1.配置成功
        E2.启动成功，可正常打流
        E3.启动成功，可正常打流，性能大于64包长
        E4.启动成功，可正常打流，性能大于5000包长
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境信息 os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格为2u8g")
        self.info("P6.已编译好抓包工具且可正常使用，且修改客户端mtu，本端host的mtu，虚机网口mtu均为3000")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.iperf3_ip = self.server_channel.int_info.ip
        self.iperf3_port = 10000
        self.log_path = self.server_channel.knet_log_path

    def test_knet_jumbo_frame_011(self):
        self.info("S1.配置knet配置文件中，mtu值为3000（大于dpdk的默认值2048），有预期结果E1")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["interface"]["mtu"] = 3000
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        # 客户端也需要配置相同大小mtu
        self.client_channel.knet_send_cmd(f"ip link set mtu 3000 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        ret = self.client_channel.knet_recv_output()
        self.assert_that(ret).contains("mtu 3000")

        self.info("S2.对端启动iperf3打udp小包64，2并发,-R")
        ret = self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port)

        # 测试大于1500的包长能否ping通
        self.client_channel.knet_send_cmd(f"ping -c 3 -M do -s 2000 {self.iperf3_ip}")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        self.assert_that(ret).contains("0% packet loss")

        self.info("E2.启动成功，可正常打流")
        perf_64 = knetJumoboFrame.start_iperf3_benchmark_udp(self.client_channel,
                                                         self.iperf3_ip,
                                                         self.iperf3_port,
                                                         pktlen=64,
                                                         p=2,
                                                         udp=True,
                                                         reverse=True)
        self.assert_that(perf_64).is_greater_than(0)

        self.info("S3.对端重新启动iperf3打udp大包5000，3并发,-R")
        self.server_channel.knet_channel_stop_process()
        time.sleep(3)
        ret = self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port)

        self.info("E3.启动成功，可正常打流，性能大于64包长")
        perf_5000 = knetJumoboFrame.start_iperf3_benchmark_udp(self.client_channel,
                                                           self.iperf3_ip,
                                                           self.iperf3_port,
                                                           pktlen=5000,
                                                           p=3,
                                                           udp=True,
                                                           reverse=True)

        self.assert_that(perf_5000).is_greater_than(perf_64)

        self.info("S4.对端重新启动iperf3打udp大包64000，4并发,-R")
        self.server_channel.knet_channel_stop_process()
        time.sleep(3)
        ret = self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port)

        self.info("E4.启动成功，可正常打流，性能大于5k包长")
        perf_64000 = knetJumoboFrame.start_iperf3_benchmark_udp(self.client_channel,
                                                            self.iperf3_ip,
                                                            self.iperf3_port,
                                                            pktlen=64000,
                                                            p=4,
                                                            udp=True,
                                                            reverse=True)
        self.assert_that(perf_64000).is_greater_than(perf_5000)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_stop_process()
        self.client_channel.knet_send_cmd(f"ip link set mtu 1500 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        ret = self.client_channel.knet_recv_output()
        self.assert_that(ret).contains("mtu 1500")
        self.client_channel.knet_channel_close()
