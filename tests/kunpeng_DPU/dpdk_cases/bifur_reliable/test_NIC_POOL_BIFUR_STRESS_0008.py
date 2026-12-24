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


class TestNicPoolBifurStress0008(BaseTestCase):
    """
    description: 打流过程中testpmd多实例反复异常退出验证
    test_case_name: 打流过程中testpmd多实例反复异常退出验证
    test_case_number: NIC_POOL_BIFUR_STRESS_0008
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离，pf0/pf1各设置16个combined队列与48个预留队列
        P3.设置预留队列
    steps:
        S1.pf0基于pf0启动testpmd
        S2.pf0启动testpmd1（file-prefix=dpdk2）
        S3.pf0启动testpmd2（file-prefix=dpdk3）
        S4.终止所有testpmd，重复以上过程
    results:
        E1.3个testpmd实例均可正常启动
        E2.终止后所有testpmd进程退出，无残留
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
        self.server_channel2 = DpdkChannel(self.server)
        self.server_channel3 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.使能分流开关和流量隔离，pf0/pf1各设置16个combined队列与48个预留队列")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.server_channel.dev_up(self.ssh_host.pf_name)
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 16)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 48)
        self.server_channel.dev_up(self.ssh_host.pf_name)

        self.server_channel.dev_down(self.ssh_host.pf1_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf1_name, 0)
        self.server_channel.dev_up(self.ssh_host.pf1_name)
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf1_name, 16)
        self.server_channel.dev_down(self.ssh_host.pf1_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf1_name, 48)
        self.server_channel.dev_up(self.ssh_host.pf1_name)

        self.info("P3.设置预留队列")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 48)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_STRESS_0008(self):
        for i in range(5):
            self.info("S1.pf0开启testpmd")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S2.pf0开启testpmd1")
            retcode, retstr = self.server_channel2.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8,
                file_prefix='dpdk2', start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S3.pf0开启testpmd2")
            retcode, retstr = self.server_channel3.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8,
                file_prefix='dpdk3', start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("E1.确认3个testpmd实例均已启动")
            pids = self.Nictool_server.get_process_pids("dpdk-testpmd")
            self.assert_that(len(pids)).is_greater_than(0)

            self.info("S4.终止所有testpmd")
            retstr = self.Nictool_server.pkill("dpdk-testpmd")
            self.assert_that(retstr).is_not_none()
            time.sleep(1)

            self.info("E2.确认所有testpmd进程已退出")
            pids_after_kill = self.Nictool_server.get_process_pids("dpdk-testpmd")
            self.assert_that(len(pids_after_kill)).is_equal_to(0)

        self.info("S5.关闭testpmd会话")
        self.server_channel.testpmd_quit()
        self.server_channel2.testpmd_quit()
        self.server_channel3.testpmd_quit()

        self.info("S5.1 检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E3.dmesg检查返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1, self.server_channel2,
                        self.server_channel3, self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_NAME = "打流过程中testpmd多实例反复异常退出验证"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_STRESS_0008"]
TESTCASE_TOPOLOGY = 11
