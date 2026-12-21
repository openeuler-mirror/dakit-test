# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.dpu.get_env import env
from resources.DPU.base.ssh import SSHConnect
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
import re
import time


class knetUserBond():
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

    @staticmethod
    def pcap_packet_count(channel: KnetChannel, file_name, filter_expr=""):
        """统计 pcap 里的报文条数；filter_expr 可只统计指定协议（如 udp）。"""
        filt = f"'{filter_expr}' " if filter_expr else ""
        channel.knet_send_cmd(f"tcpdump -r {file_name} -nn {filt}2>/dev/null | wc -l")
        buff = channel.knet_recv_output(wait_time=5)
        for line in (buff or "").splitlines():
            line = line.strip()
            if line.isdigit():
                return int(line)
        return -1

    @staticmethod
    def send_bond_udp(client_channel: KnetChannel, ip, port, pktlen, blocks, cport, timeout=20):
        """客户端发 UDP 大包；用 --cport 固定源端口，保证探测流与正式流是同一条流。"""
        client_channel.knet_send_cmd(
            f"iperf3 -c {ip} -p {port} -k {blocks} -l {pktlen} -u --cport {cport}"
        )
        return client_channel.knet_recv_output(wait_time=timeout)

    @classmethod
    def capture_on_bond_rx_port(cls, server_channel: KnetChannel, server_channel2: KnetChannel,
                                client_channel: KnetChannel, ip, port, pktlen, block_count,
                                file_name, cport=30001):
        """
            用户态 bond 场景抓包：流量只会从 bond 的其中一个口上来，而 dumpcap 一次只能抓一个口。
            做法：
              1) 客户端固定源端口（--cport），探测流与正式流五元组一致 → bond 哈希到同一个口；
              2) 先在第一个口上抓一小段做探测（只统计 udp，iperf3 的 tcp 控制连接可能走另一个口）：
                 抓到 udp → 流量走第一个口；抓不到 → 换第二个口；
              3) 在判定出的口上抓完整流量；若仍为空，自动换另一个口重抓一次（兜底，避免误判）。
            返回 (pcap 路径, 实际抓包口 pci, 最后一次 iperf3 输出)。
        """
        ports = [server_channel.int_info, server_channel2.int_info]
        probe_file = file_name.replace(".pcap", "_probe.pcap")

        if ports[0].pci == ports[1].pci:
            KnetChannel.knet_print_failed(
                f"两个 server 通道指向同一个网口 {ports[0].pci}，请确认夹具取到了 server_pf2"
            )

        # 第一步：探测。dumpcap 是远端前台进程，起进程到能收包需要几秒，先等初始化；
        # 不能用 -c 1，否则可能被 iperf3 的 tcp 控制包提前打断而统计不到 udp
        port1, port2 = ports[0], ports[1]
        probe_path = server_channel2.knet_start_dumpcap(w=probe_file, interface=port1.pci)
        time.sleep(3)
        cls.send_bond_udp(client_channel, ip, port, pktlen, 3, cport)
        time.sleep(1)
        server_channel2.knet_channel_stop_process()
        probe_count = cls.pcap_packet_count(server_channel2, probe_path, "udp")

        if probe_count > 0:
            chosen, fallback = port1, port2
        else:
            chosen, fallback = port2, port1
        KnetChannel.knet_print(
            f"bond 抓包口探测: {port1.pci} 抓到 {probe_count} 个udp包，判定流量走 {chosen.pci}"
        )

        # 第二步：在判定出的口上抓完整流量；抓不到就换另一个口重抓
        last_ret = ""
        last_path = ""
        last_info = chosen
        for index, info in enumerate((chosen, fallback)):
            last_info = info
            last_path = server_channel2.knet_start_dumpcap(
                w=file_name if index == 0 else file_name.replace(".pcap", "_retry.pcap"),
                interface=info.pci,
            )
            time.sleep(3)
            last_ret = cls.send_bond_udp(client_channel, ip, port, pktlen, block_count, cport)
            time.sleep(1)
            server_channel2.knet_channel_stop_process()
            time.sleep(2)

            count = cls.pcap_packet_count(server_channel2, last_path, "udp")
            if count > 0:
                KnetChannel.knet_print(f"bond 抓包成功: 口 {info.pci}，抓到 {count} 个udp包")
                return last_path, info.pci, last_ret
            KnetChannel.knet_print(f"bond 抓包为空: 口 {info.pci}，换另一个口重试")

        return last_path, last_info.pci, last_ret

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
                total_len = int(re.search(r": UDP, (?:bad )?length (\d+)", cur_line).group(1))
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
        knet 支持用户态网卡Bond测试
        前置条件：
            1.准备服务端和客户端,服务端可以是虚机
            2.服务端已安装好knet
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.kunpeng lab环境信息取"server_pf1"为服务端业务端口,虚机默认"0000:06:00.0"
            4.kunpeng lab环境信息取"client_pf1"为客户端业务端口
    """

    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])

    if env.virtualized:
        KnetChannel.knet_print_failed("用户态Bond用例仅限物理机执行")
        raise Exception()
    else:
        # 创建物理机channel
        server_channel = KnetChannel(ssh_host)
        server_channel.clean_environment()
        server_channel.knet_get_self_int_info_by_pci(env.attr.get("server_pf1"))

    client_channel = KnetChannel(ssh_client)
    client_channel.knet_get_self_int_info_by_pci(env.attr.get("client_pf1"))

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

    # 配置用户态bond
    server_channel2 = KnetChannel(ssh_host)
    server_channel2.knet_get_self_int_info_by_pci(env.attr.get("server_pf2"))
    server_channel2.knet_set_dpdk_bind_port(server_channel2.int_info)

    server_channel.knet_comm_conf["interface"]["user_bond_enable"] = 1
    server_channel.knet_comm_conf["interface"]["user_bond_mode"] = 4
    server_channel.knet_comm_conf["interface"]["bdf_nums"] = [server_channel.int_info.pci, server_channel2.int_info.pci]
    server_channel.knet_comm_conf["hw_offload"]["bifur_enable"] = 0
    server_channel.knet_comm_conf["hw_offload"]["lro"] = 1
    server_channel.knet_comm_conf["hw_offload"]["tso"] = 1
    server_channel.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
    server_channel.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
    server_channel.knet_comm_conf["proto_stack"]["def_sendbuf"] = 1048576
    server_channel.knet_comm_conf["proto_stack"]["def_recvbuf"] = 1048576
    server_channel.knet_comm_conf["proto_stack"]["zcopy_sge_len"] = 4096
    server_channel.knet_comm_conf["proto_stack"]["zcopy_sge_num"] = 2097152

    server_channel.knet_comm_conf["dpdk"]["tx_cache_size"] = 1024
    server_channel.knet_comm_conf["dpdk"]["rx_cache_size"] = 1024
    server_channel.knet_comm_conf["dpdk"]["socket_mem"] = "--socket-mem=4096"
    server_channel.knet_comm_conf["dpdk"]["socket_limit"] = "--socket-limit=4096"
    server_channel.knet_set_config(server_channel.knet_comm_conf)
    
    yield server_channel, server_channel2, client_channel

    # 解绑网卡,销毁虚机
    server_channel.knet_unbind_dpdk_port(server_channel.int_info)
    server_channel.knet_unbind_dpdk_port(server_channel2.int_info)
    if temp_flag:
        server_channel.knet_send_cmd(f"ip addr del {server_channel.int_info.ip}/24 dev {server_channel.int_info.logic}")
        client_channel.knet_send_cmd(f"ip addr del {client_channel.int_info.ip}/24 dev {client_channel.int_info.logic}")
    if server_channel.is_vm:
        server_channel.destroy_and_undefine_vm(ssh_host, "vm1")

    ssh_host.close()
    ssh_client.close()
