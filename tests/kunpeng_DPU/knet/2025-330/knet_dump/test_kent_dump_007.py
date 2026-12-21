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


class TestKentDump007(BaseTestCase):
    """
    description:查看网卡信息 错包场景
    test_case_name: 查看网卡信息 错包场景
    test_case_number: kent_dump_007
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建容器规格为2u8g
    steps:
        S1.多进程服务端启动k-net加速库
        S2.使用dpdk-telemetry自带工具 查看网卡信息统计
        S3.客户端进行hping错误报文
        S4.使用dpdk-telemetry查看网卡统计信息及打点统计
    results:
        E1.启动成功
        E2.因为还未打流，查看信息为空
        E3.打流正常
        E4.可查看到网卡统计信息，数据正确，错包数量增长，打点统计中的异常包增长
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境cpu为920型号，网卡为sp670/680")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建容器规格为2u8g")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.server_channel3 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        # 配置使能多进程,telmetry和tcp chksum
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["telemetry"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2

        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

    def test_kent_dump_007(self):
        self.info("S1.多进程服务端启动k-net加速库")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(5)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1)

        self.info("E1.启动成功")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        self.info("S2.使用dpdk-telemetry自带工具 查看网卡信息统计")
        self.server_channel3.knet_telemetry_start()
        json_data = self.server_channel3.knet_telemetry_get_item("/ethdev/stats", 0)
        ipackets_1 = json_data.get("ipackets", -1)
        ierrors_1 = json_data.get("ierrors", -1)

        self.info("E2.因为还未打流，查看信息为空")
        # 实际可能会受到一些arp报文
        self.assert_that(ipackets_1).is_less_than(20)
        self.assert_that(ierrors_1).is_equal_to(0)

        self.info("S3.客户端进行hping错误报文")
        self.client_channel.knet_send_cmd(f"hping3 -S -F -p {self.redis_port} {self.redis_ip}")

        self.info("E3.打流正常")
        ret = self.client_channel.knet_recv_output(wait_time=3)
        self.assert_that(ret).contains(f"HPING {self.redis_ip}")

        self.info("S4.使用dpdk-telemetry查看网卡统计信息及打点统计")
        json_data = self.server_channel3.knet_telemetry_get_item("/ethdev/stats", 0)
        ipackets_2 = json_data.get("ipackets", -1)
        ierrors_2 = json_data.get("ierrors", -1)

        self.info("E4.可查看到网卡统计信息，数据正确，错包数量增长，打点统计中的异常包增长")
        self.assert_that(ipackets_2).is_greater_than(ipackets_1)
        self.assert_that(ierrors_2).is_greater_than(ierrors_1)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.server_channel3.knet_channel_close()
        self.client_channel.knet_channel_close()

