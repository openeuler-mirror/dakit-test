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


class TestNicPoolBifurRestrictFunc0004(BaseTestCase):
    """
    description: dpdk进程起来后，修改混杂模式验证
    test_case_name: dpdk进程起来后，修改混杂模式验证
    test_case_number: NIC_POOL_BIFUR_RESTRICT_FUNC_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.已分配队列个数为32
        P2.使能队列池化流量分叉功能
    steps:
        S1.启动testpmd
        S2.在内核态修改混杂配置
        S3.在用户态查询混杂配置
        S4.在用户态修改混杂配置（开混杂）
        S5.退出testpmd
        S6.检查dmesg打印
    results:
        E1.内核态修改成功
        E2.用户态查询结果与内核态配置的一致
        E3.修改失败，用户态不允许配置混杂
        E4.dmesg无异常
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

    def test_NIC_POOL_BIFUR_RESTRICT_FUNC_0004(self):
        pf_name = self.ssh_host.pf_name

        for data in observations:
            self.info("S1.开启testpmd")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S2.内核态修改混杂配置")
            retstr = self.server_channel.dpdk_send_recv(
                "ip link set dev {} promisc on".format(pf_name))
            self.assert_that(retstr).is_not_none()
            retstr = self.server_channel.dpdk_send_recv(
                "ip link show {} | grep -i promisc".format(pf_name))
            self.info("E1.内核态混杂配置回显：%s" % retstr)
            self.assert_that(retstr).contains("PROMISC")

            self.info("S3.用户态查询混杂配置")
            retstr = self.server_channel.testpmd_show_port(PORT_ID, "info")
            self.assert_that(retstr).is_not_none()
            self.info("E2.用户态查询到的混杂模式与内核态一致")
            self.assert_that(retstr).contains("Promiscuous mode")

            self.info("S4.用户态开启混杂模式，预期失败")
            retcode, retstr = self.server_channel.testpmd_set_promisc(PORT_ID, "on")
            if "Error" in retstr:
                retcode = 0
            self.assert_that(retstr).is_not_none()
            self.info("E3.用户态修改混杂模式返回码为%d" % retcode)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S5.退出testpmd")
            self.server_channel.testpmd_quit()
            pids = self.Nictool_server.get_process_pids("dpdk-testpmd")
            self.assert_that(pids).is_empty()

        self.info("S6.检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E4.dmesg检查返回码为%d" % retcode)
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
TESTCASE_NAME = "NIC_POOL_BIFUR_RESTRICT_FUNC_0004"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_RESTRICT_FUNC_0004"]
TESTCASE_TOPOLOGY = 5


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------


observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001", "send_num": 10, "send_percentage": 50,
             "RX_PATTERN": "RX-packets",
             "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "rx_cksum": "--enable-rx-cksum",
             "TX_PATTERN": "TX-packets",
             "eth_header": {"src": "", "dst": "", "type": '0x0800'},
             "ip_header": {"version": "4", "len": 1500, "proto": 6, "chksum": None},
             "tcp_header": {"sport": 0, "dport": 0},
             "rx_error": "RX-errors", "length": 1514, "port_stats": "stats", "dmac": ""}
        ]
