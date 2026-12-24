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


class TestDpdkNicLltLinkFecFunc010(BaseTestCase):
    """
    description: dpdk能设置FEC
    test_case_name: dpdk能设置FEC
    test_case_number: DPDK_NIC_LLT_LINK_FEC_FUNC_010
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.关闭自适应：hinicadm3 self_adaption -i hinic0 -p 0 -s off，启动dpdk-testpmd
        S2.dpdk依次设置off、baser、rs模式
    results:
        E1.能够正确启动
        E2.成功响应建链、查询到对应的fec模式正确
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境已经搭建完毕，dpdk可以正常使用")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        # 报文 IP 由平台 env.attr 注入（键名 pf_ipv4 / port_ipv4），缺失时用例跳过
        self.pf_ipv4 = getattr(self.ssh_host, "pf_ipv4", None)
        self.port_ipv4 = getattr(self.ssh_client, "port_ipv4", None)

    def test_DPDK_NIC_LLT_LINK_FEC_FUNC_010(self):
        if not (self.pf_ipv4 and self.port_ipv4):
            pytest.skip("两端 IPv4 未注入：需要 ssh_host.pf_ipv4 / ssh_client.port_ipv4")

        self.info("P2.关闭网口的自适应和自协商")
        retstr = self.server_channel.dpdk_send_recv(
            "hinicadm3 self_adaption -i {} -p 0 -s off".format(self.ssh_host.pf_hinic))
        self.assert_that(retstr).does_not_contain("No such device")

        self.info("P3.查询网口的FEC编码能力")
        fec_output = self.Nictool_server.ethtool(self.ssh_host.pf_name, "--show-fec")
        fec_encodings_line = re.findall(r"Configured FEC encodings:\s*(.*)", fec_output)
        self.assert_that(fec_encodings_line).is_not_empty()
        self.fec_encodings = fec_encodings_line[0].split()

        self.info("P4.关闭PF网口并把PCI切到用户态")
        retstr = self.server_channel.dev_down(self.ssh_host.pf_name)
        self.assert_that(retstr).is_not_none()
        retcode, retstr = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

        for data in observations:
            self.info("S1.开启testpmd")
            output = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(output).is_not_none()
            time.sleep(2)

            for fec_mode in self.fec_encodings:
                self.info("S2.设置fec mode")
                if fec_mode == "LLRS":
                    pci_id = self.ssh_host.pf_pci_num.split(":", 1)[1]
                    lspci_out = self.server_channel.dpdk_send_recv(
                        "lspci | grep {}".format(pci_id))
                    device_id_list = re.findall(r"Device\s+([0-9a-fA-F]+)", lspci_out)
                    device_id = device_id_list[0] if device_id_list else ""
                    if device_id == "0230":
                        self.info("1825非DPDK26.03版本不支持设置llrs")
                        continue
                    else:
                        self.info("设置fec mode llrs")

                retcode, retstr = self.server_channel.testpmd_exec_cmd(
                    "set port 0 fec_mode {}".format(fec_mode.lower()))
                self.assert_that(retcode).is_equal_to(0)

                retcode, retstr = self.Nictool.ethtool_set_fec(
                    self.ssh_client.port_name, fec_mode)
                self.assert_that(retcode).is_equal_to(0)
                time.sleep(10)

                self.info("S3.查询fec模式")
                fec = self.server_channel.testpmd_show_port(0, "fec_mode")
                fec = fec.replace("\r", " ").replace("\n", " ")
                self.info("E2.成功响应建链、查询到对应的fec模式正确")
                self.assert_that(fec.lower()).contains(fec_mode.lower())

                self.info("S4.设置报文Eth层参数")
                data["eth_header"]["dst"] = self.ssh_host.pf_pci_mac
                eth_head = self.Scapy.set_eth_header(data["eth_header"])
                self.assert_that(eth_head).is_not_empty()

                self.info("S5.设置IP层参数")
                data["ip_header"]["src"] = self.port_ipv4
                data["ip_header"]["dst"] = self.pf_ipv4
                ip_head = self.Scapy.set_ip_header(data["ip_header"])
                self.assert_that(ip_head).is_not_empty()

                self.info("S6.设置VLAN层参数")
                vlan_head = self.Scapy.set_vlan_header(data["vlan_header"])
                self.assert_that(vlan_head).is_not_empty()

                self.info("S7.设置data参数")
                data_head = self.Scapy.set_data_value(str(0), 1514 - 14 - 20)
                self.assert_that(data_head).is_not_empty()

                self.info("S8.构造完整报文流")
                self.Scapy.run_scapy()
                pkt_header = [eth_head, vlan_head, ip_head, data_head]
                self.Scapy.constrct_complete_packet(pkt_header)

                self.info("S9.清除统计信息")
                retcode, retstr = self.server_channel.testpmd_exec_cmd("clear port stats 0")
                self.assert_that(retcode).is_equal_to(0)
                retcode, retstr = self.server_channel.testpmd_exec_cmd("clear port xstats 0")
                self.assert_that(retcode).is_equal_to(0)

                self.info("S10.读取发送前的rx packets数量统计")
                rx_pkt_bef = self.server_channel.testpmd_show_port(
                    0, data["stats"], data["rx_pattern"])

                self.info("S11.读取发送前的rx bytes数量统计")
                rx_bytes_bef = self.server_channel.testpmd_show_port(
                    0, data["stats"], data["rx_bytes"])
                self.assert_that(rx_bytes_bef).is_not_none()

                self.info("S12.testpmd开启发包功能")
                self.server_channel.testpmd_send_start()

                self.info("S13.通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                        count=data["send_num"])

                self.info("S14.读取发送后的rx packets数量统计")
                rx_pkt_aft = self.server_channel.testpmd_show_port(
                    0, data["stats"], data["rx_pattern"])

                self.info("E2.检查报文统计是否增加")
                self.assert_that(int(rx_pkt_aft) - int(rx_pkt_bef)).is_greater_than_or_equal_to(
                    data["send_num"])

            self.info("S15.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("P5.网卡切回内核态、恢复自适应并检查dmesg打印")
            retcode, retstr = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)
            retstr = self.server_channel.dpdk_send_recv(
                "hinicadm3 self_adaption -i {} -p 0 -s on".format(self.ssh_host.pf_hinic))
            self.assert_that(retstr).does_not_contain("No such device")
            retcode, retstr = self.server_channel.dmesg_check()
            self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {"sub_testcase": "DPDK_NIC_LLT_LINK_FEC_FUNC_010_0001", "send_num": 10,
     "send_percentage": 0.12, "rx_pattern": "RX-packets", "stream_name": "ipv4_vlan",
     "stats": "stats", "off": "off", "burst_time": 3, "stop_action": "stop",
     "start_action": "start", "tes_mac": "", "rx_bytes": "RX-bytes",
     "tx_bytes": "TX-bytes", "rx_cksum": "--enable-rx-cksum",
     "pcap_filename_t": r"/home/local/pcap/DPDK_NIC_LLT_XSTAT_FUNC_010",
     "TX_PATTERN": "TX-packets",
     "pcap_filename_f": r"/home/local/pcap/DPDK_NIC_LLT_XSTAT_FUNC_010",
     "rx_error": "RX-errors",
     "eth_header": {"src": "", "dst": "", "type": "0x8100"},
     "ip_header": {"version": "4", "len": 1500, "proto": 253, "chksum": None},
     "vlan_header": {"vlan": 100, "type": "0x0800"},
     "length": 1518, "port_stats": "stats"}
]
