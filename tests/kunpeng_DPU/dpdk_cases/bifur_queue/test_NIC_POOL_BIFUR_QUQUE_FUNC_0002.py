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


class TestNicPoolBifurQuqueFunc0002(BaseTestCase):
    """
    description: dpdk映射队列后，修改预留队列失败验证
    test_case_name: dpdk映射队列后，修改预留队列失败验证
    test_case_number: NIC_POOL_BIFUR_QUQUE_FUNC_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.启动testpmd，占用32个队列
        S2.在内核态修改队列为16
        S3.在内核态修改预留队列为48，改大，期望失败
        S4.在内核态修改预留队列为16，改小，期望失败
        S5.在内核态修改预留队列为0，期望失败
        S6.关闭testpmd并检查dmesg
    results:
        E1.testpmd启动成功
        E2.内核态队列修改成功
        E3.修改预留队列失败，预留队列个数保持32不变
        E4.修改预留队列失败，预留队列个数保持32不变
        E5.修改预留队列失败，预留队列个数保持32不变
        E6.dmesg无异常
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

    def test_NIC_POOL_BIFUR_QUQUE_FUNC_0002(self):
        for data in observations:
            self.info("S0.查询当前预留队列个数")
            retstr = self.server_channel.dpdk_send_recv(
                "hinicadm3 traffic_bifur -i {} -t queue -q".format(self.ssh_host.pf_name))
            match = re.search(r"current_queues:\s*(\d+)", retstr)
            self.assert_that(match).is_not_none()
            self.assert_that(int(match.group(1))).is_equal_to(32)

            self.info("S1.开启testpmd，占用32个队列")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=32, txq=32, nb_cores=8,
                start=False)
            self.info("E1.testpmd启动返回码为%d" % retcode)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S2.在内核态修改队列为16")
            retcode, retstr = self.Nictool_server.set_cur_combined_num(
                self.ssh_host.pf_name, 16)
            self.assert_that(retcode).is_equal_to(0)
            preset_num = self.Nictool_server.get_preset_combined_num(self.ssh_host.pf_name)
            self.info("E2.查询到的内核态队列个数为%d" % preset_num)
            self.assert_that(preset_num).is_equal_to(16)

            self.info("S3.在内核态修改预留队列为48，改大，期望失败")
            self.server_channel.dev_down(self.ssh_host.pf_name)
            retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 48)
            self.server_channel.dev_up(self.ssh_host.pf_name)
            self.info("E3.修改预留队列为48的回显：%s" % retstr)
            self.assert_that(("success" in retstr) or ("Now port" in retstr)).is_equal_to(False)

            self.info("S4.在内核态修改预留队列为16，改小，期望失败")
            self.server_channel.dev_down(self.ssh_host.pf_name)
            retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 16)
            self.server_channel.dev_up(self.ssh_host.pf_name)
            self.info("E4.修改预留队列为16的回显：%s" % retstr)
            self.assert_that(("success" in retstr) or ("Now port" in retstr)).is_equal_to(False)

            self.info("S5.在内核态修改预留队列为0，期望失败")
            self.server_channel.dev_down(self.ssh_host.pf_name)
            retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
            self.server_channel.dev_up(self.ssh_host.pf_name)
            self.info("E5.修改预留队列为0的回显：%s" % retstr)
            self.assert_that(("success" in retstr) or ("Now port" in retstr)).is_equal_to(False)

            self.info("S5.1 确认失败修改后预留队列个数仍为32")
            retstr = self.server_channel.dpdk_send_recv(
                "hinicadm3 traffic_bifur -i {} -t queue -q".format(self.ssh_host.pf_name))
            match = re.search(r"current_queues:\s*(\d+)", retstr)
            self.assert_that(match).is_not_none()
            self.assert_that(int(match.group(1))).is_equal_to(32)

            self.info("S6.关闭testpmd")
            self.server_channel.testpmd_quit()

        self.info("S6.1 检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E6.dmesg检查返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_NAME = "dpdk映射队列后，修改预留队列失败验证"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_QUQUE_FUNC_0002"]
TESTCASE_TOPOLOGY = 0


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001",

             }
        ]
