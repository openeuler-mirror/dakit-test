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


class TestDpdkLltEthJumboFunc020(BaseTestCase):
    """
    description: 支持Jumbo帧情况下的普通帧和Jumbo帧测试
    test_case_name: 支持Jumbo帧情况下的普通帧和Jumbo帧测试
    test_case_number: DPDK_LLT_ETH_JUMBO_FUNC_020
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口0,1分别连接tesgine端口A,B口
        P2.启动testpmd，支持Jumbo帧：./testpmd -c 0xffff -n 4 -w 0000:83:00.0 -- --rxq=4 --txq=4 --rxd=256 --txd=256 -i --nb-cores=4 --mbuf-size=2176
        P3.关闭混杂模式
        P4.开启报文二层转发模式
    steps:
        S1.配置对端MTU为9600，testpmd MTU 设置为9600
        S2.tesgine向A口同时发送3条报文，帧长2030、2031、9618（都不包含vlan，都包含CRC），查看端口统计 show port stats all
    results:
        E1.端口0上的TX-bytes和端口1上的RX-bytes为3条报文字节数之和，且tx、rx报文个数都为3
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.端口0,1分别连接tesgine端口A,B口")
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

    def test_DPDK_LLT_ETH_JUMBO_FUNC_020(self):
        for data in observations:
            self.info("S1.设置对端MTU值为%d" % data["mtu"])
            out = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["mtu"]))
            self.assert_that(out).does_not_contain("SIOCSIFMTU")

            self.info("S2.开启testpmd，mbuf-size 按 Jumbo 场景配置")
            ret = self.server_channel.testpmd_run(
                pci_No1=self.ssh_host.pf_pci_num,
                parameter=" --mbuf-size={}".format(data["mbuf_size"]))
            self.assert_that(ret).is_not_none()

            self.info("S3.获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(PORT_ID, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("P3.关闭混杂模式")
            retcode, _ = self.server_channel.testpmd_exec_cmd("set promisc all off")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.设置testpmd端口MTU为%d" % data["mtu"])
            retcode, _ = self.server_channel.testpmd_set_mtu(PORT_ID, value=data["mtu"])
            self.assert_that(retcode).is_equal_to(0)

            self.info("P4.开启报文转发io模式")
            retcode, _ = self.server_channel.testpmd_exec_cmd("set fwd io")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.开启scapy")
            self.Scapy.run_scapy()

            self.info("S4.testpmd开启发包功能")
            self.server_channel.testpmd_send_start()

            self.info("S5.在对端开启tcpdump")
            self.Nictool.tcpdump(self.ssh_client.port_name, data["linux_pcap_path_name"])

            for length in data["length"]:
                self.info("S6.设置Eth层参数，帧长%d" % length)
                data["eth_header"]["src"] = self.port1_mac
                data["eth_header"]["dst"] = pf_mac
                eth_head = self.Scapy.set_eth_header(data["eth_header"])
                self.assert_that(eth_head).contains("Ether")

                self.info("S7.设置IP层参数")
                data["ip_header"]["len"] = length - 14
                ip_head = self.Scapy.set_ip_header(data["ip_header"])
                self.assert_that(ip_head).contains("IP")

                self.info("S8.设置data参数")
                data_len = length - 14 - 20
                data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
                self.assert_that(data_head).contains("*")

                self.info("S9.构造完整报文流")
                pkt_header = [eth_head, ip_head, data_head]
                self.assert_that(len(pkt_header)).is_equal_to(3)
                self.Scapy.constrct_complete_packet(pkt_header)

                self.info("S10.通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

            self.info("S11.在对端关闭tcpdump")
            self.Nictool.tcpdump_close()

            self.info("E1.查看端口收包个数统计")
            rx_pkts = self.server_channel.testpmd_show_port(
                PORT_ID, data["port_stats"], data["RX_PATTERN"])
            self.assert_that(rx_pkts).is_equal_to(len(data["length"]))

            self.info("E1.查看端口收报文字节统计")
            rx_bytes = self.server_channel.testpmd_show_port(
                PORT_ID, data["port_stats"], data["RX_BYTES"])
            expect_bytes = data["length"][0] + data["length"][1] + data["length"][2]
            self.assert_that(rx_bytes).is_equal_to(expect_bytes)

            self.info("S12.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S13.关闭scapy")
            self.Scapy.exit_scapy()

            self.info("S14.恢复对端MTU值为%d" % data["default_mtu"])
            out = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["default_mtu"]))
            self.assert_that(out).does_not_contain("SIOCSIFMTU")

            self.info("S15.网卡切内核态")
            retcode, _ = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S16.检查dmesg打印")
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
        "sub_testcase": "DPDK_LLT_ETH_JUMBO_FUNC_020_0001", "send_num": 1, "send_percentage": 50,
        "RX_PATTERN": "RX-packets",
        "rx_cksum": "--enable-rx-cksum", "TX_PATTERN": "TX-packets", "rx_error": "RX-errors",
        "RX_BYTES": "RX-bytes",
        "default_mtu": 1500, "mtu": 9600,
        "length": [2026, 2027, 9614], "port_stats": "stats", "mbuf_size": 2176,
        "pattern": "rx_wqe_buffer_size",
        "eth_header": {"src": "", "dst": "", "type": '0x0800'},
        "ip_header": {"version": "4", "len": 9614 - 14, "proto": 253, "chksum": None},
        "data_value_len": 9614 - 14 - 20,
        "linux_pcap_path_name": r"/home/pcap/tes_config/dpdk_llt_eth_jumbo_func_020.pcap",
        "path": "/home/autotest/tools/"
    }
]
