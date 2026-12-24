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
import time
from wsgiref.simple_server import server_version
from lib.dpu.get_env import env
from resources.DPU.base.ssh import SSHConnect
from resources.DPU.system_fuc.dpdk.dpdk_api import DpdkChannel
import re


@pytest.fixture(scope="session")
def init_env():
    """
        dpdk 多进程虚机场景测试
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
    DpdkChannel.dpdk_print("start dpdk jumbo frame test...")

    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])
    ssh_host.pf_name = env.attr.get("pf_name")
    ssh_host.pf_hinic = env.attr.get("pf_hinic")
    ssh_host.pf_pci_num = env.attr.get("pf_pci_num")
    ssh_host.pf_pci_mac = env.attr.get("pf_pci_mac")
    ssh_host.pf1_name = env.attr.get("pf1_name")
    ssh_host.pf1_hinic = env.attr.get("pf1_hinic")
    ssh_host.pf1_pci_num = env.attr.get("pf1_pci_num")
    ssh_host.pf1_pci_mac = env.attr.get("pf1_pci_mac")
    ssh_client.port_name = env.attr.get("port_name")
    ssh_client.port_hinic = env.attr.get("port_hinic")
    ssh_client.port_pci_num = env.attr.get("port_pci_num")
    ssh_client.port_pci_mac = env.attr.get("port_pci_mac")
    ssh_client.port1_name = env.attr.get("port1_name")
    ssh_client.port1_hinic = env.attr.get("port1_hinic")
    ssh_client.port1_pci_num = env.attr.get("port1_pci_num")
    ssh_client.port1_pci_mac = env.attr.get("port1_pci_mac")

    server_channel = DpdkChannel(ssh_host)
    client_channel = DpdkChannel(ssh_client)

    yield server_channel, client_channel, ssh_host, ssh_client

    ssh_host.close()
    ssh_client.close()
