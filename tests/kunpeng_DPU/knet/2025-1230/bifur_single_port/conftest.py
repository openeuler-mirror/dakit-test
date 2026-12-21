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


class BifurSinglePort():
    @staticmethod
    def redis_benchmark(channel: KnetChannel, ip, port, taskset):
        perf_list = []
        for opt in ["get", "set"]:
            ret = channel.knet_redis_flushall(ip, port)
            if ret != 0:
                KnetChannel.knet_print_failed("redis flush失败")
                return None
            time.sleep(1)
            channel.knet_start_redis_benchmark(ip,
                                               t=opt,
                                               c=1000,
                                               n=1000000,
                                               r=1000000,
                                               task_set=taskset,
                                               redis_port=port)
            time.sleep(30)
            buff = channel.knet_recv_output(wait_time=30)
            perf = channel.get_redis_performance(buff)
            if perf <= 0:
                KnetChannel.knet_print_failed(f"获取到{opt}性能失败")
                return None
            perf_list.append(perf)
        return perf_list


@pytest.fixture(scope="session")
def init_env():
    """
        knet 流分叉功能单网口测试用例前置配置
        前置条件：
            1.准备两台服务器,分别作为服务端和客户端
            2.服务端已安装好knet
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
    
    ssh_server.execute_cmd(f"echo -bond0 > /sys/class/net/bonding_masters")
    ssh_client.execute_cmd(f"echo -bond0 > /sys/class/net/bonding_masters")

    server_channel = KnetChannel(ssh_server)
    client_channel = KnetChannel(ssh_client)
    
    # 获取环境接口信息
    server_channel.knet_get_self_int_info_by_pci(env.attr.get("server_pf2"))
    client_channel.knet_get_self_int_info_by_pci(env.attr.get("client_pf2"))

    if env.virtualized:
        KnetChannel.knet_print_failed("only host use")
        raise RuntimeError("执行失败")

    server_channel.int_info.ip = server_channel.temp_server_ip
    client_channel.int_info.ip = client_channel.temp_client_ip

    # knet 流分叉配置
    for channel in (server_channel,):
        # 双端使能流分叉
        ret = channel.knet_set_huge_pages(64, "512M")
        if ret != 0:
            raise RuntimeError("执行失败")
        ret = channel.knet_set_single_bifur(channel.int_info)
        if ret != 0:
            raise RuntimeError("执行失败")

        channel.knet_get_self_config()
        channel.knet_comm_conf["common"]["ctrl_vcpu_ids"] = [0]

        channel.knet_comm_conf["interface"]["bdf_nums"] = [f"{channel.int_info.pci}"]
        channel.knet_comm_conf["interface"]["mac"] = f"{channel.int_info.mac}"
        channel.knet_comm_conf["interface"]["ip"] = f"{channel.int_info.ip}"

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

    time.sleep(60)      # 从bond口切换到非bond口需要等待60+秒切换链路
    client_channel.knet_prepare_single_port(client_channel.int_info.logic, client_channel.int_info.ip)
    server_channel.knet_prepare_single_port(server_channel.int_info.logic, server_channel.int_info.ip)
    ssh_server.execute_cmd(f"arping -c 5 -I {client_channel.int_info.logic} {client_channel.int_info.ip}")
    yield server_channel, client_channel

    ssh_server.close()
    ssh_client.close()
