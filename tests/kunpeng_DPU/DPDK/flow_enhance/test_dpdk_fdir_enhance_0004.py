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


class TestDpdkFdirEnhance0004(BaseTestCase):
    """
    description:异常退出dpdk进程，间接表正常释放
    test_case_name: 异常退出dpdk进程，间接表正常释放
    test_case_number: dpdk_fdir_enhance_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd，有预期结果E1
        S2.DPDK下发隧道报文流规则，内层ipv6-udp散列
    results:
        E1.能够正确启动
        E2.流规则下发成功,回显显示rss_instance_id/rss_node_id/rss_temp_id的序号
        E3.查询的结果中，根据index比较action中的level type和queues和配置保持一致
        E4.查询的索引中rss_temp_id、rss_instance_id、rss_node_id值和规则下发时回显保持一致
        E5.查询的索引中rss_temp_id、rss_instance_id、rss_node_id值分别为2048,0.0，查询tcam table， 规则被清除
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 22
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境已经搭建完毕，dpdk可以正常使用")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env
        self.server_channel = DpdkChannel(self.server)
        self.client_channel1 = DpdkChannel(self.client)
        self.client_channel = DpdkChannel(self.client)
        self.Scapy = Scapy(self.server_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="on")
        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf_name))

        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf_pci_num))

    def test_dpdk_fdir_enhance_0004(self):
        for data in observations:
            # 测试大于1500的包长能否ping通
            self.info("S1.启动dpdk-testpmd，有预期结果E1")
            self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.client_channel.testpmd_start()

            self.info("S2.1.下发流规则")
            ret, rule = self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"],
                                                        action=data["action"])
            match = re.findall(r'rss_instance_id\s*:\s*(\d+)\s*.*?rss_node_id\s*:\s*(\d+)\s*.*?rss_temp_id\s*:\s*(\d+)', ret)
            match1 = self.Nictool.hinicadm3_table(self.ssh_host.pf_hinic, "-t 2 -x 2048 |grep rss", r'rss_temp_id\s*=\s*(\d+)\s*.*?rss_instance_id\s*=\s*(\d+)\s*.*?rss_node_id\s*=\s*(\d+)')
            self.info("E1.能够正确启动")  # injected-by-migrator
            self.assert_that(match[0][0]).is_equal_to(match1[0][1])
            self.info("E2.流规则下发成功,回显显示rss_instance_id/rss_node_id/rss_temp_id的序号")  # injected-by-migrator
            self.assert_that(match[0][1]).is_equal_to(match1[0][2])
            self.info("E3.查询的结果中，根据index比较action中的level type和queues和配置保持一致")  # injected-by-migrator
            self.assert_that(match[0][2]).is_equal_to(match1[0][0])
            self.Nictool.send_cmd("pkill -9 testpmd")
            time.sleep(2)
            match2 = self.Nictool.hinicadm3_table(self.ssh_host.pf_hinic, "-t 2 -x 2048 |grep rss",
                                                  r'rss_temp_id\s*=\s*(\d+)\s*.*?rss_instance_id\s*=\s*(\d+)\s*.*?rss_node_id\s*=\s*(\d+)', True)
            self.info("E4.查询的索引中rss_temp_id、rss_instance_id、rss_node_id值和规则下发时回显保持一致")  # injected-by-migrator
            self.assert_that(match2[0][0]).is_equal_to('2048')
            self.info("E5.查询的索引中rss_temp_id、rss_instance_id、rss_node_id值分别为2048,0.0，查询tcam table， 规则被清除")  # injected-by-migrator
            self.assert_that(match2[0][1]).is_equal_to('0')
            self.assert_that(match2[0][2]).is_equal_to('0')

    def teardown_method(self):
        self.client_channel.testpmd_quit()
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf_pci_num))
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="off")
        self.server_channel.dpdk_channel_close()
        self.client_channel1.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 10,
        "port_id": "0",
        "port_stats": "xstats",
        "action": "rss types ipv6-udp end",
        "message": "eth / ipv6 / udp / vxlan / eth / ipv6 ",
        'eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'ipv4_header': {"version": "4", "proto": 6, "src": "1.2.3.7", "dst": "7.3.2.1"},
        "tcp_header": {"flags": "0x0010", "chksum": None, "sport": 179, "dport": 179},
    }
]
