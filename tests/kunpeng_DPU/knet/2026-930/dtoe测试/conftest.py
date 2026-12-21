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


def get_dtoe_kern_conn_list(channel: KnetChannel):
    """
    查看dtoe连接信息
    ~]# hinicadm3 dtoe_kern -i hinic1 -q conn_list
    TYPE   XID    CID    SRC_IP<PORT>           DST_IP<PORT>           STATE        KEY-MODE
    DTOE   8      0x2    192.168.97.132<10001>  192.168.97.4<53676>    ESTABLISHED  TCAM
    """
    hinic = "hinic0"
    if channel.get_hinic_type() == "hinic5":
        channel.knet_send_cmd(f"hinicadm5 dtoe_kern -i {hinic} -q conn_list")
    else:
        channel.knet_send_cmd(f"hinicadm3 dtoe_kern -i {hinic} -q conn_list")
    ret = channel.knet_recv_output()
    matches = re.findall("DTOE\s+\d+\s+([\d\.<>]+)\s+([\d\.<>]+)\s+(\w+)", ret)

    dtoe_list = []
    if matches:
        for match in matches:
            dtoe_list.append([match[0], match[1], match[2]])

    return dtoe_list


def get_dtoe_kern_conn_info(channel: KnetChannel):
    """
    查看dtoe连接数量
    ~]# hinicadm3 dtoe_kern -i hinic1 -q conn_info
    Acc_num                : 233230
    Inuse_num              : 8192
    Error_num              : 0
    Tcam_num               : 0
    """
    channel.knet_send_cmd("hinicadm3 dtoe_kern -i hinic1 -q conn_info")
    ret = channel.knet_recv_output()
    match = re.search("Inuse_num\s+:\s+(\d+)", ret)
    if match is None:
        return -1

    return match.group(1)


def get_tperf_dtoe_rr(output):
    """
    获取dtoe rr性能
    """
    matches = re.findall("RR\s+avg=([\d\.]+)us\s+([\d\.]+) rw Gbits/sec", output)
    if matches is None:
        return -1, -1
    time_total = 0
    perf_total = 0
    for latancy, perf in matches:
        time_total += float(latancy)
        perf_total += float(perf)
    time_avg = time_total / len(matches)
    perf_avg = perf_total / len(matches)

    return time_avg, perf_avg


def check_dtoe_installed(channel: KnetChannel):
    """
    检查环境是否安装dtoe
    """
    packets = ["dtoe"]
    for packet in packets:
        channel.knet_send_cmd(f"rpm -qa | grep {packet}")
        ret = channel.knet_recv_output(pure_output=True)
        if packet not in ret:
            KnetChannel.knet_print("未安装dtoe,请安装后重试")
            return False

    if not channel.check_file_exist(f"{channel.remote_items_path}tperf_knetdtoe"):
        KnetChannel.knet_print(f"没有找到{channel.remote_items_path}tperf_knetdtoe,请安装后重试")
        return False

    if not channel.check_file_exist(f"{channel.remote_items_path}tperf_os"):
        KnetChannel.knet_print(f"没有找到{channel.remote_items_path}tperf_os,请安装后重试")
        return False

    return True


@pytest.fixture(scope="session")
def init_env():
    """
        knet epoll private测试
        前置条件：
            1.准备服务端和客户端,服务端可以是虚机
            2.服务端已安装好knet
            3.目录下部分用例需要在虚机下运行
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.kunpeng lab环境信息取"server_pf2"为服务端业务端口,虚机默认"0000:06:00.0"
            4.kunpeng lab环境信息取"client_pf2"为客户端业务端口,服务端虚机对应客户端"client_pf1"
    """
    KnetChannel.knet_print("start knet log test...")

    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])
    client_channel = KnetChannel(ssh_client)
    

    if env.virtualized:
        KnetChannel.knet_print_failed("不支持虚机")
        raise Exception()

    else:
        # 创建物理机channel
        server_channel = KnetChannel(ssh_host)
        server_channel.clean_environment()
        server_channel.knet_get_self_int_info_by_pci(env.attr.get("server_pf2"))
        client_channel.knet_get_self_int_info_by_pci(env.attr.get("client_pf1"))

    # 检查环境是否安装dtoe
    if not check_dtoe_installed(server_channel) or not check_dtoe_installed(client_channel):
        raise Exception()

    temp_flag = False
    if server_channel.int_info.ip == "" or client_channel.int_info.ip == "":
        KnetChannel.knet_print("有一端缺少业务ip, 临时配置一个...")
        server_channel.int_info.ip = server_channel.temp_server_ip
        client_channel.int_info.ip = client_channel.temp_client_ip
        server_channel.knet_set_temp_port(server_channel.int_info)
        client_channel.knet_set_temp_port(client_channel.int_info)
        temp_flag = True

    server_channel.knet_comm_conf = server_channel.knet_get_dtoe_default_config()
    client_channel.knet_comm_conf = client_channel.knet_get_dtoe_default_config()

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
