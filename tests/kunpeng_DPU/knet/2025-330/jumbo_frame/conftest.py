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


class knetJumoboFrame():
    @staticmethod
    def start_iperf3_benchmark(client_channel: KnetChannel, ip, port, pktlen, p, udp, reverse):
        # 启动iperf3打流并获取流量
        client_channel.knet_start_iperf3_benchmark(ip,
                                                   port,
                                                   run_time=10,
                                                   pktlen=pktlen,
                                                   processes=p,
                                                   udp=udp,
                                                   reverse=reverse)
        time.sleep(10)
        ret = client_channel.knet_recv_output()
        perf = client_channel.get_iperf3_performance(ret, p)
        return perf

    @staticmethod
    def start_iperf3_benchmark_udp(client_channel: KnetChannel, ip, port, pktlen, p, udp=False, reverse=False):
        # 控制发包速率，不然udp报文会丢很多包
        cmd = f"taskset -c 1-15 iperf3 -c {ip} -p {port} -b 10M -t 10 -u -l {pktlen} -P {p}"
        if reverse:
            cmd += " -R"
        client_channel.knet_send_cmd(cmd)
        time.sleep(10)
        ret = client_channel.knet_recv_output()
        perf = client_channel.get_iperf3_performance(ret, p)
        return perf

    @staticmethod
    def start_redis_benchmark(client_channel: KnetChannel, ip, port, c, n, r, d, t):
        # 启动redis打流并获取流量
        client_channel.knet_start_redis_benchmark(ip,
                                                  t=t,
                                                  c=c,
                                                  n=n,
                                                  r=r,
                                                  d=d,
                                                  redis_port=port)
        time.sleep(5)
        ret = client_channel.knet_recv_output()
        perf = client_channel.get_redis_performance(ret)
        return perf

    @classmethod
    def check_udp_fragment(cls, buff, mtu, total_len):
        """
            计算udp报文分片
        """
        result = -1
        lines = iter(buff.strip().split("\n"))
        while True:
            cur_line = next(lines, None)
            if cur_line is None:
                break
            if "UDP" not in cur_line:
                continue

            # 获取一个分片报文的flag和长度
            flag1 = re.search("flags \[(.*)\]", cur_line).group(1)
            payload_len1 = int(re.search("proto UDP \(17\), length (\d+)\)", cur_line).group(1))

            if flag1 != "+":
                KnetChannel.knet_print_failed("计算udp分片报文失败: 第一个分片flag应为1")
                return -1
            if not (mtu - 28 <= payload_len1 <= mtu):
                KnetChannel.knet_print_failed("计算udp分片报文失败: 第一个分片报文长度大于或过于小于mtu")
                return -1
            last_payload_len = payload_len1 - 20          # 减去ip头长度得到udp负载长度
            total_len = total_len - last_payload_len
            last_offset = 0

            # 循环获取剩余长度的报文
            while total_len > 0:
                cur_line = next(lines)
                match = re.search("offset (\d+), flags \[(.*)\], proto UDP \(17\), length (\d+)\)", cur_line)
                cur_offset = int(match.group(1))
                cur_flag = match.group(2)
                cur_payload_len = int(match.group(3)) - 20  # 减去ip头长度得到udp负载长度

                # 计算当前分片报文长度
                if cur_flag == "+":
                    if not (mtu - 28 <= payload_len1 <= mtu):
                        KnetChannel.knet_print_failed("计算udp分片报文失败: 报文长度大于或过于小于mtu")
                        return -1
                    # 当前偏移量应该等于上一个负载长度 + 上一个Offset
                    if cur_offset != last_payload_len + last_offset:
                        KnetChannel.knet_print_failed("计算udp分片报文失败: 报文偏移量错误")
                        return -1
                    total_len = total_len - cur_payload_len
                    if total_len <= 0:
                        KnetChannel.knet_print_failed("计算udp分片报文失败: 当前负载长度大于总长度")
                        return -1
                    last_payload_len = cur_payload_len
                    last_offset = cur_offset
                    continue
                # 计算最后一个分片报文长度
                elif cur_flag == "none":
                    if cur_payload_len > mtu:
                        KnetChannel.knet_print_failed("计算udp分片报文失败: 报文长度大于mtu")
                        return -1
                    total_len = total_len - (cur_payload_len - 8)  # 减去一个udp头的长度
                    if total_len != 0:
                        KnetChannel.knet_print_failed(f"计算udp分片报文失败: 每个分片包长长度加起来不等于总长度: {total_len}")
                        return -1
                    # 当前的分片报文计算完毕,结束循环
                    break
                else:
                    KnetChannel.knet_print_failed("计算udp分片报文失败: 错误的报文flag")
                    return -1
            result = 0
        return result

    @classmethod
    def check_packets_segment(cls, channel: KnetChannel, file_name, str_filter, mtu, proto, pktlen=0):
        """
            检查数据包分片
        """
        result = -1
        channel.knet_send_cmd(f"tcpdump -r {file_name} -n -vv \"{str_filter}\" | tail -n 60")
        ret = channel.knet_recv_output(wait_time=5)
        if proto == "tcp":
            # tcp报文不会分片,仅查看收上来的长度是否小于mtu就行
            match = re.findall("proto TCP \(6\), length (\d+)\)", ret)
            if match is None:
                KnetChannel.knet_print_failed("计算tcp分片报文失败: 解析报文失败")
                return -1
            for i in match:
                if int(i) > mtu:
                    KnetChannel.knet_print_failed("计算tcp分片报文失败: 报文大于mtu")
                    return -1
            result = 0
        else:
            # mtu >= pktlen + ip头20 + udp头8 这个范围的包说明不是分片报文,检查每个报文是否小于mtu即可
            if mtu >= pktlen + 28:
                match = re.findall("proto UDP \(6\), length (\d+)\)", ret)
                if match is None:
                    KnetChannel.knet_print_failed("计算udp分片报文失败: 解析报文失败")
                    return -1
                for i in match:
                    if int(i) > mtu:
                        KnetChannel.knet_print_failed("计算udp分片报文失败: 报文大于mtu")
                        return -1
                return 0

            # udp大包ip层会做分片,需要查看分片信息
            total_lines = iter(ret.strip().split("\n"))
            while True:
                cur_line = next(total_lines, None)
                if cur_line is None:
                    break

                # 找到刚开始分片的位置
                if "offset 0, flags [+]" not in cur_line:
                    continue

                # 找到这条报文Id
                pkt_id = re.search("id (\d+)", cur_line).group(1)

                # 获取报文总长度
                cur_line = next(total_lines, None)
                total_len = int(re.search(r": UDP, length (\d+)$", cur_line).group(1))
                if total_len != pktlen:
                    KnetChannel.knet_print_failed(f"计算udp分片报文失败: 传入报文长度{pktlen}不等于抓到的{total_len}")
                    return -1

                # 获取id相同的报文
                channel.knet_send_cmd(f"tcpdump -r {file_name} -n -vv \"{str_filter}\" | grep \"id {pkt_id}\"")
                buff = channel.knet_recv_output(wait_time=5)

                # 计算相同id报文分片
                channel.knet_print(f"获取到报文总长度: {total_len}")
                result = cls.check_udp_fragment(buff, mtu, total_len)
                if result != 0:
                    break
        return result


