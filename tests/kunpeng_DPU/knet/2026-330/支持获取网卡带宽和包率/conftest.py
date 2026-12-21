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


class TelemetryPortUsage():
    """
        返回值
        {"/knet/ethdev/usage": {"0-1s": {"tx": "784.00 bit/s, 1 p/s", "rx": "784.00 bit/s, 1 p/s"}, 
        "1-2s": {"tx": "784.00 bit/s, 1 p/s", "rx": "784.00 bit/s, 1 p/s"}}}
    """
    @staticmethod
    def deal_perf_unti(perf, unit):
        """
        bit全部转换成Gbit
        """
        if unit == "bit/s":
            perf = perf / 1024 / 1024 / 1024
        elif unit == "Kbit/s":
            perf = perf / 1024 / 1024
        elif unit == "Mbit/s":
            perf = perf / 1024
        elif unit == "Gbit/s":
            perf = perf
        else:
            KnetChannel.knet_print_failed(f"unit单位错误:{unit}")
            return -1
        return perf

    @staticmethod
    def get_port_usage_bytes_and_pkts(diction, key):
        """
        获取单个时间段的性能和包率
        """
        value = diction.get(key, "")
        if value == "":
            KnetChannel.knet_print_failed(f"{key}未获取到value")
            return None

        tx_stats = value.get("tx", None)
        rx_stats = value.get("rx", None)
        if tx_stats is None or rx_stats is None:
            KnetChannel.knet_print_failed("tx or rx is None")
            return None

        pattern = r'(\d+(?:\.\d+)?)\s*(\w+/s),\s*(\d+)\s*p/s'

        # 处理tx
        tx_match = re.match(pattern, tx_stats)
        if not tx_match:
            KnetChannel.knet_print_failed("获取tx值失败")
            return None
        tx_perf = float(tx_match.group(1))
        tx_unit = tx_match.group(2)
        tx_pkts = int(tx_match.group(3))
        tx_perf = TelemetryPortUsage.deal_perf_unti(tx_perf, tx_unit)
        if tx_perf == -1:
            KnetChannel.knet_print_failed(f"tx_perf获取失败: {tx_stats}")
            return None

        # 处理rx
        rx_match = re.match(pattern, rx_stats)
        if not rx_match:
            KnetChannel.knet_print_failed("获取rx值失败")
            return None
        rx_perf = float(rx_match.group(1))
        rx_unit = rx_match.group(2)
        rx_pkts = int(rx_match.group(3))
        rx_perf = TelemetryPortUsage.deal_perf_unti(rx_perf, rx_unit)
        if rx_perf == -1:
            KnetChannel.knet_print_failed(f"rx_perf获取失败: {rx_stats}")
            return None

        stats = {
            "tx": {"bytes": tx_perf, "pkts": tx_pkts},
            "rx": {"bytes": rx_perf, "pkts": rx_pkts}
        }
        return stats

    @staticmethod
    def get_all_bytes_and_pkts_avg(diction):
        """
        获取所有时间段的性能和包率平均
        """
        start_time = 0
        perf_tx = 0
        pkts_tx = 0
        perf_rx = 0
        pkts_rx = 0

        for run_time, param in diction.items():
            if run_time != f"{start_time}_{start_time + 1}s":
                KnetChannel.knet_print_failed(f"获取所有时间段的性能和包率平均出错1:\n{run_time}: {param}")
                return None
            stats = TelemetryPortUsage.get_port_usage_bytes_and_pkts(diction, run_time)
            if stats is None:
                KnetChannel.knet_print_failed(f"获取所有时间段的性能和包率平均出错2:\n{run_time}: {param}")
                return None
            # 获取tx 和 rx的数据
            perf_tx += stats["tx"]["bytes"]
            pkts_tx += stats["tx"]["pkts"]
            perf_rx += stats["rx"]["bytes"]
            pkts_rx += stats["rx"]["pkts"]
            start_time += 1

        # 获取平均值
        avg_perf_tx = perf_tx / start_time
        avg_pkts_tx = pkts_tx / start_time
        avg_perf_rx = perf_rx / start_time
        avg_pkts_rx = pkts_rx / start_time
        return [avg_perf_tx, avg_pkts_tx, avg_perf_rx, avg_pkts_rx]

    @staticmethod
    def get_telemetry_port_usage(channel: KnetChannel, run_time, port=0):
        """
        telemetry获取网卡带宽包率
        """
        key = "/knet/ethdev/usage"
        json_data = channel.knet_telemetry_get_item(key, f"{port} {run_time}", wait_time=run_time+3)
        if json_data is None:
            KnetChannel.knet_print_failed("获取带宽包率失败")
            return None

        # 校验每个时间段里的参数
        start_time = 0
        for time_interval, param in json_data.items():
            if start_time > run_time:
                KnetChannel.knet_print_failed(f"校验网卡带宽包率json数据出错3:\n{time_interval}: {param}")
                return None
            if time_interval != f"{start_time}_{start_time + 1}s":
                KnetChannel.knet_print_failed(f"校验网卡带宽包率json数据出错1:\n{time_interval}: {param}")
                return None
            stat = TelemetryPortUsage.get_port_usage_bytes_and_pkts(json_data, time_interval)
            if stat is None:
                KnetChannel.knet_print_failed(f"校验网卡带宽包率json数据出错2:\n{time_interval}: {param}")
                return None
            start_time += 1

        return json_data


@pytest.fixture(scope="session")
def init_env():
    """
        knet 支持查看网卡带宽包率测试物理机
        前置条件：
            1.准备服务端和客户端
            2.服务端已安装好knet
            3.需要环境里没有虚机,否则会影响虚机
            4.客户端提前yum install nmap
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.kunpeng lab环境信息取"server_pf2"为服务端业务端口
            4.kunpeng lab环境信息取"client_pf2"为客户端业务端口
            5./home/images/下准备tperf_cozcopy
    """
    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])
    client_channel = KnetChannel(ssh_client)

    if env.virtualized:
        KnetChannel.knet_print_failed("仅限物理机")
        raise Exception()

    # 创建物理机channel
    server_channel = KnetChannel(ssh_host)
    server_channel2 = KnetChannel(ssh_host)
    server_channel.clean_environment()
    server_channel.knet_get_self_int_info_by_pci(env.attr.get("server_pf2"))
    server_channel2.knet_get_self_int_info_by_pci(env.attr.get("server_pf1"))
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

    yield server_channel, client_channel, server_channel2

    # 解绑网卡,销毁虚机
    server_channel.knet_unbind_dpdk_port(server_channel.int_info)
    if temp_flag:
        server_channel.knet_send_cmd(f"ip addr del {server_channel.int_info.ip}/24 dev {server_channel.int_info.logic}")
        client_channel.knet_send_cmd(f"ip addr del {client_channel.int_info.ip}/24 dev {client_channel.int_info.logic}")
    if server_channel.is_vm:
        server_channel.destroy_and_undefine_vm(ssh_host, "vm1")

    ssh_host.close()
    ssh_client.close()
