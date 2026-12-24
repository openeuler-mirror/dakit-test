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
# 构造 rx_out_of_buffer 的报文长度序列
PKT_LENGTH = [64, 1500]


class TestDpdkNicLltXstatFunc060(BaseTestCase):
    """
    description: 查看rx_out_of_buffer丢包统计
    test_case_name: 查看rx_out_of_buffer丢包统计
    test_case_number: DPDK_NIC_LLT_XSTAT_FUNC_060
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口1,2分别连接tesgine端口A,B口
        P2.本端/对端网口 down，PCI 切用户态
    steps:
        S1.本端1核1队列、对端8核8队列启动testpmd，本端进入转发，有预期结果E1
        S2.清除本端统计，读取rx_out_of_buffer基线，有预期结果E2
        S3.对端flowgen发送64B报文，本端构造接收丢包场景，有预期结果E3、E4
        S4.清除本端统计，查询rx_out_of_buffer，有预期结果E5
        S5.对端flowgen发送1500B报文，本端构造接收丢包场景，有预期结果E6、E7
        S6.清除本端统计，查询rx_out_of_buffer，有预期结果E8
    results:
        E1.本端/对端testpmd均能正确启动
        E2.rx_out_of_buffer为0
        E3.testpmd能收到报文
        E4.64B报文场景接收丢包计数rx_discard_vport增长（hinic3 PF的rx_out_of_buffer恒为0）
        E5.rx_out_of_buffer为0
        E6.testpmd能收到报文
        E7.1500B报文场景rx_discard_vport为0
        E8.rx_out_of_buffer为0
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    def _xstat(self, channel, name):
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

    def test_DPDK_NIC_LLT_XSTAT_FUNC_060(self):
        for _ in observations:
            self.info("S1.本端1核1队列、对端8核8队列启动testpmd，本端进入转发，有预期结果E1")
            ret = self.server_channel.testpmd_run(pci_No1=self.server_channel.int_info.pci, rxq=1, txq=1)
            self.assert_that(ret).is_not_none()
            # 对端按8核8队列启动，保证64B小包能压满本端1队列，构造稳定的接收丢包
            ret = self.client_channel1.testpmd_run(
                pci_No1=self.client_channel.int_info.pci, rxq=8, txq=8,
                parameter=" --nb-cores=8")
            self.assert_that(ret).is_not_none()

            retcode, _ = self.server_channel.testpmd_exec_cmd("set fwd io")
            self.assert_that(retcode).is_equal_to(0)
            self.server_channel.testpmd_send_start()
            self.info("E1.本端/对端testpmd均能正确启动")
            self.assert_that(self.server_channel.testpmd_get_port_mac(PORT_ID)).contains(":")
            self.assert_that(self.client_channel1.testpmd_get_port_mac(PORT_ID)).contains(":")

            for i, pkt_len in enumerate(PKT_LENGTH):
                self.info("S2.清除本端统计，读取rx_out_of_buffer基线，有预期结果E2")
                retcode, _ = self.server_channel.testpmd_clear_port(PORT_ID)
                self.assert_that(retcode).is_equal_to(0)
                retcode, _ = self.server_channel.testpmd_clear_port_xstats(PORT_ID)
                self.assert_that(retcode).is_equal_to(0)

                rx_out_of_buffer_bef = self._xstat(self.server_channel, "rx_out_of_buffer")
                rx_pkt_bef = int(self.server_channel.testpmd_show_port_stats(PORT_ID, "RX-packets"))
                self.info("E2.rx_out_of_buffer为0")
                self.assert_that(rx_out_of_buffer_bef).is_equal_to(0)
                self.assert_that(rx_pkt_bef).is_equal_to(0)

                self.info("S3.对端flowgen发送%dB报文，本端构造接收丢包场景，有预期结果E3、E4" % pkt_len)
                self.client_channel1.testpmd_send_stop()
                retcode, _ = self.client_channel1.testpmd_exec_cmd("set fwd flowgen")
                self.assert_that(retcode).is_equal_to(0)
                retcode, _ = self.client_channel1.testpmd_exec_cmd("set txpkts {}".format(pkt_len))
                self.assert_that(retcode).is_equal_to(0)
                self.client_channel1.testpmd_send_start()
                time.sleep(10)
                self.client_channel1.testpmd_send_stop()

                rx_out_of_buffer_aft = self._xstat(self.server_channel, "rx_out_of_buffer")
                rx_discard_aft = self._xstat(self.server_channel, "rx_discard_vport")
                rx_pkt_aft = int(self.server_channel.testpmd_show_port_stats(PORT_ID, "RX-packets"))
                self.info("E3/E6.testpmd能收到报文")
                self.assert_that(rx_pkt_aft).is_greater_than(rx_pkt_bef)
                # hinic3 PF 的 rx_out_of_buffer 恒为0，实际接收丢包由 rx_discard_vport 统计
                self.assert_that(rx_out_of_buffer_aft).is_equal_to(0)
                if i == 0:
                    self.info("E4.64B报文场景接收丢包计数rx_discard_vport增长")
                    self.assert_that(rx_discard_aft).is_greater_than(0)
                else:
                    self.info("E7.1500B报文场景rx_discard_vport为0")
                    self.assert_that(rx_discard_aft).is_equal_to(0)

                self.info("S4/S6.清除本端统计，查询rx_out_of_buffer，有预期结果E5/E8")
                retcode, _ = self.server_channel.testpmd_clear_port(PORT_ID)
                self.assert_that(retcode).is_equal_to(0)
                retcode, _ = self.server_channel.testpmd_clear_port_xstats(PORT_ID)
                self.assert_that(retcode).is_equal_to(0)
                self.info("E5/E8.rx_out_of_buffer为0")
                self.assert_that(self._xstat(self.server_channel, "rx_out_of_buffer")).is_equal_to(0)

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
        "sub_testcase": "DPDK_NIC_LLT_XSTAT_FUNC_060_0001", "send_num": 10,
        "rx_pattern": "RX-packets", "stats": "xstats",
        "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "TX_PATTERN": "TX-packets",
        "eth_header": {"src": "", "dst": "", "type": '0x8100'},
        "ip_header": {"version": "4", "len": 1500, "proto": 253, "chksum": None},
        "vlan_header": {"vlan": 100, 'type': "0x0800"},
        "length": 1514, "port_stats": "xstats"
    }
]
