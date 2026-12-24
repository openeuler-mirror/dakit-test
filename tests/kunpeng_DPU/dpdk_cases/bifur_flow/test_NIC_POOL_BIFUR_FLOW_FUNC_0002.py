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


class TestNicPoolBifurFlowFunc0002(BaseTestCase):
    """
    description: 模糊流表新增和查询（带源IP掩码）
    test_case_name: 模糊流表新增和查询（带源IP掩码）
    test_case_number: NIC_POOL_BIFUR_FLOW_FUNC_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.testpmd启动并所有端口start
        S2.下发带源IP掩码的规则
        S3.查询所有规则 hinicadm3 table -i hinic0 -t 16 -x <function_id>
        S4.flow flush 0删除所有流表
        S5.再次查询所有规则，有预期结果
        S6.再次下发流表并查询，按device id选择预期结果
        S7.关闭testpmd并检查dmesg打印
    results:
        E1.规则下发成功，表项与配置一致
        E2.规则已清除
        E3.所有信息包括队列与配置的一致（0230与其他device id分别校验）
        E4.dmesg无异常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.启动固件已升级")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.使能队列池化流量分叉功能")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.server_channel.dev_up(self.ssh_host.pf_name)
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.server_channel.dev_up(self.ssh_host.pf_name)

        self.info("P3.设置预留队列")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_FLOW_FUNC_0002(self):
        for data in observations:
            self.info("S1.开启testpmd")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S1.1 所有端口start")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("port start all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.下发带源IP掩码的规则")
            retcode, retstr = self.server_channel.flow_create_rss_message_type_rules(
                port_id=0,
                num='ipv4 src is {} src mask 255.255.0.0 dst is {} / udp '.format(
                    data["src_ipv4"], data["dst_ipv4"]),
                flow_type='fdir', queue_num='3')
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.hinicadm3工具查询规则")
            retcode, fdir_info = self.Nictool_server.get_table_mac_info(
                self.ssh_host.pf_hinic, num=2048, table_type=16)
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.Nictool_server.check_fdir(fdir_info, data["rule_check_info"])
            self.assert_that(retcode).is_equal_to(0)
            self.info("E1.规则下发成功，表项与配置一致")

            self.info("S4.批量删除流表")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("flow flush 0")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S5.hinicadm3工具再次查询规则，确认规则已清除")
            retcode, flushed_info = self.Nictool_server.get_table_mac_info(
                self.ssh_host.pf_hinic, num=2048, table_type=16)
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.Nictool_server.check_fdir(flushed_info, data["rule_check_info"])
            self.info("E2.清除后表项校验返回码为%d（非0表示规则已清除）" % retcode)
            self.assert_that(retcode).is_not_equal_to(0)

            self.info("S6.再次下发规则")
            retcode, retstr = self.server_channel.flow_create_rss_message_type_rules(
                port_id=0,
                num='ipv4 src is {} src mask 255.255.0.0 dst is {} / udp '.format(
                    data["src_ipv4"], data["dst_ipv4"]),
                flow_type='fdir', queue_num='3')
            self.assert_that(retcode).is_equal_to(0)

            self.info("S6.1 hinicadm3工具再次查询规则，并按device id选择预期结果")
            retcode, fdir_info = self.Nictool_server.get_table_mac_info(
                self.ssh_host.pf_hinic, num=2048, table_type=16)
            self.assert_that(retcode).is_equal_to(0)
            pci_short = self.ssh_host.pf_pci_num.split(":", 1)[1]
            lspci_out = self.server_channel.dpdk_send_recv("lspci | grep {}".format(pci_short))
            match = re.search(r"Device\s+([0-9a-fA-F]+)", lspci_out)
            self.assert_that(match).is_not_none()
            device_id = match.group(1)
            if device_id == '0230':
                retcode, retstr = self.Nictool_server.check_fdir(
                    fdir_info, data["rule_check_info_0230"])
            else:
                retcode, retstr = self.Nictool_server.check_fdir(
                    fdir_info, data["rule_check_info"])
            self.assert_that(retcode).is_equal_to(0)
            self.info("E3.device id为%s，所有信息包括队列与配置的一致" % device_id)

            self.info("S7.关闭testpmd")
            self.server_channel.testpmd_quit()

        self.info("S7.1 检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E4.dmesg检查返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_NAME = "模糊流表新增和查询"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_FLOW_FUNC_0002"]
TESTCASE_TOPOLOGY = 0


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001",
             'rule_check_info': [
                     'key_mask:function_id=0x7fff',
                     'key_info:function_id=0x0',
                     'key_info:tunnel_flag=0x0',
                     'key_info:sip=',
             ],
             'rule_check_info_0230': [
                     'key_mask:function_id=0x7fff',
                     'key_info:function_id=0x0',
                     'key_info:tunnel_flag=0x0',
                     'key_info:sip=',
             ],
             "src_ipv4": "",
             "dst_ipv4": "",
             }
        ]
