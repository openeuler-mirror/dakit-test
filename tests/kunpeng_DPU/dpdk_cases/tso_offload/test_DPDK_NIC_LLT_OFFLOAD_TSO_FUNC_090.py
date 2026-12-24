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
import random
import re
import time


class TestDpdkNicLltOffloadTsoFunc090(BaseTestCase):
    """
    description: TSO切片后的尾片处理验证
    test_case_name: TSO切片后的尾片处理验证
    test_case_number: DPDK_NIC_LLT_OFFLOAD_TSO_FUNC_090
    version: 1.0
    author: TestMate
    preconditions:
        P1.搭建端到端测试环境
        P2.网卡初始化，成功加载驱动，网络通信正常
    steps:
        S1.被测网口作为Client发送端，配置MTU为N；同时将对端MTU配置成最大值
        S2.对端开启server服务，在发送端和服务端上开启抓包
        S3.发送端通过iperf发送指定数据量的报文
        S4.在接收端抓取报文，重点关注尾片是否处理正确
    results:
        E1.报文发送成功，内容一致
        E2.芯片对报文进行切片，尾片L2 payload如果不足46字节时，正确补零
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.搭建端到端测试环境")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.网卡初始化，成功加载驱动，网络通信正常")
        self.port_mac = self.ssh_client.port_pci_mac
        self.assert_that(self.port_mac).is_not_none()

        self.info("P3.网卡切用户态")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        ret = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num, bind_type="vfio-pci")
        self.assert_that(ret[0]).is_equal_to(0)

    def test_DPDK_NIC_LLT_OFFLOAD_TSO_FUNC_090(self):
        port_id = 0
        for data in observations:
            self.pcap_client_name = data["linux_pcap_path_name"]

            self.info("S1.开启testpmd，获取pf mac地址")
            self.assert_that(self.server_channel.testpmd_run(
                pci_No1=self.ssh_host.pf_pci_num)).contains("testpmd>")
            pf_mac = self.server_channel.testpmd_show_port(port_id, pattern="MAC address")
            self.assert_that(pf_mac).is_not_empty()

            self.info("S2.设置对端MTU值为{}，关闭对端lro和gro".format(data["mtu"]))
            ret = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["mtu"]))
            self.assert_that("No such device" in ret).is_false()
            ret = self.Nictool.ethtool_set_feature(self.ssh_client.port_name, "lro", "off")
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.Nictool.ethtool_set_feature(self.ssh_client.port_name, "gro", "off")
            self.assert_that(ret[0]).is_equal_to(0)

            for option in data["tso_option"]:
                self.info("S3.testpmd停止收包，所有端口stop，关闭端口混杂")
                self.server_channel.testpmd_send_stop()
                self.server_channel.testpmd_port_run(data["stop_action"], "all")
                self.server_channel.testpmd_set_promisc(port_id, data["off_action"])

                self.info("S4.设置csum outer-ip模式为hw")
                ret = self.server_channel.testpmd_set_csum_mode(
                    data["offload_option"], data["offload_mode"], port_id)
                self.assert_that(ret[0]).is_equal_to(0)

                self.info("S5.设置csum转发模式，option为ON时设置tso(mss)值")
                ret = self.server_channel.testpmd_set_mode("csum")
                self.assert_that(ret[0]).is_equal_to(0)
                if option == "ON":
                    ret = self.server_channel.testpmd_tso_set(data["mss"], port_id)
                    self.assert_that(ret[0]).is_equal_to(0)

                self.info("S6.开启scatter，所有端口start，设置mtu值")
                ret = self.server_channel.testpmd_port_config(
                    port_id=port_id, option="rx_offload scatter", value="on")
                self.assert_that(ret[0]).is_equal_to(0)
                self.server_channel.testpmd_port_run(data["start_action"], "all")
                self.server_channel.testpmd_set_mtu(port_id, value=data["mtu"])

                self.info("S7.开启scapy，设置报文Eth层参数")
                self.Scapy.run_scapy()
                data["outer_eth_header"]["src"] = self.port_mac
                data["outer_eth_header"]["dst"] = pf_mac
                outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
                self.assert_that(outer_eth_head).is_not_empty()

                self.info("S8.设置IP层、TCP层参数")
                outer_ip_head = self.Scapy.set_ip_header(data["outer_ip_header"])
                self.assert_that(outer_ip_head).is_not_empty()
                data["tcp_header"]["flags"] = "0x0010"
                tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
                self.assert_that(tcp_head).is_not_empty()

                self.info("S9.设置data参数，构造完整报文流")
                # 14代表eth层长度，20代表ip和tcp层长度
                data_len = data["length"] - 14 - 20 - 20
                data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
                self.assert_that(data_head).is_not_empty()
                pkt_header = [outer_eth_head, outer_ip_head, tcp_head, data_head]
                self.Scapy.constrct_complete_packet(pkt_header)

                self.info("S10.在对端开启tcpdump")
                self.Nictool.tcpdump(dev=self.ssh_client.port_name,
                                     filename=self.pcap_client_name)

                self.info("S11.发包前清理统计信息，开启发包功能")
                self.server_channel.testpmd_send_stop()
                ret = self.server_channel.testpmd_clear_port(port_id)
                self.assert_that(ret[0]).is_equal_to(0)
                time.sleep(1)
                self.server_channel.testpmd_send_start()
                time.sleep(3)

                self.info("S12.通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                        count=data["send_num"])
                time.sleep(2)

                self.info("E1.读取发送后的rx packets数量统计")
                rx_packet_num = self.server_channel.testpmd_show_port(
                    port_id, data["port_stats"], data["rx_packets"])
                self.assert_that(rx_packet_num).is_equal_to(data["send_num"])

                self.info("S13.在对端关闭tcpdump并解析报文长度")
                self.Nictool.tcpdump_close()
                len_list = self.Nictool.pcap_parse(
                    self.pcap_client_name, "frame.len",
                    filter_str="eth.src==%s" % pf_mac)
                self.assert_that(len_list).is_not_empty()

                self.info("E2.判断报文长度是否符合预期（切片）")
                retcode, err_list = self.server_channel.message_tso_len_compare(
                    len_list, data["mss"])
                if option == "ON":
                    self.assert_that(retcode).is_equal_to(0)

                    self.info("S14.解析尾片padding填充字段")
                    padding_ret = self.client_channel.dpdk_send_recv(
                        'tshark -r {} -V 2>/dev/null | grep -a "Padding"'.format(
                            self.pcap_client_name))
                    padding_list = re.findall(r"Padding:\s*([0-9a-fA-F]+)", padding_ret)
                    self.assert_that(padding_list).is_not_empty()

                    self.info("E3.计算最后一片报文填充字段长度是否正确")
                    padding_len = int(len(padding_list[0]) // 2)
                    check_len = 64 - 58 - (data["length"] - 54
                                           - 1460 * (data["length"] // data["mss"]))
                    self.assert_that(padding_len).is_equal_to(check_len)
                    self.assert_that(padding_list[0]).is_equal_to(
                        data["check_padding"] * check_len)
                else:
                    self.info("E4.判断报文长度是否符合预期（不切片）")
                    self.assert_that(retcode).is_equal_to(1)

            self.info("S15.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S16.关闭scapy，恢复对端MTU值及lro/gro")
            self.Scapy.exit_scapy()
            ret = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["default_mtu"]))
            self.assert_that("No such device" in ret).is_false()
            ret = self.Nictool.ethtool_set_feature(self.ssh_client.port_name, "lro", "on")
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.Nictool.ethtool_set_feature(self.ssh_client.port_name, "gro", "on")
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S17.网卡切回内核态，检查dmesg打印")
            ret = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.dmesg_check()
            self.assert_that(ret[0]).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {"sub_testcase": "DPDK_NIC_LLT_OFFLOAD_TSO_FUNC_090_0001", "send_num": 1,
     "send_percentage": 50,
     "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "queue_num": 1, "default_mtu": 1500,
     "length": 8815, "port_stats": "stats", "port_xstats": "xstats",
     "rx_packets": "RX-packets",
     "padding_pattern": (r"Padding: ", r"Padding: ([0-9]+)"), "check_padding": "00",
     "mss": 1460, "mtu": 9600, "offload_option": "outer-ip", "offload_mode": "hw",
     "start_action": "start", "stop_action": "stop", "off_action": "off", "stream_name": "TCP_TSO",
     "outer_eth_header": {"src": "", "dst": ""},
     "outer_ip_header": {"src": "192.0.2.10", "dst": "192.0.2.20",
                         "version": "4", "proto": 6, "chksum": None, "len": 8815 - 14},
     "tcp_header": {"flags": "0x0010"},
     "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_NIC_LLT_OFFLOAD_TSO_FUNC_090.pcap",
     "tso_option": ["OFF", "ON"]}
]
