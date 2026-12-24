# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: BSD-3-Clause
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from resources.DPU.system_fuc.dpdk.dpdk_api import DpdkChannel, Scapy, Nictool
import time
import re


class TestNicPoolBifurQuqueFunc0008(BaseTestCase):
    """
    description: 设置预留队列个数大于剩余队列，设置失败
    test_case_name: 设置预留队列个数大于剩余队列，设置失败
    test_case_number: NIC_POOL_BIFUR_QUQUE_FUNC_0008
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.查询当前内核态队列个数与最大队列个数
        S2.设置内核态队列为最大队列个数加1，期望失败
        S3.检查dmesg
    results:
        E1.最大队列为func_max，当前内核态队列为m
        E2.队列设置失败，内核态队列个数保持不变
        E3.dmesg无异常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.启动固件已升级")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.使能队列池化流量分叉功能")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.server_channel.dev_up(self.ssh_host.pf_name)
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.server_channel.dev_up(self.ssh_host.pf_name)

        self.info("P3.设置预留队列")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_QUQUE_FUNC_0008(self):
        for data in observations:
            self.info("S1.查询当前内核态队列个数")
            max_combined = self.Nictool_server.get_max_combined_num(self.ssh_host.pf_name)
            self.assert_that(max_combined).is_greater_than(0)
            kernel_before = self.Nictool_server.get_preset_combined_num(self.ssh_host.pf_name)
            self.info("E1.内核态队列最大个数为%d，当前个数为%d"
                      % (max_combined, kernel_before))
            self.assert_that(kernel_before).is_greater_than(0)

            self.info("S1.1 查询预留队列最大个数")
            retstr = self.server_channel.dpdk_send_recv(
                "hinicadm3 traffic_bifur -i {} -t queue -q".format(self.ssh_host.pf_name))
            match = re.search(r"max_queues:\s*(\d+)", retstr)
            self.assert_that(match).is_not_none()
            max_queues = int(match.group(1))
            self.info("查询到的预留队列最大个数为%d" % max_queues)
            self.assert_that(max_queues).is_greater_than(0)

            self.info("S2.设置内核态队列为%d，超过剩余队列，期望失败" % (max_queues + 1))
            retcode, retstr = self.Nictool_server.set_cur_combined_num(
                self.ssh_host.pf_name, max_queues + 1)
            kernel_after = self.Nictool_server.get_preset_combined_num(self.ssh_host.pf_name)
            self.info("E2.设置返回码为%d，设置后内核态队列个数为%d" % (retcode, kernel_after))
            self.assert_that(retcode).is_not_equal_to(0)
            self.assert_that(kernel_after).is_equal_to(kernel_before)

        self.info("S3.检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E3.dmesg检查返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_NAME = "设置预留队列个数大于剩余队列，设置失败"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_QUQUE_FUNC_0008"]
TESTCASE_TOPOLOGY = 0


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001",

             }
        ]
