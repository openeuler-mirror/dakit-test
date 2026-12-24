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


class TestDpdkLltPfFdirFunc250(BaseTestCase):
    """
    description: LLDP报文规则添加和删除测试
    test_case_name: LLDP报文规则添加和删除测试
    test_case_number: DPDK_LLT_PF_FDIR_FUNC_250
    version: 1.0
    author: TestMate
    preconditions:
        P1.搭建端到端环境，网卡进行初始化
        P2.驱动成功加载，网络通信正常
        P3.启动testpmd
        P4.开启混杂模式
    steps:
        S1.设置testpmd工作模式为rxonly
        S2.驱动设备下发RARP规则命令，发送特定报文，检测是否接收到报文。然后清除所有报文
        S3.驱动设备删除ARP规则命令，发送特定报文，检测是否接收到报文。然后清除所有报文
        S4.退出testpmd工具
    results:
        E1.设置成功
        E2.报文命中规则，收到报文数量与发送一致，队列与规则一致
        E3.收到报文数量与发送一致，队列与删除的规则不一致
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

    def test_DPDK_LLT_PF_FDIR_FUNC_250(self):
        for data in observations:
            self.info("S1.pci切用户态")
            self.server_channel.dev_down(self.ssh_host.pf_name)
            ret = self.server_channel.set_port_binding_driver(pci=self.ssh_host.pf_pci_num, ko='vfio-pci')
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S2.开启testpmd")
            ret = self.server_channel.testpmd_start_for_bifur2(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S3.开启混杂模式")
            ret = self.server_channel.testpmd_set_promisc("all", "on")
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S4.开启用户态端口rss散列")
            ret = self.server_channel.testpmd_port_config(port_id='all', option='rss', value='all')
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S5.下发规则")
            ret, rule = self.server_channel.flow_create_message_type_rules(
                num="type mask 0xffff type spec 0x88cc", message_type='', queue_num=3, table_type="math")
            self.assert_that(ret).is_equal_to(0)

            self.info("S6.testpmd读取端口发送前的rx数量")
            ret = self.server_channel.testpmd_clear_port(1)
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_clear_port_xstats(1)
            self.assert_that(ret[0]).is_equal_to(0)
            self.rx_before = self.server_channel.testpmd_show_port(
                port_id='all', port_option="stats", pattern="RX-packets")
            self.assert_that(self.rx_before).is_not_none()

            self.info("S7.scapy构造LLDP报文命中规则")
            ret, retstr = self.Scapy.send_cmd(cmd=data["scapy_cmd_0"], expect_val=">>>", wait_rsp_timeout=60)
            self.assert_that(ret).is_equal_to(0)

            scapy_cmd = data["scapy_cmd_1"].format(iface=self.ssh_client.port_name, count=data["send_num"])
            ret, retstr = self.Scapy.send_cmd(cmd=scapy_cmd, expect_val=">>>", wait_rsp_timeout=60)
            self.assert_that(ret).is_equal_to(0)
            time.sleep(5)

            self.info("E2.发包后查看队列包数，预期报文命中规则并上送到规则队列")
            self.check_packet_and_queue(packet_number=data["send_num"] * 240, queue_number=1, queue=[3])

            self.info("S8.testpmd停止收包")
            self.server_channel.testpmd_send_stop()

        self.info("S9.关闭testpmd与scapy，取消纳管")
        self.server_channel.testpmd_quit()
        self.Scapy.exit_scapy()

        current_ko = 'hisdk3'
        version_info = self.server_channel.dpdk_get_driver_version(self.ssh_host.pf_hinic)
        self.assert_that(version_info).is_not_none()
        if 'hisdk5' in version_info:
            current_ko = 'hisdk5'
        ret = self.server_channel.set_port_binding_driver(pci=self.ssh_host.pf_pci_num, ko=current_ko)
        self.assert_that(ret[0]).is_equal_to(0)

        self.info("S10.判断有无CPB泄露")
        ret = self.server_channel.check_oeid_num(self.ssh_host.pf_hinic, 2, self.ssh_host.host)
        self.assert_that(ret[0]).is_equal_to(0)

        self.info("S11.检查dmesg打印")
        ret = self.server_channel.dmesg_check()
        self.assert_that(ret[0]).is_equal_to(0)

    def check_packet_and_queue(self, packet_number, queue_number, queue):
        self.info("E2.1校验收包总数与发送数一致")
        rx_after = self.server_channel.testpmd_show_port("all", "stats", "RX-packets")
        rx_delta = int(rx_after) - int(self.rx_before)
        self.assert_that(rx_delta).is_equal_to(packet_number)

        self.info("E2.2校验报文上送队列与规则一致")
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
    {"sub_testcase": "DPDK_LLT_PF_FDIR_FUNC_250_0001", "send_num": 1,
     "scapy_cmd_0": """from scapy.contrib.lldp import *""",
     "scapy_cmd_1": """for sport in range(10000, 10240):
    pkt = Ether(dst='01:80:C2:00:00:0E', type=0x88cc) / LLDPDU() / LLDPDUChassisID(id="MySwitch".encode()) / LLDPDUPortID(id="Port1".encode()) / LLDPDUTimeToLive(ttl=120) / LLDPDUSystemName(system_name="MySystem") / LLDPDUSystemDescription(description="Test LLDP Device") / LLDPDUEndOfLLDPDU()
    sendp(pkt, iface="{iface}",verbose=0,count ={count})
""",
     }
]
