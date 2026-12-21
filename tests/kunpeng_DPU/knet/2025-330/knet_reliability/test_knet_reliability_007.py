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
from conftest import KnetReliability


class TestKnetReliability007(BaseTestCase):
    """
    description:多进程中，子进程运行时日志磁盘分区满
    test_case_name: 多进程中，子进程运行时日志磁盘分区满
    test_case_number: knet_reliability_007
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_enable为0，bdf_nums，mac配置为pf1的mac，日志界别改为info或debug，mode为1
        S2.加knet劫持启动redis：LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.xx.xx
        S3.客户端打流:redis-benchmark -h 192.168.133.89 -p 6380 -c 1000 -n 10000000 -r 100000 -t get --threads 15
        S4.对knet的日志所在分区注入磁盘已满故障：./dcat "inject rfile_full (diskname) values (/)"
        S5.清除磁盘已满故障：./dcat "clean rfile_full where diskname=/"
    results:
        E1.配置成功
        E2.redis启动成功
        E3.客户端打流成功，查看日志文件有日志实时滚动
        E4.日志文件没有日志滚动转储
        E5.日志文件继续有日志进行滚动和转储
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.server_channel3 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.server_channel.knet_send_cmd("uname -r")
        kernel = self.server_channel.knet_recv_output(pure_output=True)

        self.dcat_path = f"/home/images/{kernel}/dcat/dcat"
        if not self.server_channel.check_file_exist(self.dcat_path):
            self.server_channel.knet_print_failed("未找到dcat工具")
            self.assert_that(1).is_equal_to(0)

    def test_knet_reliability_007(self):
        self.info("S1.服务端配置文件中bond_enable为0，bdf_nums，mac配置为pf1的mac，日志界别改为info或debug，mode为1")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["common"]["log_level"] = "INFO"
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.加knet劫持启动redis：LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.xx.xx")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E2.redis启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.客户端打流:redis-benchmark -h 192.168.133.89 -p 6380 -c 1000 -n 10000000 -r 100000 -t get --threads 15")
        self.client_channel.knet_send_cmd("ip a")
        self.client_channel.knet_recv_output()
        self.server_channel3.knet_send_cmd("ip a")
        self.server_channel3.knet_recv_output()
        self.client_channel.knet_send_cmd(f"arping -c 2 -I {self.client_channel.int_info.logic} {self.redis_ip}")
        self.client_channel.knet_recv_output(wait_time=5)

        self.client_channel.test_remote_tcp_port(self.redis_ip, self.redis_port)

        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1000, n=10000000, redis_port=self.redis_port)

        self.info("E3.客户端打流成功，查看日志文件有日志实时滚动")
        ret = self.client_channel.knet_recv_output(wait_time=20)
        self.assert_that(ret).contains("GET:")

        self.server_channel3.knet_send_cmd(f"tail -f {self.server_channel.knet_log_path}")
        ret = self.server_channel3.knet_recv_output(wait_time=3)
        self.assert_that(ret).contains("INFO")

        self.info("S4.对knet的日志所在分区注入磁盘已满故障：./dcat \"inject rfile_full (diskname) values (/)\"")
        self.inject_full_disk()

        self.info("E4.日志文件没有日志滚动转储")
        self.server_channel3.knet_send_cmd("df -h")
        self.server_channel3.knet_recv_output()
        ret = self.server_channel3.knet_recv_output(wait_time=3)
        ret = self.server_channel3.knet_recv_output(wait_time=3)
        self.assert_that(ret).is_equal_to("")

        self.info("S5.清除磁盘已满故障：./dcat \"clean rfile_full where diskname=/\"")
        self.clear_full_disk()

        self.info("E5.日志文件继续有日志进行滚动和转储")
        self.server_channel.knet_channel_stop_process()
        ret = self.server_channel3.knet_recv_output(wait_time=3)
        self.assert_that(ret).contains("INFO")

    def inject_full_disk(self):
        self.server_channel2.knet_send_cmd(f'{self.dcat_path} "inject rfile_full (diskname) values (/)"')
        self.server_channel2.knet_recv_output()
        # 等待20秒占满磁盘
        time.sleep(20)

    def clear_full_disk(self):
        self.server_channel2.knet_send_cmd(f'{self.dcat_path} "clean rfile_full where diskname=/"')
        self.server_channel2.knet_recv_output()
        time.sleep(5)

    def teardown_method(self):
        self.clear_full_disk()
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.server_channel3.knet_channel_close()
        self.client_channel.knet_channel_close()
