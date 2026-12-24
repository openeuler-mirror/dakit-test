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

# 旧用例 llt_port1 常量：testpmd 被测端口号
PORT_ID = 0


class TestNicPoolBifurRestrictFunc0003(BaseTestCase):
    """
    description: dpdk进程起来后，修改mac地址验证
    test_case_name: dpdk进程起来后，修改mac地址验证
    test_case_number: NIC_POOL_BIFUR_RESTRICT_FUNC_0003
    version: 1.0
    author: TestMate
    preconditions:
        P1.已分配队列个数为32
        P2.使能队列池化流量分叉功能
    steps:
        S1.启动testpmd
        S2.在内核态修改mac地址
        S3.在用户态查询mac地址
        S4.在用户态修改mac地址
        S5.在用户态再次查询mac地址
        S6.退出testpmd
        S7.内核态恢复原mac地址
        S8.检查dmesg打印
    results:
        E1.MAC地址配置成功
        E2.用户态修改不生效
        E3.用户态mac地址与内核态设置的一致
        E4.mac恢复成功，dmesg无异常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.已分配队列个数为32")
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
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.assert_that(retstr).is_not_none()
        self.server_channel.dev_up(self.ssh_host.pf_name)
        retcode, retstr = self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.assert_that(retcode).is_equal_to(0)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.assert_that(retstr).is_not_none()
        self.server_channel.dev_up(self.ssh_host.pf_name)

    def test_NIC_POOL_BIFUR_RESTRICT_FUNC_0003(self):
        pf_name = self.ssh_host.pf_name

        for data in observations:
            self.info("S1.开启testpmd")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S2.内核态设置MAC地址为%s" % data["mac_port"])
            retstr = self.server_channel.dpdk_send_recv(
                "ifconfig {} hw ether {}".format(pf_name, data["mac_port"]))
            self.assert_that(retstr).is_not_none()

            self.info("S3.用户态查看MAC地址，配置成功")
            retcode, retstr = self.Nictool_server.get_table_mac_info(
                self.ssh_host.pf_hinic, table_type=int(data["hinic_ctype"]))
            self.assert_that(retcode).is_equal_to(0)
            self.info("E1.用户态查询到的MAC表包含%s" % data["mac_port"])
            self.assert_that(retstr).contains(data["mac_port"])

            self.info("S4.用户态设置MAC地址为%s" % data["mac_port1"])
            retcode, retstr = self.server_channel.testpmd_set_mac(PORT_ID, data["mac_port1"])
            self.assert_that(retcode).is_equal_to(0)

            self.info("S5.用户态再次查看MAC地址，预期修改不生效")
            retcode, retstr = self.Nictool_server.get_table_mac_info(
                self.ssh_host.pf_hinic, table_type=int(data["hinic_ctype"]))
            self.assert_that(retcode).is_equal_to(0)
            self.info("E2.用户态MAC表中不包含%s" % data["mac_port1"])
            self.assert_that(retstr).does_not_contain(data["mac_port1"])
            self.assert_that(retstr).contains(data["mac_port"])

            self.info("S6.退出testpmd")
            self.server_channel.testpmd_quit()
            pids = self.Nictool_server.get_process_pids("dpdk-testpmd")
            self.assert_that(pids).is_empty()

            self.info("S7.内核态恢复原MAC地址%s" % data["old_mac"])
            retstr = self.server_channel.dpdk_send_recv(
                "ifconfig {} hw ether {}".format(pf_name, data["old_mac"]))
            self.assert_that(retstr).is_not_none()

        self.info("S8.检查dmesg打印")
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
TESTCASE_FEATURE = "DPDK_NIC"
TESTCASE_NAME = "NIC_POOL_BIFUR_RESTRICT_FUNC_0003"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_RESTRICT_FUNC_0003"]
TESTCASE_TOPOLOGY = 5
# ----------------------------------------------------------测试用例样本点变量---------------------------------------------


observations = [
                {"sub_testcase": TESTCASE_NUMBER[0] + "_0001", "send_num": 10, "send_percentage": 0.12,
                 "mac_port": "",
                 "mac_port1": "",
                 "old_mac": "",
                 "hinic_ctype": "0"}
        ]
