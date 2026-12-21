# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
import time


class TestKnetFork002(BaseTestCase):
    """
    description:
    test_case_name: 新增fork接口 redis 配置redis back ground saving fork测试
    test_case_number: kent_fork_002
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.host1作为server端，在vm1的redis.conf配置文件中开启 back ground saving fork（注释掉save"" 可以自行增加保存参数），有预期结果E1
        S2.host1作为server端，在vm1上启动redis+knet加速，有预期结果E2
        S3.host2作为client端，进行redis客户端连接主server端，运行set，等待约30秒 -c链接为1000，有预期结果E3
        S4.host2清除redis客户端进程，并进行redis客户端连接，运行get,等待约30秒 -c链接为1000，有预期结果E4
        S5.查看redis服务端日志以及持久化文件，有预期结果E5
    results:
        E1.配置文件开启成功
        E2.可正常启动server端
        E3.可正常获取knet+set数据，数据不劣化
        E4.可正常获取knet+get数据，数据不劣化
        E5.redis会打印 运行结束后（默认10000 changes in 60 seconds. Saving...）Background saving terminated with success，当前执行目录下存在文件 dump.rdb
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 12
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

    def test_kent_fork_002(self):
        self.info("S1.host1作为server端，在vm1的redis.conf配置文件中开启 back ground saving fork（注释掉save"" 可以自行增加保存参数），有预期结果E1")
        self.server_channel.knet_send_cmd(f"sed -i 's/^save \\\"\\\"/\#save \\\"\\\"/' {self.redis_conf}")

        self.info("E1.配置文件开启成功")
        self.server_channel.knet_send_cmd(f"cat {self.redis_conf} | grep '#save'")
        result = self.server_channel.knet_recv_output(pure_output=True)
        self.assert_that(result).contains("#save")

        self.info("S2.host1作为server端，在vm1上启动redis+knet加速，有预期结果E2")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, task_set="0-31", redis_port=self.redis_port, wait_time=10)

        self.info("E2.可正常启动server端")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.host2作为client端，进行redis客户端连接主server端，运行set，等待约30秒 -c链接为1000，有预期结果E3")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, t="set", c=1000, redis_port=self.redis_port)

        self.info("E3.可正常获取knet+set数据，数据不劣化")
        ret = self.client_channel.knet_recv_output(wait_time=60)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(1000)

        self.info("S4.host2清除redis客户端进程，并进行redis客户端连接，运行get,等待约30秒 -c链接为1000，有预期结果E4")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, t="get", c=1000, redis_port=self.redis_port)


        self.info("E4.可正常获取knet+get数据，数据不劣化")
        ret = self.client_channel.knet_recv_output(wait_time=60)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(1000)

        self.info("S5.查看redis服务端日志以及持久化文件，有预期结果E5")
        self.server_channel2.knet_send_cmd("find / -name dump.rdb")
        ret = self.server_channel2.knet_recv_output(wait_time=60)

        self.info("E5.redis会打印 运行结束后（默认10000 changes in 60 seconds. Saving...）Background saving terminated with success，当前执行目录下存在文件 dump.rdb")
        # 等待约1分钟后开始保存
        time.sleep(80)
        ret = self.server_channel.knet_recv_output(wait_time=5)
        self.assert_that(ret).contains("10000 changes in 60 seconds. Saving...")

        self.server_channel.knet_channel_stop_process()

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd(f"sed -i 's/\#save \\\"\\\"/save \\\"\\\"/' {self.redis_conf}")
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
