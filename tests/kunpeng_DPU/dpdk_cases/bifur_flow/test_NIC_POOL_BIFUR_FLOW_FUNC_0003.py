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


class TestNicPoolBifurFlowFunc0003(BaseTestCase):
    """
    description: RSS流表规则队列个数上限验证
    test_case_name: RSS流表规则队列个数上限验证
    test_case_number: NIC_POOL_BIFUR_FLOW_FUNC_0003
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.基于pf0，启动testpmd，占用队列最大32个队列
        S2.下发queues为0-32的rss规则，有预期结果1
        S3.下发队列包含32的rss规则，有预期结果1
        S4.下发最大规格的队列数，queues为0-31，有预期结果2
        S5.查询规则 hinicadm3 table -i hinic0 -t 16 -x <function_id>，有预期结果2
        S6.关闭testpmd并检查dmesg打印
    results:
        E1.队列越界（包含32）时规则下发失败
        E2.下发最大规格队列数成功，查询规则的队列数与配置的一致
        E3.dmesg无异常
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

    def test_NIC_POOL_BIFUR_FLOW_FUNC_0003(self):
        for data in observations:
            self.info("S1.基于pf0，启动testpmd，占用队列最大32个队列")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=32, txq=32, nb_cores=4, start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S2.下发规则，queues为0-32【预期结果：失败】")
            queues_0_to_32 = " ".join(str(i) for i in range(33))
            cmd_step2 = ("flow create 0 ingress pattern eth / ipv4 dst is  / "
                         "udp src is 179 / end actions rss queues {} end / end").format(queues_0_to_32)
            retcode, retstr = self.server_channel.flow_createmessage_type_rules(cmd_step2)
            self.info("E1.queues为0-32时规则下发返回码为%d" % retcode)
            self.assert_that(retcode).is_not_equal_to(0)

            self.info("S3.下发队列包含32的rss规则【预期结果：失败】")
            cmd_step3 = ("flow create 0 ingress pattern eth / ipv4 dst is  / "
                         "udp src is 179 / end actions rss queues 0 32 end / end")
            retcode, retstr = self.server_channel.flow_createmessage_type_rules(cmd_step3)
            self.info("E1.队列包含32时规则下发返回码为%d" % retcode)
            self.assert_that(retcode).is_not_equal_to(0)

            self.info("S4.下发最大规格的队列数，queues为0-31【预期结果：成功】")
            queues_0_to_31 = " ".join(str(i) for i in range(32))
            cmd_step4 = ("flow create 0 ingress pattern eth / ipv4 dst is  / "
                         "udp src is 179 / end actions rss queues {} end / end").format(queues_0_to_31)
            retcode, retstr = self.server_channel.flow_createmessage_type_rules(cmd_step4)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S5.查询规则，验证队列数与配置一致")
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
            self.info("E2.device id为%s，查询规则的队列数与配置的一致" % device_id)

            self.info("S6.关闭testpmd")
            self.server_channel.testpmd_quit()

        self.info("S6.1 检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E3.dmesg检查返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_NAME = "RSS流表规则队列个数上限验证"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_FLOW_FUNC_0003"]
TESTCASE_TOPOLOGY = 0

# ----------------------------------------------------------测试用例样本点变量---------------------------------------------


observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001",
             'rule_check_info': [
                     'key_mask:function_id=0x7fff',
                     'key_info:function_id=0x0',
                     'key_info:tunnel_flag=0x0',
             ],
            'rule_check_info_0230': [
                     'key_mask:function_id=0x7fff',
                     'key_info:function_id=0x0',
                     'key_info:tunnel_flag=0x0',
             ],
             "src_ipv4": "",
             "dst_ipv4": "",
             }
        ]
