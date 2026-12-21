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


@pytest.fixture(scope="session")
def init_env():
    """
        knet epoll private测试
        前置条件：
            1.准备服务端和客户端
            2.服务端已安装好knet
            3.目录下部分用例需要在虚机下运行
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.kunpeng lab环境信息取"server_pf2"为服务端业务端口,虚机默认"0000:06:00.0"
            4.kunpeng lab环境信息取"client_pf2"为客户端业务端口,服务端虚机对应客户端"client_pf1"
        注：会把环境配置的虚机vf破坏掉
    """
    KnetChannel.knet_print("start knet log test...")

    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])
    client_channel = KnetChannel(ssh_client)
    
    # 创建物理机channel
    server_channel = KnetChannel(ssh_host)
    server_channel.clean_environment()
    server_channel.knet_get_self_int_info_by_pci(env.attr.get("server_pf1"))
    client_channel.knet_get_self_int_info_by_pci(env.attr.get("client_pf1"))

    temp_flag = False
    if server_channel.int_info.ip == "" or client_channel.int_info.ip == "":
        KnetChannel.knet_print("有一端缺少业务ip, 临时配置一个...")
        server_channel.int_info.ip = server_channel.temp_server_ip
        client_channel.int_info.ip = client_channel.temp_client_ip
        server_channel.knet_set_temp_port(server_channel.int_info)
        client_channel.knet_set_temp_port(client_channel.int_info)
        temp_flag = True

    server_channel.knet_send_cmd('echo "1024 36180" > /proc/sys/net/ipv4/ip_local_port_range')
    client_channel.knet_send_cmd('echo "1024 36180" > /proc/sys/net/ipv4/ip_local_port_range')

    for channel in (server_channel, client_channel):
        # 配置
        channel.knet_get_self_config()
        channel.knet_set_interface_conf(channel.knet_comm_conf, channel.int_info)
        channel.knet_comm_conf["common"]["ctrl_vcpu_ids"] = [int(channel.int_info.numaMin)]
        channel.knet_comm_conf["common"]["cothread_enable"] = 1
        channel.knet_comm_conf["common"]["zcopy_enable"] = 1

        channel.knet_comm_conf["interface"]["bdf_nums"] = [f"{channel.int_info.pci}"]
        channel.knet_comm_conf["interface"]["mac"] = f"{channel.int_info.mac}"
        channel.knet_comm_conf["interface"]["ip"] = f"{channel.int_info.ip}"

        channel.knet_comm_conf["hw_offload"]["tso"] = 1
        channel.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1

        channel.knet_comm_conf["proto_stack"]["max_mbuf"] = 1204800
        channel.knet_comm_conf["proto_stack"]["def_sendbuf"] = 37000
        channel.knet_comm_conf["proto_stack"]["def_recvbuf"] = 1048576
        channel.knet_comm_conf["proto_stack"]["zcopy_sge_len"] = 4096
        channel.knet_comm_conf["proto_stack"]["zcopy_sge_num"] = 1048576
        channel.knet_comm_conf["proto_stack"]["max_worker_num"] = 1

        channel.knet_comm_conf["dpdk"]["queue_num"] = 1
        channel.knet_comm_conf["dpdk"]["core_list_global"] = f"{channel.int_info.numaMin + 11}"
        channel.knet_comm_conf["dpdk"]["tx_cache_size"] = 1024
        channel.knet_comm_conf["dpdk"]["rx_cache_size"] = 1024
        channel.knet_comm_conf["dpdk"]["socket_mem"] = "--socket-mem=4096"
        channel.knet_comm_conf["dpdk"]["socket_limit"] = "--socket-limit=4096"
        channel.knet_set_config(channel.knet_comm_conf)

    yield server_channel, client_channel
    # 解绑网卡,销毁虚机
    server_channel.knet_unbind_dpdk_port(server_channel.int_info)
    client_channel.knet_unbind_dpdk_port(client_channel.int_info)
    if temp_flag:
        server_channel.knet_send_cmd(f"ip addr del {server_channel.int_info.ip}/24 dev {server_channel.int_info.logic}")
        client_channel.knet_send_cmd(f"ip addr del {client_channel.int_info.ip}/24 dev {client_channel.int_info.logic}")
    if server_channel.is_vm:
        server_channel.destroy_and_undefine_vm(ssh_host, "vm1")

    ssh_host.close()
    ssh_client.close()
