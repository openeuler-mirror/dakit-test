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

PORT_ID = 0


class TestDpdkLltPfFdirFunc082(BaseTestCase):
    """
    description: 普通报文支持eth + ipv6 + sctp规则添加和删除测试（dip + sip + sctp）
    test_case_name: 普通报文支持eth + ipv6 + sctp规则添加和删除测试（dip + sip + sctp）
    test_case_number: DPDK_LLT_PF_FDIR_FUNC_082
    version: 1.0
    author: TestMate
    preconditions:
        P1.搭建端到端环境，网卡进行初始化
        P2.驱动成功加载，网络通信正常
        P3.启动testpmd
        P4.开启混杂模式
    steps:
        S1.设置testpmd工作模式为rxonly
        S2.驱动设备添加SIP+DIP+sctp报文规则，查看table表规则是否一致，发送特定报文并检查是否接收到报文，清除所有报文
        S3.驱动设备删除SIP+DIP+sctp报文规则，发送特定报文并检查是否接收到报文，清除所有报文
        S4.退出testpmd工具
    results:
        E1.设置成功
        E2.报文命中规则，收到报文数量与发送一致，队列与规则一致
        E3.收到报文数量与发送一致，队列与删除的规则不一致
        E4.退出成功
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.搭建端到端环境，网卡初始化，驱动加载正常")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.up对端网口")
        self.assert_that(self.client_channel.dev_up(self.ssh_client.port_name)).is_not_none()

        self.info("P3.对端开启scapy")
        self.Scapy.run_scapy()

    def test_DPDK_LLT_PF_FDIR_FUNC_082(self):
        for data in observations:
            self.info("S1.pci切用户态")
            self.server_channel.dev_down(self.ssh_host.pf_name)
            self.assert_that(self.server_channel.set_port_binding_driver(
                pci=self.ssh_host.pf_pci_num, ko='vfio-pci')[0]).is_equal_to(0)

            self.info("S2.开启testpmd")
            self.assert_that(self.server_channel.testpmd_start_for_bifur2(
                pci_No1=self.ssh_host.pf_pci_num)[0]).is_equal_to(0)

            self.info("S3.关闭混杂模式")
            self.assert_that(self.server_channel.testpmd_set_promisc("all", "off")[0]).is_equal_to(0)

            self.info("S4.开启用户态端口rss散列")
            self.assert_that(self.server_channel.testpmd_port_config(
                option='rss', value='all', port_id='all')[0]).is_equal_to(0)

            self.info("S5.下发SIP+DIP+sctp规则")
            self.assert_that(self.server_channel.flow_create_rss_message_type_rules(
                port_id=0, num='ipv6 src is {} dst is {} '.format(
                    data["src_ipv6"], data["dst_ipv6"]),
                flow_type='fdir', queue_num='3')[0]).is_equal_to(0)

            self.info("S6.hinicadm3工具查询规则")
            retcode, fdir_info = self.server_channel.get_table_mac_info(
                self.ssh_host.pf_hinic, num=0, table_type=16)
            self.assert_that(retcode).is_equal_to(0)
            self.assert_that(self.server_channel.check_fdir(
                fdir_info, data["rule_check_info"])[0]).is_equal_to(0)

            self.info("S7.清理端口统计并读取发包前的rx数量")
            self.assert_that(self.server_channel.testpmd_clear_port(PORT_ID)[0]).is_equal_to(0)
            self.assert_that(self.server_channel.testpmd_clear_port_xstats(PORT_ID)[0]).is_equal_to(0)
            rx_before = self.server_channel.testpmd_show_port('all', 'stats', 'RX-packets')
            self.assert_that(rx_before).is_not_none()

            self.info("S8.scapy构造命中eth + ipv6 + sctp规则的报文并发送")
            scapy_cmd = data["scapy_cmd_1"].format(dst_mac=self.ssh_host.pf_pci_mac,
                                                   iface=self.ssh_client.port_name,
                                                   count=data["send_num"])
            retcode, retstr = self.Scapy.send_cmd(cmd=scapy_cmd, expect_val=">>>",
                                                  wait_rsp_timeout=60)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(5)

            self.info("E1.发包后rx数量与发送报文数一致")
            rx_after = self.server_channel.testpmd_show_port('all', 'stats', 'RX-packets')
            self.assert_that(rx_after - rx_before).is_equal_to(data["send_num"] * 240)

            self.info("E2.报文命中规则，上送到规则队列3")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("show port xstats all")
            self.assert_that(retcode).is_equal_to(0)
            rx_queue_packets = re.findall(r"rx_q\d+_packets:\s+(\d+)", retstr)
            self.assert_that(len(rx_queue_packets)).is_greater_than(0)
            rx_queue = [index for index, value in enumerate(rx_queue_packets) if int(value) > 0]
            self.assert_that(rx_queue).is_equal_to([3])

            self.info("S9.testpmd停止收包")
            self.server_channel.testpmd_send_stop()

            self.info("S10.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S11.关闭scapy")
            self.Scapy.exit_scapy()

            self.info("S12.取消纳管：按当前驱动版本切回内核态")
            driver_version = self.server_channel.dpdk_get_driver_version(self.ssh_host.pf_hinic)
            current_ko = 'hisdk5' if 'hisdk5' in driver_version else 'hisdk3'
            self.assert_that(self.server_channel.set_port_binding_driver(
                pci=self.ssh_host.pf_pci_num, ko=current_ko)[0]).is_equal_to(0)

            self.info("S13.判断有无CPB泄露")
            self.assert_that(self.server_channel.check_oeid_num(
                self.ssh_host.pf_hinic, 2, "")[0]).is_equal_to(0)

            self.info("E4.检查dmesg打印")
            self.assert_that(self.server_channel.dmesg_check()[0]).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
testcase_feature = "支持按外层报文的FDIR"
testcase_name = "普通报文支持eth + ipv6 + sctp规则添加和删除测试（dip + sip + sctp）"
testcase_number = "DPDK_LLT_PF_FDIR_FUNC_082"
testcase_topology = 11

# ----------------------------------------------------------测试用例样本点变量---------------------------------------------


observations = [
    {"sub_testcase": testcase_number + "_0001", "send_num": 1,
     'rule_check_info': [
         'key_info:function_id=0x0',
         'key_info:ipv6_flag=0x1',
         'fdir q_id=0x3'
     ],
     "src_ipv6": "3333::2222", "dst_ipv6": "3333::2223",
     "scapy_cmd_1": """for sport in range(10000, 10240):
     pkt=Ether(src="",dst="{dst_mac}") / IPv6(version=6, src="3333::2222", dst="3333::2223")/SCTP(sport=10000, dport=6666)/SCTPChunkInit()/Raw(load='1' * 1000)
     sendp(pkt, iface="{iface}",verbose=0,count ={count})
""",
     }
]
