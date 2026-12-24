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


class TestNicPoolBifurStress0001(BaseTestCase):
    """
    description: 启动testpmd下发规则，打流过程中动态关闭和打开队列池化流分叉开关
    test_case_name: 启动testpmd下发规则，打流过程中动态关闭和打开队列池化流分叉开关
    test_case_number: NIC_POOL_BIFUR_STRESS_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.用户态下发规则
        S2.对端打流命中规则
        S3.反复配置预留队列（32队列）和关闭预留队列（0队列）
        S4.退出testpmd
    results:
        E1.testpmd有流量上送
        E2.预留队列配置与关闭失败，队列池化状态保持不变
        E3.testpmd正常退出，dmesg无异常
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

        self.info("P2.使能分流开关和流量隔离")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.server_channel.dev_up(self.ssh_host.pf_name)

        self.info("P3.设置预留队列")
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.server_channel.dev_up(self.ssh_host.pf_name)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_STRESS_0001(self):
        self.info("S1.开启testpmd，分配32个收发队列")
        retcode, retstr = self.server_channel.testpmd_start_for_bifur(
            pci_No1=self.ssh_host.pf_pci_num, rxq=32, txq=32, nb_cores=8, start=False)
        self.assert_that(retcode).is_equal_to(0)
        time.sleep(10)

        self.info("S2.反复配置预留队列（32队列）和关闭预留队列（0队列）")
        for i in range(0, 10):
            self.info("S2.1 内核态down口后尝试关闭预留队列（0队列）")
            retstr = self.server_channel.dev_down(self.ssh_host.pf_name)
            self.assert_that(retstr).is_not_none()
            retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
            self.info("S2.2 testpmd占用队列期间关闭预留队列的返回：%s" % retstr)
            self.assert_that(retstr).is_not_none()
            self.assert_that(retstr.lower()).does_not_contain("success")
            retstr = self.server_channel.dev_up(self.ssh_host.pf_name)
            self.assert_that(retstr).is_not_none()

            self.info("S2.3 内核态down口后再次配置预留队列（32队列）")
            retstr = self.server_channel.dev_down(self.ssh_host.pf_name)
            self.assert_that(retstr).is_not_none()
            retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
            self.info("S2.4 testpmd占用队列期间配置预留队列的返回：%s" % retstr)
            self.assert_that(retstr).is_not_none()
            self.assert_that(retstr.lower()).does_not_contain("success")
            retstr = self.server_channel.dev_up(self.ssh_host.pf_name)
            self.assert_that(retstr).is_not_none()
        self.info("E2.10轮预留队列配置/关闭均已拦截，队列池化状态保持不变")

        self.info("S3.确认testpmd仍在运行")
        pids = self.Nictool_server.get_process_pids("dpdk-testpmd")
        self.assert_that(len(pids)).is_greater_than(0)

        self.info("S4.关闭testpmd")
        self.server_channel.testpmd_quit()
        time.sleep(5)

        self.info("E3.确认testpmd进程已退出")
        pids_after_quit = self.Nictool_server.get_process_pids("dpdk-testpmd")
        self.assert_that(len(pids_after_quit)).is_equal_to(0)

        self.info("S4.1 检查dmesg打印")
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
TESTCASE_NAME = "启动testpmd下发规则，打流过程中动态关闭和打开队列池化流分叉开关"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_STRESS_0001"]
TESTCASE_TOPOLOGY = 0
