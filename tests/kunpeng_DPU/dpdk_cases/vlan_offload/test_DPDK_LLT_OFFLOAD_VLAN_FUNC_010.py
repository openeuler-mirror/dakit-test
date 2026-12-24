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
PORT_ID = 0


class TestDpdkLltOffloadVlanFunc010(BaseTestCase):
    """
    description: VLAN叶子表残留测试
    test_case_name: VLAN叶子表残留测试
    test_case_number: DPDK_LLT_OFFLOAD_VLAN_FUNC_010
    version: 1.0
    author: TestMate
    preconditions:
        P1.单端口连接testpmd
    steps:
        S1.启动testpmd, 关闭混杂模式, 开启报文二层转发模式, 有预期结果E1
        S2.打开vlan过滤开关 vlan set filter on port_id, 添加vlan过滤 rx_vlan add vlan_id port_id, 发送VLAN100报文到端口, 有预期结果E2
        S3.关闭testpmd，重新启动testpmd,有预期结果E3
        S4.打开vlan过滤开关 vlan set filter on port_id, 不添加vlan过滤, 发送VLAN100报文到端口, 有预期结果E4
    results:
        E1.配置成功
        E2.能收到vlan100的报文
        E3.启动成功
        E4.收不到vlan100的报文
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单端口连接testpmd")
        
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        # 先清理一遍dmesg
        self.server_channel.dmesg_check()
        # 服务端绑定dpdk
        self.server_channel.dev_down(self.server_channel.int_info.logic)
        retcode, _ = self.server_channel.change_pci_to_igb(self.server_channel.int_info.pci)
        self.assert_that(retcode).is_equal_to(0)
        # 开启scapy
        self.Scapy.run_scapy()

    def test_DPDK_LLT_OFFLOAD_VLAN_FUNC_010(self):

        for data in observations:
            data["eth_header"]["src"] = self.client_channel.int_info.mac
            data["eth_header"]["dst"] = self.server_channel.int_info.mac
            data["ip_header"]["src"] = self.client_channel.int_info.ip
            data["ip_header"]["dst"] = self.server_channel.int_info.ip
            self.info("S1.启动testpmd, 关闭混杂模式, 开启报文二层转发模式, 有预期结果E1")
            ret = self.server_channel.testpmd_run(pci_No1=self.server_channel.int_info.pci)
            self.assert_that(ret).is_not_none()
            # 关闭混杂模式
            retcode, _ = self.server_channel.testpmd_exec_cmd("set promisc {} {}".format(PORT_ID, data["off_action"]))
            self.assert_that(retcode).is_equal_to(0)
            # 开启报文二层转发模式
            retcode, _ = self.server_channel.testpmd_exec_cmd("set fwd io")

            self.info("E1.配置成功")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.打开vlan过滤开关 vlan set filter on port_id, 添加vlan过滤 rx_vlan add vlan_id port_id, 发送VLAN100报文到端口, 有预期结果E2")
            # 开启vlan过滤开关
            retcode, _ = self.server_channel.testpmd_exec_cmd("vlan set filter {} {}".format(data["on_action"], PORT_ID))
            self.assert_that(retcode).is_equal_to(0)
            # 添加端口vlan过滤
            retcode, _ = self.server_channel.testpmd_exec_cmd("rx_vlan add {} {}".format(data["tag"], PORT_ID))
            self.assert_that(retcode).is_equal_to(0)

            # 构建报文
            data["vlan_ids"] = [data["tag"]]
            self.Scapy.scapy_build_packect(data)

            # 通过scapy发送指定数量的报文
            self.Scapy.send_packets(iface=self.client_channel.int_info.logic, count=data["send_num"])

            # 查询port的rx报文数
            rx_pkts = self.server_channel.testpmd_show_port_stats(PORT_ID, "RX-packets")

            self.info("E2.能收到vlan100的报文")
            # 考虑到收到杂包的情况, 正常统计一定会>= send_num
            self.assert_that(rx_pkts).is_greater_than_or_equal_to(data["send_num"])

            self.info("S3.关闭testpmd，重新启动testpmd,有预期结果E3")
            self.server_channel.testpmd_quit()
            ret = self.server_channel.testpmd_run(pci_No1=self.server_channel.int_info.pci)
            
            self.info("E3.启动成功")
            self.assert_that(ret).is_not_none()
            time.sleep(2)

            self.info("S4.打开vlan过滤开关 vlan set filter on port_id, 不添加vlan过滤, 发送VLAN100报文到端口, 有预期结果E4")
            retcode, _ = self.server_channel.testpmd_exec_cmd("set promisc {} {}".format(PORT_ID, data["off_action"]))
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_exec_cmd("vlan set filter {} {}".format(data["on_action"], PORT_ID))
            self.assert_that(retcode).is_equal_to(0)

            self.Scapy.send_packets(iface=self.client_channel.int_info.logic, count=data["send_num"])
            time.sleep(2)

            # 查询port的rx报文数
            rx_pkts = self.server_channel.testpmd_show_port_stats(PORT_ID, "RX-packets")
            rx_miss = self.server_channel.testpmd_show_port_stats(PORT_ID, "RX-missed")

            self.info("E4.收不到vlan100的报文")
            self.assert_that(rx_pkts).is_less_than(int(0.2 * data["send_num"]))
            # 丢掉的vlan报文会被rx miss统计到
            self.assert_that(rx_miss).is_greater_than_or_equal_to(data["send_num"])

    def teardown_method(self):
        self.info("关闭testpmd")
        self.server_channel.testpmd_quit()
        self.info("关闭scapy")
        self.Scapy.exit_scapy()
        self.info("网卡切内核态")
        retcode, _ = self.server_channel.change_pci_to_hinic(self.server_channel.int_info.pci)
        self.assert_that(retcode).is_equal_to(0)
        self.info("判断有无CPB泄露")
        retcode, _ = self.server_channel.check_oeid_num(self.ssh_host.pf_hinic, 2, "dpdk")
        self.assert_that(retcode).is_equal_to(0)
        self.info("检查dmesg打印")
        retcode, _ = self.server_channel.dmesg_check()
        self.assert_that(retcode).is_equal_to(0)
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            channel.dpdk_channel_close()

observations = [
    {"sub_testcase": "DPDK_LLT_OFFLOAD_VLAN_FUNC_010_0001", "send_num": 200, "send_percentage": 50,
     "tag": 100, "TX_PATTERN": "TX-packets", "RX_PATTERN": "RX-packets", "port_stats": "stats",
     "length": 1500, "off_action": "off", "stop_action": "stop", "on_action": "on",
     "vlan_type": "0x0800",
     "eth_header": {"src": "", "dst": "", "type": '0x8100'},
     "ip_header": {"version": "4", "len": 1500, "proto": 253, "chksum": None},
     "vlan_header": {"vlan": 100, 'type': "0x0800"},
     },
]
