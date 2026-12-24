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
import random

# 旧用例 llt_port1 常量：testpmd 被测端口号
PORT_ID = 0


class TestDpdkNicLltMacFunc010(BaseTestCase):
    """
    description: 配置端口MAC
    test_case_name: 配置端口MAC
    test_case_number: DPDK_NIC_LLT_MAC_FUNC_010
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口1,2分别连接tesgine端口A,B口
        P2.启动testpmd
        P3.关闭混杂模式
        P4.开启报文二层转发模式
    steps:
        S1.启动testpmd查看端口状态
        S2.调用配置端口mac testpmd>mac_addr set <port_id> <mac_addr>
        S3.关闭混杂模式，查询端口信息
        S4.tesgine向端口发送MAC_ADDR的报文
        S5.tesgine向端口发送非MAC_ADDR的报文
        S6.重复执行2~5步骤，并将MAC_ADDR修改为另外一个MAC_ADDR2，并检测预期结果
    results:
        E1.MAC地址配置成功
        E2.混杂模式配置成功，端口MAC信息更新正确
        E3.报文可以正确接收
        E4.报文不能正确接收
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.端口1,2分别连接tesgine端口A,B口")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.获取对端端口MAC地址")
        self.port1_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.port1_mac).contains(":")

        self.info("P3.关闭DUT网口，PCI 切用户态")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retcode, _ = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

    def test_DPDK_NIC_LLT_MAC_FUNC_010(self):
        for data in observations:
            self.info("S1.开启testpmd")
            ret = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(ret).is_not_none()

            self.info("S1.停止收包")
            self.server_channel.testpmd_send_stop()

            self.info("S1.端口0 stop")
            retcode, _ = self.server_channel.testpmd_exec_cmd("port stop {}".format(PORT_ID))
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(5)

            self.info("P3.关闭端口混杂")
            retcode, _ = self.server_channel.testpmd_exec_cmd("set promisc {} off".format(PORT_ID))
            self.assert_that(retcode).is_equal_to(0)

            self.info("P4.开启报文二层转发模式")
            retcode, _ = self.server_channel.testpmd_exec_cmd("set fwd io")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.端口0 start")
            retcode, _ = self.server_channel.testpmd_exec_cmd("port start {}".format(PORT_ID))
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.开启scapy")
            self.Scapy.run_scapy()

            for mac_port in data["mac_port"]:
                self.info("S2.设置MAC地址%s" % mac_port)
                retcode, _ = self.server_channel.testpmd_exec_cmd(
                    "mac_addr set {} {}".format(PORT_ID, mac_port))
                self.assert_that(retcode).is_equal_to(0)

                self.info("E1.MAC地址配置成功")
                retcode, ret_str = self.Nictool_server.get_table_mac_info(
                    self.ssh_host.pf_hinic, table_type=int(data["hinic_ctype"]))
                self.assert_that(retcode).is_equal_to(0)
                self.assert_that(mac_port in ret_str).is_true()

                self.info("S4.构造目的MAC为%s的报文" % mac_port)
                data["eth_header"]["src"] = self.port1_mac
                data["eth_header"]["dst"] = mac_port
                eth_head = self.Scapy.set_eth_header(data["eth_header"])
                self.assert_that(eth_head).contains("Ether")

                self.info("S4.设置IP层参数")
                data["ip_header"]["len"] = 1500 - 14
                ip_head = self.Scapy.set_ip_header(data["ip_header"])
                self.assert_that(ip_head).contains("IP")

                self.info("S4.设置data参数")
                data_len = 1500 - 14 - 20
                data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
                self.assert_that(data_head).contains("*")

                self.info("S4.构造完整报文流")
                pkt_header = [eth_head, ip_head, data_head]
                self.assert_that(len(pkt_header)).is_equal_to(3)
                self.Scapy.constrct_complete_packet(pkt_header)

                self.info("S4.清除统计信息")
                retcode, _ = self.server_channel.testpmd_exec_cmd(
                    "clear port stats {}".format(PORT_ID))
                self.assert_that(retcode).is_equal_to(0)

                self.info("S4.读取发送前的 rx packets 数量统计")
                rx_pkt_bef = self.server_channel.testpmd_show_port(
                    PORT_ID, data["stats"], data["rx_pattern"])
                self.assert_that(rx_pkt_bef).is_greater_than_or_equal_to(0)

                self.info("S4.testpmd开启发包功能")
                self.server_channel.testpmd_send_start()
                time.sleep(5)

                self.info("S4.通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

                self.info("E3.目的MAC匹配时收包数增加 send_num")
                rx_pkt_aft = self.server_channel.testpmd_show_port(
                    PORT_ID, data["stats"], data["rx_pattern"])
                self.assert_that(rx_pkt_aft - rx_pkt_bef).is_equal_to(data["send_num"])

                self.info("S5.再次清除统计信息")
                retcode, _ = self.server_channel.testpmd_exec_cmd(
                    "clear port stats {}".format(PORT_ID))
                self.assert_that(retcode).is_equal_to(0)

                self.info("S5.读取发送前的 rx packets 数量统计")
                rx_pkt_bef_1 = self.server_channel.testpmd_show_port(
                    PORT_ID, data["stats"], data["rx_pattern"])
                self.assert_that(rx_pkt_bef_1).is_greater_than_or_equal_to(0)

                self.info("S5.构造目的MAC为%s的报文" % data["MAC_else"])
                data["eth_header"]["src"] = self.port1_mac
                data["eth_header"]["dst"] = data["MAC_else"]
                eth_head = self.Scapy.set_eth_header(data["eth_header"])
                self.assert_that(eth_head).contains("Ether")

                self.info("S5.设置IP层参数")
                data["ip_header"]["len"] = 1500 - 14
                ip_head = self.Scapy.set_ip_header(data["ip_header"])
                self.assert_that(ip_head).contains("IP")

                self.info("S5.设置data参数")
                data_len = 1500 - 14 - 20
                data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
                self.assert_that(data_head).contains("*")

                self.info("S5.构造完整报文流")
                pkt_header = [eth_head, ip_head, data_head]
                self.Scapy.constrct_complete_packet(pkt_header)

                self.info("S5.通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

                self.info("E4.目的MAC不匹配时收包数不增加")
                rx_pkt_aft_1 = self.server_channel.testpmd_show_port(
                    PORT_ID, data["stats"], data["rx_pattern"])
                self.assert_that(rx_pkt_aft_1 - rx_pkt_bef_1).is_equal_to(0)

            self.info("S6.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S7.关闭scapy")
            self.Scapy.exit_scapy()

            self.info("S8.网卡切内核态")
            retcode, _ = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S9.检查dmesg打印")
            retcode, _ = self.server_channel.dmesg_check()
            self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {
        "sub_testcase": "DPDK_NIC_LLT_MAC_FUNC_010_0001", "send_num": 10, "send_percentage": 0.12,
        "rx_pattern": "RX-packets", "stream_name": "ipv4_vlan", "stats": "stats", "off": "off",
        "burst_time": 3, "stop_action": "stop", "start_action": "start", "tes_mac": "",
        "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "rx_cksum": "--enable-rx-cksum",
        "eth_header": {"src": "", "dst": "", "type": '0x0800'},
        "ip_header": {"version": "4", "len": 1500 - 14, "proto": 253, "chksum": None},
        "data_value_len": 1500 - 14 - 20,
        "pcap_filename_t": r"/home/local/pcap/LLT_FWD_MODE_010.pcap", "TX_PATTERN": "TX-packets",
        "pcap_filename_f": r"/home/local/pcap/LLT_FWD_MODE_010_cs.pcap", "rx_error": "RX-errors",
        "length": 1518, "port_stats": "stats",
        "mac_port": ["", "", "",
                     "", ""],
        "MAC_else": "", "hinic_ctype": "0"
    }
]
