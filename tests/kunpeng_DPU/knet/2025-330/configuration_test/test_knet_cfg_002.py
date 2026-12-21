# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from resources.DPU.system_fuc.knet.knet_api import KnetChannel, knet_default_config_list
import copy


class TestKnetCfg002(BaseTestCase):
    """
    description:配置k-net的配置文件参数为最小值
    test_case_name: 配置k-net的配置文件参数为最小值
    test_case_number: k-net_cfg_002
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.配置所有k-net的配置为最小值
        S2.启动redis，查看日志
    results:
        E1.可配置成功
        E2.启动后日志无报错
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.配置好相关用户态协议栈")
        self.info("P2.配置好redis服务，相关组网已搭建完成")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port
        self.redis_conf = self.server_channel.redis_conf
        self.knet_log_path = self.server_channel.knet_log_path

    def test_knet_cfg_002(self):
        self.info("S1.配置所有k-net的配置为最小值")
        for config in knet_default_config_list:
            key1 = config[0]
            if key1 == "version":
                continue
            key2 = config[1]
            value_type = config[2]
            min_value = config[4]

            if value_type != int:
                continue
            self.server_channel.knet_print(f"当前配置项: {key2}")

            # 配置所有int类型的配置为最小值
            cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
            cur_knet_conf[key1][key2] = min_value
            if key2 == "max_mbuf":
                # max_mbuf配置为最小值时,需要以下参数也设置小一些,不然起不来
                cur_knet_conf[key1]["max_tcpcb"] = 32
                cur_knet_conf[key1]["max_ucpcb"] = 32
            if key2 == "lro" or key2 == "tso":
                cur_knet_conf[key1]["tcp_checksum"] = 1
            if key2 == "tcp_checksum":
                cur_knet_conf[key1]["lro"] = 0
                cur_knet_conf[key1]["tso"] = 0

            self.info("E1.配置成功")
            ret = self.server_channel.knet_set_config(cur_knet_conf)
            self.assert_that(ret).is_equal_to(0)

            self.info("S2.启动redis，查看日志")
            self.server_channel.knet_send_cmd("ulimit -n 65535")
            self.server_channel.knet_send_cmd(f"echo 0 > {self.server_channel.knet_log_path}")
            ret = self.server_channel.knet_start_redis_server(self.redis_ip, wait_time=10)

            self.info("E2.启动后日志无报错")
            self.assert_that(ret).is_not_equal_to("")
            self.server_channel2.knet_send_cmd(f"tail -n 20 {self.knet_log_path}")
            ret = self.server_channel2.knet_recv_output()
            self.assert_that(ret).does_not_contain("ERR")

            # redis-benchmark打流
            self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1, n=100, r=100, threads=1)
            buff = self.client_channel.knet_recv_output(wait_time=60)
            self.assert_that(buff).contains("requests per second")

            # 获取redis-benchmark打流数据
            perf = self.server_channel.get_redis_performance(buff)
            self.assert_that(perf).is_not_equal_to(-1)

            self.server_channel.knet_channel_stop_process()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
