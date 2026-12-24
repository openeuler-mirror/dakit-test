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
PORT0 = 0


class TestDpdkLltDpFwdFunc080(BaseTestCase):
    """
    description: 超短报文发送
    test_case_name: 超短报文发送
    test_case_number: DPDK_LLT_DP_FWD_FUNC_080
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口1,2分别连接tesgine端口A,B口
        P2.启动testpmd
        P3.开启混杂模式
    steps:
        S1.启动testpmd，停止收包并关闭混杂模式
        S2.设置csum ip模式为hw并开启csum转发模式
        S3.构造发送1个hdr_len=15、总长度为32的超短报文，进行转发
    results:
        E1.testpmd不会转发超短报文，TX报文增量为0
        E2.testpmd正常退出，网卡切回内核态无报错，dmesg无异常打印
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

        self.info("P2.获取对端服务器MAC地址")
        self.port1_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.port1_mac).contains(":")

        self.info("P3.关闭DUT网口并把PCI切到用户态")
        retstr = self.server_channel.dev_down(self.ssh_host.pf_name)
        self.assert_that(retstr).is_not_none()
        retcode, _ = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

    def test_DPDK_LLT_DP_FWD_FUNC_080(self):
        for data in observations:
            self.info("S1.开启testpmd并获取pf mac地址")
            retstr = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(retstr).is_not_none()
            pf_mac = self.server_channel.testpmd_show_port(PORT0, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S2.停止收包、所有端口stop并关闭混杂模式")
            self.server_channel.testpmd_send_stop()
            retcode, _ = self.server_channel.testpmd_port_run(data["stop_action"], "all")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_set_promisc(PORT0, data["off_action"])
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.设置csum ip模式为hw并开启csum转发模式")
            retcode, _ = self.server_channel.testpmd_set_csum_mode(
                data["offload_option"], data["offload_mode"], PORT0)
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_set_mode("csum")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.所有端口start并清理发包前统计信息")
            retcode, _ = self.server_channel.testpmd_port_run(data["start_action"], "all")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_clear_port(PORT0)
            self.assert_that(retcode).is_equal_to(0)
            tx_before = self.server_channel.testpmd_show_port(
                PORT0, data["port_stats"], data["tx_packets"])
            self.assert_that(tx_before).is_equal_to(0)

            self.info("S5.testpmd开启发包功能")
            self.server_channel.testpmd_send_start()

            self.info("S6.构造发送1个hdr_len=15、总长度为32的超短报文")
            self.Scapy.run_scapy()
            # cast 为旧mz工具构造的原始L2载荷（从EtherType 0x0800开始），此处按原字节构造
            raw_ip = "".join(data["cast"].split(" ")[2:])
            cmd = "pkt=Ether(src='{}',dst='{}',type=0x0800)/Raw(load=bytes.fromhex('{}'))".format(
                self.port1_mac, pf_mac, raw_ip)
            retcode, retstr = self.Scapy.send_cmd(cmd)
            self.assert_that(retcode).is_equal_to(0)
            self.assert_that(retstr).is_not_none()
            self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                    count=data["send_num"])
            time.sleep(data["wait_time"])

            self.info("S7.读取发送后的tx packets数量统计")
            tx_after = self.server_channel.testpmd_show_port(
                PORT0, data["port_stats"], data["tx_packets"])
            self.info("E1.超短报文不被转发，TX报文增量为0")
            self.assert_that(tx_after - tx_before).is_equal_to(data["rx_num"])

            self.info("S8.关闭testpmd")
            self.server_channel.testpmd_quit()

        self.info("S9.退出scapy并把网卡切回内核态")
        self.Scapy.exit_scapy()
        retcode, _ = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

        self.info("E2.检查dmesg打印无异常")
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
                {"sub_testcase": "DPDK_LLT_DP_FWD_FUNC_080_0001", "send_num": 1, "send_percentage": 0.12,
                 "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "wait_time": 5,
                 "length": 32, "port_stats": "stats", "port_xstats": "xstats",
                 "tx_packets": "TX-packets", 'rx_num': 0,
                 "cast": "08 00 4f 00 00 2c 00 00 00 00 40 06 ee 1e c0 55 01 02 c0 55",
                 "mss": 1, "mtu": 9600, "offload_option": "ip", "offload_mode": "hw",
                 "start_action": "start", "stop_action": "stop", "off_action": "off", "stream_name": "TCP_TSO",
                 },
        ]
