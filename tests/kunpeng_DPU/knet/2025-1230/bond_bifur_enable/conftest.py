# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
import time
import re
from resources.DPU.base.ssh import SSHConnect
from lib.dpu.get_env import env
from resources.DPU.system_fuc.knet.knet_api import KnetChannel


@pytest.fixture(scope="session")
def init_env():
    """
        knet bond卸载功能测试用例前置配置
        前置条件：
            1.准备两台服务器,分别作为服务端和客户端
            2.双端已安装好knet
            3.Knet修改好ip,mac的纯净配置文件放在/home/images/knet_bak.conf路径
            4.tperf各demo存放在/home/images目录下
            5.kunpeng服务器环境添加server_pf1,server_pf2,client_pf1,client_pf2字段,对应为业务口pci号
            6.仅在物理机环境执行
            7.流分叉已切换至模板3,且配置网卡32队列
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.服务端两个接口pci号
            4.客户端两个接口pci号
    """
    ssh_server = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])

    server_channel1 = KnetChannel(ssh_server)
    server_channel2 = KnetChannel(ssh_server)
    client_channel1 = KnetChannel(ssh_client)
    client_channel2 = KnetChannel(ssh_client)

    # 获取环境接口信息
    server_channel1.knet_get_self_int_info_by_pci(env.attr.get("server_pf1"))
    server_channel2.knet_get_self_int_info_by_pci(env.attr.get("server_pf2"))
    client_channel1.knet_get_self_int_info_by_pci(env.attr.get("client_pf1"))
    client_channel2.knet_get_self_int_info_by_pci(env.attr.get("client_pf2"))

    if env.virtualized:
        KnetChannel.knet_print_failed("仅限物理机")
        raise RuntimeError("执行失败")

    server_channel1.bond_ip = server_channel1.temp_server_ip
    client_channel1.bond_ip = client_channel1.temp_client_ip

    # 配置bond卸载+流分叉环境
    ret = server_channel1.knet_set_single_bifur(server_channel1.int_info)
    if ret != 0:
        raise RuntimeError("执行失败")
    ret = client_channel1.knet_set_single_bifur(client_channel1.int_info)
    if ret != 0:
        raise RuntimeError("执行失败")

    if server_channel1.knet_set_up_bond_bifur(server_channel1.bond_ip, server_channel1.int_info.logic, server_channel2.int_info.logic):
        KnetChannel.knet_print_failed("服务端配置Bond失败")
        raise RuntimeError("执行失败")
    if server_channel1.knet_set_huge_pages(64, "512M"):
        KnetChannel.knet_print_failed("服务端配置大页失败")
        raise RuntimeError("执行失败")

    if client_channel1.knet_set_up_bond_bifur(client_channel1.bond_ip, client_channel1.int_info.logic, client_channel2.int_info.logic):
        KnetChannel.knet_print_failed("客户端配置Bond失败")
        raise RuntimeError("执行失败")
    if client_channel1.knet_set_huge_pages(64, "512M"):
        KnetChannel.knet_print_failed("客户端配置大页失败")
        raise RuntimeError("执行失败")

    # knet bond卸载流分叉性能配置
    for channel in (server_channel1, client_channel1):
        channel.knet_get_self_config()
        channel.knet_comm_conf["common"]["ctrl_vcpu_ids"] = [int(channel.int_info.numaMin)]

        channel.knet_comm_conf["interface"]["bdf_nums"] = [f"{channel.int_info.pci}"]
        channel.knet_comm_conf["interface"]["mac"] = f"{channel.int_info.mac}"
        channel.knet_comm_conf["interface"]["ip"] = f"{channel.bond_ip}"

        channel.knet_comm_conf["hw_offload"]["tso"] = 1
        channel.knet_comm_conf["hw_offload"]["lro"] = 1
        channel.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        channel.knet_comm_conf["hw_offload"]["bifur_enable"] = 1

        channel.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        channel.knet_comm_conf["proto_stack"]["def_sendbuf"] = 1048576
        channel.knet_comm_conf["proto_stack"]["def_recvbuf"] = 1048576
        channel.knet_comm_conf["proto_stack"]["zcopy_sge_len"] = 4096
        channel.knet_comm_conf["proto_stack"]["zcopy_sge_num"] = 2097152

        channel.knet_comm_conf["dpdk"]["tx_cache_size"] = 1024
        channel.knet_comm_conf["dpdk"]["rx_cache_size"] = 1024
        channel.knet_comm_conf["dpdk"]["socket_mem"] = "--socket-mem=4096"
        channel.knet_comm_conf["dpdk"]["socket_limit"] = "--socket-limit=4096"

        channel.knet_set_config(channel.knet_comm_conf)

    server_channel1.demo_path = {
        "tperf_os": "/home/images/tperf_os",
        "tperf_knetco": "/home/images/tperf_knetco",
        "tperf_knetzcopy": "/home/images/tperf_knetzcopy",
        "tperf_knetcozcopy": "/home/images/tperf_knetcozcopy",
        "tperf_knetcozcopy_32": "/home/images/tperf_knetcozcopy_32" # 用于测试32并发
    }

    yield server_channel1, client_channel1

    # 取消bond口
    ssh_server.execute_cmd(f"echo -bond0 > /sys/class/net/bonding_masters")
    ssh_client.execute_cmd(f"echo -bond0 > /sys/class/net/bonding_masters")

    server_channel1.knet_channel_close()
    client_channel1.knet_channel_close()
    server_channel2.knet_channel_close()
    client_channel2.knet_channel_close()

    ssh_server.close()
    ssh_client.close()
