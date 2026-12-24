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
import re
import time


class TestDpdkNoCtrlFdirFunc0004(BaseTestCase):
    """
    description: ipv6(带扩展头)+udp报文FDIR验证
    test_case_name: ipv6(带扩展头)+udp报文FDIR验证
    test_case_number: DPDK_NO_CTRL_FDIR_FUNC_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.驱动固件已升级，网络通信正常
        P2.纳管pf设备到用户态，启动testpmd
    steps:
        S1.下发ip规则
        S2.对端使用scapy发送外层ipv4/ipv6报文，命中规则
        S3.查看报文是否都正常，及散列情况
        S4.停止testpmd并退出
    results:
        E1.报文命中规则，收到报文数量与发送一致，队列与规则一致
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.搭建端到端环境，网卡进行初始化，驱动加载且网络通信正常")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.获取本端与对端MAC地址")
        self.pf_mac = self.server_channel.get_mac(self.ssh_host.pf_name)
        self.client_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.pf_mac).contains(":")
        self.assert_that(self.client_mac).contains(":")

        self.info("P3.up对端网口")
        self.client_channel.dev_up(self.ssh_client.port_name)

        self.info("P4.对端开启scapy")
        self.Scapy.run_scapy()

    def test_DPDK_NO_CTRL_FDIR_FUNC_0004(self):
        for data in observations:
            self.info("S1.pci切用户态")
            self.server_channel.dev_down(self.ssh_host.pf_name)
            ret = self.server_channel.set_port_binding_driver(pci=self.ssh_host.pf_pci_num, ko='vfio-pci')
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S2.开启testpmd")
            ret = self.server_channel.testpmd_start_for_bifur2(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S3.关闭混杂模式")
            ret = self.server_channel.testpmd_set_promisc("all", "off")
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S4.开启用户态端口rss散列")
            ret = self.server_channel.testpmd_port_config(port_id='all', option='rss', value='all')
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S5.下发ipv6规则")
            ret, retstr = self.server_channel.flow_create_rss_message_type_rules(
                port_id=0,
                num=f'ipv6 src is {data["src_ipv6"]}  dst is {data["dst_ipv6"]} / udp ',
                flow_type='fdir', queue_num='3')
            self.assert_that(ret).is_equal_to(0)

            self.info("S6.使用hinicadm3工具查询规则")
            ret, fdir_info = self.Nictool_server.get_table_mac_info(
                self.ssh_host.pf_hinic, num=0, table_type=16)
            self.assert_that(ret).is_equal_to(0)
            ret, ret_str = self.Nictool_server.check_fdir(fdir_info, data["rule_check_info"])
            self.assert_that(ret).is_equal_to(0)

            self.info("S7.testpmd读取端口发送前的rx数量")
            self.rx_before = self.server_channel.testpmd_show_port(
                port_id='all', port_option="stats", pattern="RX-packets")
            self.assert_that(self.rx_before).is_not_none()

            self.info("S8.scapy构造ipv6(带扩展头)+udp报文，匹配规则")
            scapy_cmd = data["scapy_cmd_1"].format(dst_mac=self.pf_mac, iface=self.ssh_client.port_name,
                                                   count=data["send_num"])
            ret, retstr = self.Scapy.send_cmd(cmd=scapy_cmd, expect_val=">>>", wait_rsp_timeout=60)
            self.assert_that(ret).is_equal_to(0)
            time.sleep(2)

            self.info("E1.查询是否匹配规则上送")
            self.check_packet_and_queue(packet_number=data["send_num"] * 240, queue_number=1, queue=[3])

            self.info("S9.testpmd停止收包")
            self.server_channel.testpmd_send_stop()

        self.info("S10.关闭testpmd与scapy，取消纳管")
        self.server_channel.testpmd_quit()
        self.Scapy.exit_scapy()

        current_ko = 'hisdk3'
        version_info = self.server_channel.dpdk_get_driver_version(self.ssh_host.pf_hinic)
        self.assert_that(version_info).is_not_none()
        if 'hisdk5' in version_info:
            current_ko = 'hisdk5'
        ret = self.server_channel.set_port_binding_driver(pci=self.ssh_host.pf_pci_num, ko=current_ko)
        self.assert_that(ret[0]).is_equal_to(0)

        self.info("S11.判断有无CPB泄露")
        ret = self.server_channel.check_oeid_num(self.ssh_host.pf_hinic, 2, self.ssh_host.host)
        self.assert_that(ret[0]).is_equal_to(0)

        self.info("S12.检查dmesg打印")
        ret = self.server_channel.dmesg_check()
        self.assert_that(ret[0]).is_equal_to(0)

    def check_packet_and_queue(self, packet_number, queue_number, queue):
        self.info("E1.1校验收包总数与发送数一致")
        rx_after = self.server_channel.testpmd_show_port("all", "stats", "RX-packets")
        rx_delta = int(rx_after) - int(self.rx_before)
        self.assert_that(rx_delta).is_equal_to(packet_number)

        self.info("E1.2校验报文上送队列与规则一致")
        retstr = self.server_channel.testpmd_show_port("all", "xstats")
        self.assert_that(retstr).is_not_none()
        queue_counts = re.findall(r"rx_q(\d+)_packets:\s+(\d+)", retstr)
        rx_queue = [int(queue_id) for queue_id, count in queue_counts if int(count) > 0]
        self.assert_that(len(rx_queue)).is_equal_to(queue_number)
        self.assert_that(rx_queue).is_equal_to(queue)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {"sub_testcase": "DPDK_NO_CTRL_FDIR_FUNC_0004_0001", "send_num": 1,
     'rule_check_info': [
         'key_mask:function_id=0x7fff',
         'key_info:function_id=0x0',
         'key_info:ipv6_flag=0x1',
     ],
     "src_ipv6": "3333::2222",
     "dst_ipv6": "3333::2223",
     "scapy_cmd_1": """for port in range(10000, 10240):
     src_ip_last_octet2 = port % 256  
     src_ip2 = f"10.10.1.{{src_ip_last_octet2}}"
     pkt = Ether(dst="{dst_mac}") / IPv6(version=6, src="3333::2222", dst="3333::2223") /IPv6ExtHdrDestOpt(options=[],len=None,autopad=1) / UDP(sport=6666, dport=port) / Raw(load='1' * 1000)
     sendp(pkt, iface="{iface}",verbose=0,count ={count})
""",
     }
]
