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


class KnetReliability():
    @staticmethod
    def redis_benchmark_get_perf(client_channel: KnetChannel, redis_ip, redis_port, task_set=""):
        client_channel.knet_redis_flushall(redis_ip, redis_port)
        client_channel.knet_start_redis_benchmark(redis_ip, c=1000, n=10000000, task_set=task_set, redis_port=redis_port)
        ret = client_channel.knet_recv_output(wait_time=60)
        perf = client_channel.get_redis_performance(ret)
        return perf

    @staticmethod
    def iperf_benchmark_get_perf(client_channel: KnetChannel, ip, port, task_set=""):
        client_channel.knet_redis_flushall(ip, port)
        client_channel.knet_start_iperf3_benchmark(ip, port, task_set=task_set, run_time=5, pktlen=4096, processes=8)
        ret = client_channel.knet_recv_output(wait_time=10)
        perf = client_channel.get_iperf3_performance(ret, 8)
        return perf


@pytest.fixture(scope="session")
def init_env():
    """
        knet 可靠性测试
        前置条件：
            1.准备服务端和客户端物理机
            2.服务端已安装好knet
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.kunpeng lab环境信息取"server_pf2"为服务端业务端口,虚机默认"0000:06:00.0"
            4.kunpeng lab环境信息取"server_pf1"为与pf2配套的物理口
            5.kunpeng lab环境信息取"client_pf2"为客户端业务端口
    """
    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])
    client_channel = KnetChannel(ssh_client)

    if env.virtualized:
        KnetChannel.knet_print_failed("仅限物理机")
        raise Exception()
    else:
        # 创建物理机channel
        server_channel = KnetChannel(ssh_host)
        server_channel.clean_environment()
        server_channel.knet_get_self_int_info_by_pci(env.attr.get("server_pf2"))
        client_channel.knet_get_self_int_info_by_pci(env.attr.get("client_pf2"))

    server_channel.other_pci = env.attr.get("server_pf1")
    server_channel2 = KnetChannel(ssh_host)
    server_channel2.knet_get_self_int_info_by_pci(server_channel.other_pci)

    # 获取server pf1对应的vf
    server_channel.knet_send_cmd(f"cat /sys/class/net/{server_channel2.int_info.logic}/device/sriov_numvfs")
    server_channel.knet_recv_output(pure_output=True)

    server_channel.knet_send_cmd(f"ip a | grep {server_channel2.int_info.logic}")
    ret = server_channel.knet_recv_output(pure_output=True)
    match = re.search(f"{server_channel2.int_info.logic}v\d", ret, re.MULTILINE)
    server_channel.vf_interface_logic = ""
    if match is not None:
        server_channel.vf_interface_logic = match.group(0)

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

    # 获取run time
    run_time = env.cida_params.get("run_time")
    if run_time is None or run_time == "":
        # 默认10次
        run_time = 10
    else:
        run_time = int(run_time)
    server_channel.run_time = run_time

    yield server_channel, client_channel

    # 解绑网卡,销毁虚机
    server_channel.knet_unbind_dpdk_port(server_channel.int_info)
    if temp_flag:
        server_channel.knet_send_cmd(f"ip addr del {server_channel.int_info.ip}/24 dev {server_channel.int_info.logic}")
        client_channel.knet_send_cmd(f"ip addr del {client_channel.int_info.ip}/24 dev {client_channel.int_info.logic}")
    if server_channel.is_vm:
        server_channel.destroy_and_undefine_vm(ssh_host, "vm1")

    ssh_host.close()
    ssh_client.close()
