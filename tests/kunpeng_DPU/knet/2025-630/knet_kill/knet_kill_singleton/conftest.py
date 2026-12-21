# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
import time
from lib.dpu.get_env import env
from resources.DPU.base.ssh import SSHConnect
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
import re


class KnetKillSingle():
    @staticmethod
    def check_remote_down(server: KnetChannel, client: KnetChannel, remote_ip):
        time.sleep(3)
        pids, _ = server.get_process_pid("redis-server")
        if len(pids) != 0:
            return -1

        ret = client.knet_recv_output()
        if "Connection reset by peer" not in ret:
            return -2

        ret = client.ping_remote(remote_ip)
        if ret != -1:
            return -3

        return 0


@pytest.fixture(scope="session")
def init_env():
    """
        knet 信号退出单进程场景测试
        前置条件：
            1.准备服务端和客户端,服务端可以是虚机
            2.服务端已安装好knet
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.kunpeng lab环境信息取"server_pf2"为服务端业务端口,虚机默认"0000:06:00.0"
            4.kunpeng lab环境信息取"client_pf2"为客户端业务端口
            5.服务端虚机准备2u8g虚机
    """
    KnetChannel.knet_print("*** knet 信号退出单进程场景测试 ***")

    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])

    if env.virtualized:
        vm_ip = env.attr.get("vm1_control_ip")
        vm_password = env.info['client']['password']

        # 创建虚机
        if KnetChannel.redefine_and_start_vm(ssh_host, "vm1_2u8g.xml", "vm1", vm_ip):
            KnetChannel.knet_print_failed("启动虚机失败!")
            raise Exception()

        # 创建虚机channel
        server_channel = KnetChannel(ssh_host, ip=vm_ip, password=vm_password, is_vm=True)
        server_channel.knet_get_self_int_info_by_pci("0000:06:00.0")

        # 虚机需要额外配置大页
        if server_channel.knet_set_huge_pages(page_nums=2, page_size="1G"):
            KnetChannel.knet_print_failed("配置虚机大页失败!")
            raise Exception()
    else:
        # 创建物理机channel
        server_channel = KnetChannel(ssh_host)
        server_channel.clean_environment()
        server_channel.knet_get_self_int_info_by_pci(env.attr.get("server_pf2"))

    client_channel = KnetChannel(ssh_client)
    client_channel.knet_get_self_int_info_by_pci(env.attr.get("client_pf2"))

    temp_flag = False
    if server_channel.int_info.ip == "" or client_channel.int_info.ip == "":
        KnetChannel.knet_print("有一端缺少业务ip, 临时配置一个...")
        server_channel.int_info.ip = server_channel.temp_server_ip
        client_channel.int_info.ip = client_channel.temp_client_ip
        server_channel.knet_set_temp_port(server_channel.int_info)
        client_channel.knet_set_temp_port(client_channel.int_info)
        temp_flag = True

    # 配置服务器环境单端劫持
    if server_channel.knet_set_dpdk_bind_port(server_channel.int_info):
        KnetChannel.knet_print_failed("配置服务端环境失败!")
        raise Exception()

    server_channel.knet_get_self_config()
    server_channel.knet_set_interface_conf(server_channel.knet_comm_conf, server_channel.int_info)
    server_channel.knet_set_config(server_channel.knet_comm_conf)

    # 判断是arm还是x86
    server_channel.knet_send_cmd("uname -m")
    ret = server_channel.knet_recv_output()
    if "aarch64" in ret:
        server_channel.plateform = "arm64"
    elif "x86_64" in ret:
        server_channel.plateform = "x86_64"
    
    server_channel.knet_send_cmd("systemctl restart rsyslog")

    # 客户端端口使能lro,tso
    client_channel.knet_send_cmd("ethtool -K lro on")
    client_channel.knet_send_cmd("ethtool -K tso on")

    yield server_channel, client_channel

    KnetChannel.knet_print("*** knet 信号退出单进程场景测试结束 ***")

    # 解绑网卡,销毁虚机
    server_channel.knet_unbind_dpdk_port(server_channel.int_info)
    if temp_flag:
        server_channel.knet_send_cmd(f"ip addr del {server_channel.int_info.ip}/24 dev {server_channel.int_info.logic}")
        client_channel.knet_send_cmd(f"ip addr del {client_channel.int_info.ip}/24 dev {client_channel.int_info.logic}")
    if server_channel.is_vm:
        server_channel.destroy_and_undefine_vm(ssh_host, "vm1")

    ssh_host.close()
    ssh_client.close()
