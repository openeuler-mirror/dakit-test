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


class TestKentDump010(BaseTestCase):
    """
    description:查看网卡信息，多进程场景下查看网卡信息及打点统计
    test_case_name: 查看网卡信息，多进程场景下查看网卡信息及打点统计
    test_case_number: kent_dump_010
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.host1作为server端，在vm1使用k-net加速启动redis主进程，及多个从进程
        S2.查看网卡信息及打点统计（进入dpdk-telemetry.py后，使用/knet/ethstats查看）
        S3.host2作为client端，进行redis客户端连接1个redis从进程，进行redis打流
        S4.再次查看网卡信息，查看结果
        S5.host2进行redis客户端连接，对不同的redis从进程，进行redis打流（包长和第一次不一样）
        S6.再次查看网卡信息，查看结果
    results:
        E1.vm1启动服务多进程成功
        E2.网卡信息查看，因未打流暂无数据
        E3.打流成功，数据正常
        E4.仅1个队列有流，和打流的进程数据一致
        E5.打流正常
        E6.两个队列有流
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
        self.info("P5.创建虚机规格大于2u")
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

    def test_kent_dump_010(self):
        self.info("S1.host1作为server端，在vm1使用k-net加速启动redis主进程，及多个从进程")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(5)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1)

        self.info("E1.vm1启动服务多进程成功")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        self.info("S2.查看网卡信息及打点统计（进入dpdk-telemetry.py后，使用/knet/ethstats查看）")
        ret = self.server_channel3.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("E2.网卡信息查看，因未打流暂无数据")
        json_data1 = self.server_channel3.knet_telemetry_get_item("/ethdev/stats", 0)
        q_ipackets_1 = json_data1.get("q_ipackets", [])
        self.assert_that(q_ipackets_1).is_not_equal_to([])
        # 可能有些杂包
        self.assert_that(q_ipackets_1[0]).is_less_than(20)
        self.assert_that(q_ipackets_1[1]).is_less_than(20)
        self.assert_that(all(x == 0 for x in q_ipackets_1[2:])).is_true()

        self.info("S3.host2作为client端，进行redis客户端连接1个redis从进程，进行redis打流")
        pkts_num = 600
        # q_ipackets 是端口累计值，打流前先记录基线，E4 用增量判定，避免把 TCP ACK 等协议开销算成偏差
        json_base_1 = self.server_channel3.knet_telemetry_get_item("/ethdev/stats", 0)
        q_ipackets_base_1 = json_base_1.get("q_ipackets", [])
        self.assert_that(q_ipackets_base_1).is_not_equal_to([])
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1, n=pkts_num, d=50, r=1, redis_port=self.redis_port)

        self.info("E3.打流成功，数据正常")
        buff = self.client_channel.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_redis_performance(buff)
        self.assert_that(perf).is_greater_than(0)

        self.info("S4.再次查看网卡信息，查看结果")
        json_data2 = self.server_channel3.knet_telemetry_get_item("/ethdev/stats", 0)
        q_ipackets_2 = json_data2.get("q_ipackets", [])
        self.assert_that(q_ipackets_2).is_not_equal_to([])
        q_ipackets_delta_2 = [
            after - before
            for after, before in zip(q_ipackets_2, q_ipackets_base_1)
        ]

        self.info("E4.仅1个队列有流，和打流的进程数据一致")
        # 600 次 GET 在端口上至少是 600 个请求报文，客户端 TCP ACK 也可能被计入，
        # 因此增量按 1x~2x 请求数判定，而不是对累计值卡固定 +-50
        self.assert_that(q_ipackets_delta_2[0]).is_between(pkts_num, pkts_num * 2 + 50)
        self.assert_that(q_ipackets_delta_2[1]).is_less_than(20)
        self.assert_that(all(x == 0 for x in q_ipackets_delta_2[2:])).is_true()

        self.info("S5.host2进行redis客户端连接，对不同的redis从进程，进行redis打流（包长和第一次不一样）")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1, n=pkts_num, d=100, r=1, redis_port=(self.redis_port + 1))

        self.info("E5.打流正常")
        buff = self.client_channel.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_redis_performance(buff)
        self.assert_that(perf).is_greater_than(0)

        self.info("S6.再次查看网卡信息，查看结果")
        json_data3 = self.server_channel3.knet_telemetry_get_item("/ethdev/stats", 0)
        q_ipackets_3 = json_data3.get("q_ipackets", [])
        self.assert_that(q_ipackets_3).is_not_equal_to([])
        # 以 S4 的读数为基线：第二次打流应只落在另一个队列上
        q_ipackets_delta_3 = [
            after - before
            for after, before in zip(q_ipackets_3, q_ipackets_2)
        ]

        self.info("E6.两个队列有流")
        self.assert_that(q_ipackets_delta_3[0]).is_less_than(20)
        self.assert_that(q_ipackets_delta_3[1]).is_between(pkts_num, pkts_num * 2 + 50)
        self.assert_that(all(x == 0 for x in q_ipackets_3[2:])).is_true()

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.server_channel3.knet_channel_close()
        self.client_channel.knet_channel_close()