@pytest.fixture(scope="session")
def init_env():
    """
        knet 多进程虚机场景测试
        前置条件：
            1.准备服务端和客户端,服务端虚机
            2.服务端已安装好knet
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.kunpeng lab环境信息取"server_pf2"为服务端业务端口,虚机默认"0000:06:00.0"
            4.kunpeng lab环境信息取"client_pf2"为客户端业务端口
            5.服务端虚机准备vm1.xml虚机
    """
    KnetChannel.knet_print("start knet jumbo frame test...")

    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])
    client_channel = KnetChannel(ssh_client)

    if env.virtualized:
        vm_ip = env.attr.get("vm1_control_ip")
        vm_password = env.info['client']['password']

        # 创建虚机
        if KnetChannel.redefine_and_start_vm(ssh_host, "vm1.xml", "vm1", vm_ip):
            KnetChannel.knet_print_failed("启动虚机失败!")
            raise Exception()

        # 创建虚机channel
        server_channel = KnetChannel(ssh_host, ip=vm_ip, password=vm_password, is_vm=True)
        server_channel.knet_get_self_int_info_by_pci("0000:06:00.0")

        # 虚机需要额外配置大页
        if server_channel.knet_set_huge_pages(page_nums=2, page_size="1G"):
            KnetChannel.knet_print_failed("配置虚机大页失败!")
            raise Exception()

        client_channel.knet_get_self_int_info_by_pci(env.attr.get("client_pf1"))
    else:
        KnetChannel.knet_print_failed("仅在虚机上运行!")
        raise Exception()

    temp_flag = False
    if server_channel.int_info.ip == "" or client_channel.int_info.ip == "":
        KnetChannel.knet_print("有一端缺少业务ip, 临时配置一个...")
        server_channel.int_info.ip = server_channel.temp_server_ip
        client_channel.int_info.ip = client_channel.temp_client_ip
        server_channel.knet_set_temp_port(server_channel.int_info)
        client_channel.knet_set_temp_port(client_channel.int_info)
        temp_flag = True

    # 服务端和客户端端口使能lro,tso,并配置mtu 3000
    client_channel.knet_send_cmd(f"ethtool -K {client_channel.int_info.logic} lro on")
    client_channel.knet_send_cmd(f"ethtool -K {client_channel.int_info.logic} tso on")
    client_channel.knet_send_cmd(f"ip link set mtu 3000 dev {client_channel.int_info.logic}")
    client_channel.knet_send_cmd(f"ip link show {client_channel.int_info.logic}")
    ret = client_channel.knet_recv_output()
    if "mtu 3000" not in ret:
        KnetChannel.knet_print_failed("配置客户端mtu失败!")
        raise Exception()
    server_channel.knet_send_cmd(f"ip link set mtu 3000 dev {server_channel.int_info.logic}")
    server_channel.knet_send_cmd(f"ip link show {server_channel.int_info.logic}")
    ret = server_channel.knet_recv_output()
    if "mtu 3000" not in ret:
        KnetChannel.knet_print_failed("配置服务端mtu失败!")
        raise Exception()

    # 配置服务器环境单端劫持
    if server_channel.knet_set_dpdk_bind_port(server_channel.int_info):
        KnetChannel.knet_print_failed("配置服务端环境失败!")
        raise Exception()

    server_channel.knet_get_self_config()
    server_channel.knet_set_interface_conf(server_channel.knet_comm_conf, server_channel.int_info)
    server_channel.knet_comm_conf["hw_offload"]["lro"] = 0
    server_channel.knet_comm_conf["hw_offload"]["tso"] = 0
    server_channel.knet_comm_conf["hw_offload"]["tcp_checksum"] = 0

    # 判断是arm还是x86
    server_channel.knet_send_cmd("uname -m")
    ret = server_channel.knet_recv_output()
    if "aarch64" in ret:
        server_channel.plateform = "arm64"
    elif "x86_64" in ret:
        server_channel.plateform = "x86_64"
    
    server_channel.knet_send_cmd("systemctl restart rsyslog")

    yield server_channel, client_channel

    # 解绑网卡,销毁虚机
    server_channel.knet_unbind_dpdk_port(server_channel.int_info)
    if temp_flag:
        server_channel.knet_send_cmd(f"ip addr del {server_channel.int_info.ip}/24 dev {server_channel.int_info.logic}")
        client_channel.knet_send_cmd(f"ip addr del {client_channel.int_info.ip}/24 dev {client_channel.int_info.logic}")

    client_channel.knet_send_cmd(f"ip link set mtu 1500 dev {client_channel.int_info.logic}")
    client_channel.knet_send_cmd(f"ip link show {client_channel.int_info.logic}")
    ret = client_channel.knet_recv_output()
    if "mtu 1500" not in ret:
        KnetChannel.knet_print_failed("恢复客户端mtu失败!")
        raise Exception()
    server_channel.knet_send_cmd(f"ip link set mtu 1500 dev {server_channel.int_info.logic}")
    server_channel.knet_send_cmd(f"ip link show {server_channel.int_info.logic}")
    if "mtu 1500" not in ret:
        KnetChannel.knet_print_failed("恢复服务端mtu失败!")
        raise Exception()

    ret = server_channel.knet_recv_output()
    if server_channel.is_vm:
        server_channel.destroy_and_undefine_vm(ssh_host, "vm1")

    ssh_host.close()
    ssh_client.close()
