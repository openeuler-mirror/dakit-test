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


class TestNicPoolBifurQuqueFunc0004(BaseTestCase):
    """
    description: dpdk已启动，内核态修改队列个数不影响用户态
    test_case_name: dpdk已启动，内核态修改队列个数不影响用户态
    test_case_number: NIC_POOL_BIFUR_QUQUE_FUNC_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.启动testpmd
        S2.查看内核态队列个数和预留队列个数
        S3.修改内核态队列为10
        S4.再次查询内核态队列个数、预留队列个数和用户态队列个数
        S5.关闭testpmd并检查dmesg
    results:
        E1.内核态队列个数与设置的一致
        E2.内核态队列个数修改成功，预留队列个数和用户态队列个数不变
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

    def test_NIC_POOL_BIFUR_QUQUE_FUNC_0004(self):
        for data in observations:
            self.info("S1.开启testpmd")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=32, txq=32, nb_cores=8,
                start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S2.查询用户态队列与预留队列")
            retstr = self.server_channel.dpdk_send_recv(
                "hinicadm3 traffic_bifur -i {} -t queue -q".format(self.ssh_host.pf_name))
            match_queue = re.search(r"current_queues:\s*(\d+)", retstr)
            match_max = re.search(r"max_queues:\s*(\d+)", retstr)
            self.assert_that(match_queue).is_not_none()
            self.assert_that(match_max).is_not_none()
            user_queue_before = int(match_queue.group(1))
            max_queue_before = int(match_max.group(1))
            self.info("E1.用户态队列个数为%d，预留队列个数为%d"
                      % (user_queue_before, max_queue_before))
            self.assert_that(user_queue_before).is_equal_to(32)

            self.info("S3.在内核态修改队列为10")
            retcode, retstr = self.Nictool_server.set_cur_combined_num(
                self.ssh_host.pf_name, 10)
            self.assert_that(retcode).is_equal_to(0)
            kernel_queue = self.Nictool_server.get_preset_combined_num(self.ssh_host.pf_name)
            self.info("E2.修改后内核态队列个数为%d" % kernel_queue)
            self.assert_that(kernel_queue).is_equal_to(10)

            self.info("S4.再次查询用户态队列与预留队列")
            retstr = self.server_channel.dpdk_send_recv(
                "hinicadm3 traffic_bifur -i {} -t queue -q".format(self.ssh_host.pf_name))
            match_queue = re.search(r"current_queues:\s*(\d+)", retstr)
            match_max = re.search(r"max_queues:\s*(\d+)", retstr)
            self.assert_that(match_queue).is_not_none()
            self.assert_that(match_max).is_not_none()
            self.info("修改内核态队列后用户态队列个数为%s，预留队列个数为%s"
                      % (match_queue.group(1), match_max.group(1)))
            self.assert_that(int(match_queue.group(1))).is_equal_to(user_queue_before)
            self.assert_that(int(match_max.group(1))).is_equal_to(max_queue_before)

            self.info("S5.关闭testpmd")
            self.server_channel.testpmd_quit()
            time.sleep(1)

        self.info("S5.1 检查dmesg打印")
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
TESTCASE_NAME = "dpdk已启动，内核态修改队列个数不影响用户态"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_QUQUE_FUNC_0004"]
TESTCASE_TOPOLOGY = 0


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001",

             }
        ]
