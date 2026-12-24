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
"""dpdk_cases 公共夹具。

所有 dpdk_cases/<特性>/ 下的用例共用本夹具，不再为每个特性目录复制 conftest.py。
夹具返回顺序固定为 (server_channel, client_channel, ssh_host, ssh_client)：
    - server_channel：被测端（DUT）通道，testpmd / hinicadm / 网卡操作走这里
    - client_channel：对端通道，scapy / tcpdump / 对端网卡操作走这里
    - ssh_host / ssh_client：SSHConnect 实例，携带 pf_* / port_* 环境属性
"""
import pytest

from lib.dpu.get_env import env
from resources.DPU.base.ssh import SSHConnect
from resources.DPU.system_fuc.dpdk.dpdk_api import DpdkChannel


@pytest.fixture(scope="session")
def init_env():
    """
        dpdk 测试前置配置
        前置条件：
            1.准备服务端和客户端,服务端虚机
            2.服务端已安装好dpdk
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.kunpeng lab环境信息取"server_pf2"为服务端业务端口,虚机默认"0000:06:00.0"
            4.kunpeng lab环境信息取"client_pf2"为客户端业务端口
            5.服务端虚机准备vm1.xml虚机
    """
    ssh_server = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])
    ssh_server.pf_name = env.attr.get("pf_name")
    ssh_server.pf_hinic = env.attr.get("pf_hinic")
    ssh_server.pf_pci_num = env.attr.get("pf_pci_num")
    ssh_server.pf_pci_mac = env.attr.get("pf_pci_mac")
    ssh_server.pf1_name = env.attr.get("pf1_name")
    ssh_server.pf1_hinic = env.attr.get("pf1_hinic")
    ssh_server.pf1_pci_num = env.attr.get("pf1_pci_num")
    ssh_server.pf1_pci_mac = env.attr.get("pf1_pci_mac")
    ssh_client.port_name = env.attr.get("port_name")
    ssh_client.port_hinic = env.attr.get("port_hinic")
    ssh_client.port_pci_num = env.attr.get("port_pci_num")
    ssh_client.port_pci_mac = env.attr.get("port_pci_mac")
    ssh_client.port1_name = env.attr.get("port1_name")
    ssh_client.port1_hinic = env.attr.get("port1_hinic")
    ssh_client.port1_pci_num = env.attr.get("port1_pci_num")
    ssh_client.port1_pci_mac = env.attr.get("port1_pci_mac")

    server_channel = DpdkChannel(ssh_server)
    client_channel = DpdkChannel(ssh_client)

    # 先解绑DPDK
    server_channel.change_pci_to_hinic(ssh_server.pf_pci_num)
    client_channel.change_pci_to_hinic(ssh_client.port_pci_num)
    # 获取接口信息，如果没有ip则用临时默认地址
    server_channel.int_info = server_channel.get_interface_info(ssh_server.pf_pci_num)
    if server_channel.int_info.ip == "":
        server_channel.int_info.ip = server_channel.default_server_ip
    client_channel.int_info = client_channel.get_interface_info(ssh_client.port_pci_num)
    if client_channel.int_info.ip == "":
        client_channel.int_info.ip = client_channel.default_client_ip

    yield server_channel, client_channel, ssh_server, ssh_client

    ssh_server.close()
    ssh_client.close()