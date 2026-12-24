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

# testpmd 被测端口号
PORT_ID = 0


class TestDpdkNicLltXstatFunc050(BaseTestCase):
    """
    description: 支持查询接收丢包(rx_discard_vport)、mac_rx_pause_num、mac_tx_pause_num
    test_case_name: 支持查询rx_discard_phy、mac_rx_pause_num，mac_tx_pause_num
    test_case_number: DPDK_NIC_LLT_XSTAT_FUNC_050
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口1,2分别连接tesgine端口A,B口
        P2.本端/对端网口 down，PCI 切用户态
    steps:
        S1.对端启动dpdk-testpmd 8核8队列，本端启动dpdk 1核1队列，有预期结果E1
        S2.清除本端/对端统计，读取rx_discard_vport、mac_tx_pause_num、mac_rx_pause_num基线，有预期结果E2
        S3.对端设置txonly模式并指定64B小包，本端设置io模式；本端先启动转发，对端再大量打流5s，随后停止打流, 分别查询本端/对端xstats，有预期结果E3
        S4.停止打流后清空统计并查询，有预期结果E4
    results:
        E1.本端/对端testpmd均能正确启动
        E2.本端/对端的mac_rx_pause_num为0
        E3.对端的mac_rx_pause_num和本端的mac_tx_pause_num计数增长一致，本端的rx_discard_vport增长
        E4.本端rx_discard_vport、本端mac_tx_pause_num、对端mac_rx_pause_num计数为0
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    def _xstat(self, channel: DpdkChannel, name):
        value = channel.testpmd_show_port_xstats(PORT_ID, name)
        self.assert_that(value).is_not_none()
        return int(value)

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.端口1,2分别连接tesgine端口A,B口")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.server_channel.dmesg_check()
        self.client_channel.dmesg_check()

        self.info("P2.关闭本端网口，PCI 切用户态")
        self.server_channel.dev_down(self.server_channel.int_info.logic)
        retcode, _ = self.server_channel.change_pci_to_igb(self.server_channel.int_info.pci)
        self.assert_that(retcode).is_equal_to(0)

        self.info("P3.关闭对端网口，PCI 切用户态")
        self.client_channel.dev_down(self.client_channel.int_info.logic)
        retcode, _ = self.client_channel.change_pci_to_igb(self.client_channel.int_info.pci)
        self.assert_that(retcode).is_equal_to(0)

    def test_DPDK_NIC_LLT_XSTAT_FUNC_050(self):
        for _ in observations:
            self.info("S1.对端启动dpdk-testpmd 8核8队列，本端启动dpdk 1核1队列，有预期结果E1")
            ret = self.server_channel.testpmd_run(pci_No1=self.server_channel.int_info.pci, rxq=1, txq=1)
            self.assert_that(ret).is_not_none()
            ret = self.client_channel1.testpmd_run(pci_No1=self.client_channel.int_info.pci, rxq=8, txq=8)
            self.assert_that(ret).is_not_none()

            self.info("E1.本端/对端testpmd均能正确启动")
            self.assert_that(self.server_channel.testpmd_get_port_mac(PORT_ID)).contains(":")
            self.assert_that(self.client_channel1.testpmd_get_port_mac(PORT_ID)).contains(":")

            self.info("S2.清除本端/对端统计，读取rx_discard_vport、mac_tx_pause_num、mac_rx_pause_num基线，有预期结果E2")
            for channel in (self.server_channel, self.client_channel1):
                retcode, _ = channel.testpmd_clear_port_xstats(PORT_ID, timeout=5)
                self.assert_that(retcode).is_equal_to(0)

            rx_discard_vport_bef = self._xstat(self.server_channel, "rx_discard_vport")
            mac_tx_pause_num_bef = self._xstat(self.server_channel, "mac_tx_pause_num")
            mac_rx_pause_num_bef = self._xstat(self.client_channel1, "mac_rx_pause_num")
            self.info("E2.本端/对端的mac_rx_pause_num为0")
            self.assert_that(self._xstat(self.server_channel, "mac_rx_pause_num")).is_equal_to(0)
            self.assert_that(mac_rx_pause_num_bef).is_equal_to(0)

            self.info("S3.对端设置txonly模式并指定64B小包，本端设置io模式；本端先启动转发，对端再大量打流5s，随后停止打流")
            retcode, _ = self.server_channel.testpmd_exec_cmd("set fwd io", timeout=3)
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.client_channel1.testpmd_exec_cmd("set fwd txonly", timeout=3)
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.client_channel1.testpmd_exec_cmd("set txpkts 64", timeout=3)
            self.assert_that(retcode).is_equal_to(0)
            self.server_channel.testpmd_send_start()
            time.sleep(1)
            self.client_channel1.testpmd_send_start()
            time.sleep(5)
            self.client_channel1.testpmd_send_stop()

            self.info("S4.分别查询本端/对端xstats，有预期结果E3")
            rx_discard_vport_aft = self._xstat(self.server_channel, "rx_discard_vport")
            mac_tx_pause_num_aft = self._xstat(self.server_channel, "mac_tx_pause_num")
            mac_rx_pause_num_aft = self._xstat(self.client_channel1, "mac_rx_pause_num")
            self.info("E3.对端的mac_rx_pause_num和本端的mac_tx_pause_num计数增长一致，本端的rx_discard_vport增长")
            self.assert_that(rx_discard_vport_aft).is_greater_than(rx_discard_vport_bef)
            tx_pause_delta = mac_tx_pause_num_aft - mac_tx_pause_num_bef
            rx_pause_delta = mac_rx_pause_num_aft - mac_rx_pause_num_bef
            self.assert_that(tx_pause_delta).is_greater_than(0)
            self.assert_that(tx_pause_delta).is_equal_to(rx_pause_delta)

            self.info("S5.停止打流后清空统计并查询，有预期结果E4")
            for channel in (self.server_channel, self.client_channel1):
                retcode, _ = channel.testpmd_clear_port_xstats(PORT_ID, timeout=5)
                self.assert_that(retcode).is_equal_to(0)

            self.info("E4.本端rx_discard_vport、本端mac_tx_pause_num、对端mac_rx_pause_num计数为0")
            self.assert_that(self._xstat(self.server_channel, "rx_discard_vport")).is_equal_to(0)
            self.assert_that(self._xstat(self.server_channel, "mac_tx_pause_num")).is_equal_to(0)
            self.assert_that(self._xstat(self.client_channel1, "mac_rx_pause_num")).is_equal_to(0)

    def teardown_method(self):
        self.info("关闭本端/对端testpmd")
        self.server_channel.testpmd_quit()
        self.client_channel1.testpmd_quit()
        self.info("本端/对端网卡切回内核态")
        retcode, _ = self.server_channel.change_pci_to_hinic(self.server_channel.int_info.pci)
        self.assert_that(retcode).is_equal_to(0)
        retcode, _ = self.client_channel.change_pci_to_hinic(self.client_channel.int_info.pci)
        self.assert_that(retcode).is_equal_to(0)
        self.info("判断有无CPB泄露")
        retcode, _ = self.server_channel.check_oeid_num(self.ssh_host.pf_hinic, 2, "dpdk")
        self.assert_that(retcode).is_equal_to(0)
        self.info("检查dmesg打印")
        retcode, _ = self.server_channel.dmesg_check()
        self.assert_that(retcode).is_equal_to(0)
        retcode, _ = self.client_channel.dmesg_check()
        self.assert_that(retcode).is_equal_to(0)
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            channel.dpdk_channel_close()


observations = [
    {
        "sub_testcase": "DPDK_NIC_LLT_XSTAT_FUNC_050_0001", "send_num": 10,
        "rx_pattern": "RX-packets", "stats": "xstats",
        "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "TX_PATTERN": "TX-packets",
        "eth_header": {"src": "", "dst": "", "type": '0x8100'},
        "ip_header": {"version": "4", "len": 1500, "proto": 253, "chksum": None},
        "vlan_header": {"vlan": 100, 'type': "0x0800"},
        "length": 1514, "port_stats": "xstats"
    }
]
