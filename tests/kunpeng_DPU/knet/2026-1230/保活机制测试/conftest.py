# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import os
import re
import time

import pytest

from lib.dpu.get_env import env
from resources.DPU.base.ssh import SSHConnect
from resources.DPU.system_fuc.knet.knet_api import KnetChannel


@pytest.fixture(scope="session")
def init_env():
    """
        保活机制测试特性
        前置条件：
            1.准备服务端和客户端,服务端已安装好knet,已接管网卡
            2.服务端与客户端业务口可互通
            3.环境信息取"server_pf2"为服务端业务端口,"client_pf2"为客户端业务端口
        说明：
            表格"在vm1中启动"属业务侧组网描述,当前按host1/host2通道执行,不额外建虚机
            (见 automation/criteria.md C-18、env-and-entry.md §9)
    """
    KnetChannel.knet_print("start knet keepalive test...")

    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])
    server_channel = KnetChannel(ssh_host)
    client_channel = KnetChannel(ssh_client)

    server_channel.clean_environment()
    server_channel.knet_get_self_int_info_by_pci(env.attr.get("server_pf2"))
    client_channel.knet_get_self_int_info_by_pci(env.attr.get("client_pf2"))

    temp_flag = False
    if server_channel.int_info.ip == "" or client_channel.int_info.ip == "":
        KnetChannel.knet_print("有一端缺少业务ip, 临时配置一个...")
        server_channel.int_info.ip = server_channel.temp_server_ip
        client_channel.int_info.ip = client_channel.temp_client_ip
        server_channel.knet_set_temp_port(server_channel.int_info)
        client_channel.knet_set_temp_port(client_channel.int_info)
        temp_flag = True

    # 服务端接管网卡(单端劫持), 客户端走内核协议栈以便 tcpdump 抓到双向报文
    if server_channel.knet_set_dpdk_bind_port(server_channel.int_info):
        KnetChannel.knet_print_failed("配置服务端环境失败!")
        raise Exception("服务端接管网卡失败")

    server_channel.knet_get_self_config()
    server_channel.knet_set_interface_conf(server_channel.knet_comm_conf, server_channel.int_info)
    server_channel.knet_set_config(server_channel.knet_comm_conf)

    yield server_channel, client_channel

    # 收尾: 先恢复客户端地址, 再解绑网卡, 避免下一轮用例连不上客户端(C-20)
    KeepAliveIp.ensure_restored(client_channel)
    server_channel.knet_unbind_dpdk_port(server_channel.int_info)
    if temp_flag:
        server_channel.knet_send_cmd(
            f"ip addr del {server_channel.int_info.ip}/24 dev {server_channel.int_info.logic}")
        client_channel.knet_send_cmd(
            f"ip addr del {client_channel.int_info.ip}/24 dev {client_channel.int_info.logic}")

    ssh_host.close()
    ssh_client.close()


class KeepAliveClock:
    """取被测机(客户端)的本地时间, 保证阶段标记与抓包时间戳同一时钟源。"""

    TIME_PATTERN = re.compile(r"\d+\.\d+")

    @staticmethod
    def now(channel: KnetChannel):
        output = channel.knet_send_recv("date +%s.%N")
        matched = KeepAliveClock.TIME_PATTERN.findall(output or "")
        if not matched:
            KnetChannel.knet_print_failed(f"获取被测机时间戳失败:{output}")
            raise AssertionError(f"获取被测机时间戳失败:{output}")
        return float(matched[-1])


class KeepAliveDemo:
    """保活 demo 的部署与启停(口径见 automation/criteria.md C-18)。"""

    SOURCE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "keepalive", "keepalive.c")
    SOURCE_NAME = "keepalive.c"
    PORT = 12345

    # 命令回显会被通道原样带回, 因此完成标记/计数值都放在 "=" 右侧, 回显行不会命中
    # channel_get__pure_output 的注释也确认了首行是命令回显
    DISCONNECT_CMD = ("pkill -9 -f '^[.]/keepalive client'; sleep 1; "
                      "echo KEEPALIVE_CLIENT_COUNT=$(pgrep -c -f '^[.]/keepalive client' || true)")
    CLIENT_COUNT_PATTERN = re.compile(r"KEEPALIVE_CLIENT_COUNT=(\d+)")

    MARKER_SERVER_READY = "KEEPALIVE_SERVER_READY"
    MARKER_SERVER_ACCEPTED = "KEEPALIVE_SERVER_ACCEPTED"
    MARKER_DATA_END = "KEEPALIVE_DATA_END"
    MARKER_CLIENT_READY = "KEEPALIVE_CLIENT_READY"
    MARKER_CLIENT_DATA_END = "KEEPALIVE_CLIENT_DATA_END"
    MARKER_CLIENT_CLOSED = "KEEPALIVE_CLIENT_CLOSED"

    MARK_TS_PATTERN = re.compile(r"ts=(\d+\.\d+)")

    @staticmethod
    def preload_prefix(channel: KnetChannel):
        """LD_PRELOAD 取值由部署决定, 与 knet_start_redis_server 的取法保持一致。"""
        if channel.user != "root":
            return "LD_PRELOAD=libknet_frame.so "
        return "LD_PRELOAD=/usr/lib64/libknet_frame.so "

    @staticmethod
    def deploy(channel: KnetChannel, deploy_path: str):
        remote_file = deploy_path + KeepAliveDemo.SOURCE_NAME
        channel.send_file_to_host(KeepAliveDemo.SOURCE_FILE, remote_file)
        return remote_file

    @staticmethod
    def start(channel: KnetChannel, role: str, deploy_path: str, server_ip: str, client_ip: str,
              keep_idle=None, keep_interval=None, keep_count=None, hijack=None, wait_time=15):
        """编译并前台启动 demo; 只有 server 端加 LD_PRELOAD, client 端走内核协议栈。"""
        KeepAliveDemo.deploy(channel, deploy_path)

        args = f"{role} {server_ip} {client_ip}"
        if keep_idle is not None:
            args = f"{args} {keep_idle} {keep_interval} {keep_count}"
        run_cmd = f"./keepalive {args}"

        if hijack is None:
            hijack = role == "server"
        if hijack:
            run_cmd = KeepAliveDemo.preload_prefix(channel) + run_cmd

        cmd = f"cd {deploy_path} && gcc -O0 -o keepalive keepalive.c && {run_cmd}"
        expect = KeepAliveDemo.MARKER_SERVER_READY if role == "server" else KeepAliveDemo.MARKER_CLIENT_READY
        return channel.knet_channel_start_process(cmd, expect, wait_time=wait_time)

    @staticmethod
    def marker_ts(output: str, marker: str):
        """从 demo 输出的标记行里取客户端时间戳。"""
        for line in (output or "").splitlines():
            if marker in line:
                matched = KeepAliveDemo.MARK_TS_PATTERN.search(line)
                if matched:
                    return float(matched.group(1))
        return None

    @staticmethod
    def marker_endpoint(output: str, marker: str):
        """从标记行里取 <ip>:<port>; 例如 KEEPALIVE_CLIENT_READY <client_ip>:<local_port>。"""
        for line in (output or "").splitlines():
            if marker not in line:
                continue
            matched = re.search(r"(\d+\.\d+\.\d+\.\d+):(\d+)", line)
            if matched:
                return matched.group(1), int(matched.group(2))
        return None, None

    @staticmethod
    def wait_marker(channel: KnetChannel, marker: str, timeout=60, initial=""):
        """轮询通道输出直到出现标记(C-21: 禁止忙等)。

        initial 传入"已经取回的输出": 前台进程的标记可能在 start() 的等待窗口里就被读走了,
        此时通道缓冲已空, 只靠轮询会一直等不到。
        """
        buffer = initial or ""
        if marker in buffer:
            return True, buffer
        deadline = time.time() + timeout
        while time.time() < deadline:
            buffer += channel.knet_recv_output(wait_time=1)
            if marker in buffer:
                return True, buffer
        return False, buffer

    @staticmethod
    def disconnect(channel: KnetChannel):
        """断开(结束)客户端进程, 并回读剩余进程数。

        内部先 pkill 再 pgrep, 返回值就是"还剩几个客户端进程", 正常应为 0。
        C-18: 必须在**删除客户端地址之后**调用 —— 否则 kill 时内核会发 FIN,
        服务端收到 FIN 就停掉保活定时器, 第三/四阶段不会出现。
        回读值走 "=" 右侧, 命令回显行 `=$(pgrep …)` 不会命中, 不会被误判。
        """
        output = channel.knet_send_recv(KeepAliveDemo.DISCONNECT_CMD, wait_time=5)
        matched = KeepAliveDemo.CLIENT_COUNT_PATTERN.findall(output or "")
        if not matched:
            KnetChannel.knet_print_failed(f"读取客户端进程数失败:{output}")
            return -1
        return int(matched[-1])


class KeepAliveIp:
    """客户端业务 IP 的删除与恢复(口径见 automation/criteria.md C-20)。

    判定不用 "输出里是否出现 IP 字串": 交互通道会把命令本身回显到 buffer, 而命令里必然带 IP,
    那样 does_not_contain 永远失败。这里改成回读该口的匹配地址条数(0/1), 回显行是命令文本、
    不是纯数字行, 因此不会被误判。
    """

    PREFIX = 24
    COUNT_PATTERN = re.compile(r"^\s*(\d+)\s*$", re.MULTILINE)

    @staticmethod
    def count(channel: KnetChannel, ip: str, dev: str, prefix=None):
        prefix = KeepAliveIp.PREFIX if prefix is None else prefix
        output = channel.knet_send_recv(
            f"ip -4 -o addr show dev {dev} | grep -c ' inet {ip}/{prefix} ' || true")
        matched = KeepAliveIp.COUNT_PATTERN.findall(output or "")
        if not matched:
            KnetChannel.knet_print_failed(f"读取 {dev} 地址表失败:{output}")
            return -1
        return int(matched[-1])

    @staticmethod
    def delete(channel: KnetChannel, ip: str, dev: str, prefix=None):
        prefix = KeepAliveIp.PREFIX if prefix is None else prefix
        channel.knet_send_cmd(f"ip addr del {ip}/{prefix} dev {dev} 2>/dev/null || true")
        return KeepAliveIp.count(channel, ip, dev, prefix)

    @staticmethod
    def restore(channel: KnetChannel, ip: str, dev: str, prefix=None):
        prefix = KeepAliveIp.PREFIX if prefix is None else prefix
        channel.knet_send_cmd(f"ip addr add {ip}/{prefix} dev {dev} 2>/dev/null || true")
        return KeepAliveIp.count(channel, ip, dev, prefix)

    @staticmethod
    def ensure_restored(channel: KnetChannel, logic=None, ip=None):
        """收尾幂等恢复: 地址不在时补回, 失败不抛异常。"""
        try:
            dev = logic or channel.int_info.logic
            address = ip or channel.int_info.ip
            if KeepAliveIp.count(channel, address, dev) == 1:
                return True
            KeepAliveIp.restore(channel, address, dev)
            return KeepAliveIp.count(channel, address, dev) == 1
        except Exception as error:  # noqa: BLE001 - 收尾阶段不能因异常中断后续清理
            KnetChannel.knet_print_failed(f"恢复客户端地址失败:{error}")
            return False


class KeepAliveTrace:
    """按五阶段切分 tcpdump 抓包结果(口径见 automation/criteria.md C-19)。

    tcpdump 的文本有两种排版, 解析必须都认:
      1) 不带 -v: 时间戳/地址/Flags 在同一行
         1795851367.367584 IP 192.168.1.56.26952 > 192.168.1.54.12345: Flags [.], ack 1, win 502, length 0
      2) 带 -v(C-19 的口径): 时间戳和 IP 头单独一行, TCP 部分在下一行
         1795851367.367422 IP (tos 0x0, ttl 64, id 20267, offset 0, flags [DF], proto TCP (6), length 60)
         192.168.1.56.26952 > 192.168.1.54.12345: Flags [S], seq 4136183713, win 64240, length 0
    """

    # 单行格式
    SINGLE_PATTERN = re.compile(
        r"^(?P<ts>\d+\.\d+)\s+IP\s+"
        r"(?P<src>\d+\.\d+\.\d+\.\d+\.\d+)\s+>\s+(?P<dst>\d+\.\d+\.\d+\.\d+\.\d+):\s+"
        r"Flags\s+\[(?P<flags>[^\]]*)\].*?length\s+(?P<length>\d+)\s*$"
    )
    # -v 格式的 IP 头行(时间戳在这里)
    HEADER_PATTERN = re.compile(r"^(?P<ts>\d+\.\d+)\s+IP\s+\(.*\)\s*$")
    # -v 格式的 TCP 行(没有时间戳, 用上一行的)
    TCP_PATTERN = re.compile(
        r"^(?P<src>\d+\.\d+\.\d+\.\d+\.\d+)\s+>\s+(?P<dst>\d+\.\d+\.\d+\.\d+\.\d+):\s+"
        r"Flags\s+\[(?P<flags>[^\]]*)\].*?length\s+(?P<length>\d+)\s*$"
    )

    # RST/FIN/SYN 不是保活包; 探测耗尽后内核会补一个 RST, 不能算进探测次数
    NON_KEEPALIVE_FLAGS = ("R", "F", "S")

    PHASE_NAMES = ("phase1", "phase2", "phase3", "phase4", "phase5")

    @staticmethod
    def endpoint(address: str):
        """把 "192.168.1.56.26952" 拆成 (ip, port)。"""
        ip, _, port = address.rpartition(".")
        return ip, int(port)

    @staticmethod
    def record(ts, src, dst, flags, length):
        src_ip, src_port = KeepAliveTrace.endpoint(src)
        dst_ip, dst_port = KeepAliveTrace.endpoint(dst)
        return {
            "ts": ts,
            "src_ip": src_ip,
            "src_port": src_port,
            "dst_ip": dst_ip,
            "dst_port": dst_port,
            "flags": flags,
            "length": int(length),
        }

    @staticmethod
    def parse_packets(tcpdump_output: str):
        packets = []
        pending_ts = None
        for raw_line in (tcpdump_output or "").splitlines():
            line = raw_line.strip()

            single = KeepAliveTrace.SINGLE_PATTERN.match(line)
            if single is not None:
                packets.append(KeepAliveTrace.record(
                    float(single.group("ts")), single.group("src"), single.group("dst"),
                    single.group("flags"), single.group("length")))
                continue

            header = KeepAliveTrace.HEADER_PATTERN.match(line)
            if header is not None:
                pending_ts = float(header.group("ts"))
                continue

            if pending_ts is None:
                continue
            tcp = KeepAliveTrace.TCP_PATTERN.match(line)
            if tcp is not None:
                packets.append(KeepAliveTrace.record(
                    pending_ts, tcp.group("src"), tcp.group("dst"),
                    tcp.group("flags"), tcp.group("length")))
                pending_ts = None
        return packets

    @staticmethod
    def is_keepalive(packet):
        if packet["length"] != 0:
            return False
        return not any(flag in packet["flags"] for flag in KeepAliveTrace.NON_KEEPALIVE_FLAGS)

    @staticmethod
    def select_conn(packets, server_ip: str, client_ip: str, client_port: int):
        """只取该连接的报文, 并按方向标注; 恢复 IP 后旧连接的探测包不得混入阶段五。"""
        selected = []
        for packet in packets:
            if (packet["src_ip"] == client_ip and packet["src_port"] == client_port
                    and packet["dst_ip"] == server_ip):
                packet["direction"] = "c2s"
            elif (packet["src_ip"] == server_ip and packet["dst_ip"] == client_ip
                    and packet["dst_port"] == client_port):
                packet["direction"] = "s2c"
            else:
                continue
            selected.append(packet)
        return selected

    @staticmethod
    def directions(phase):
        return sorted({packet["direction"] for packet in phase})

    @staticmethod
    def intervals(phase, way=None):
        """同一方向的相邻报文间隔; 混方向求间隔会把两个方向的包错开, 没有意义。"""
        stamps = sorted(packet["ts"] for packet in phase
                        if way is None or packet["direction"] == way)
        return [current - previous for previous, current in zip(stamps, stamps[1:])]

    @staticmethod
    def median(values):
        ordered = sorted(values)
        if not ordered:
            return None
        middle = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[middle]
        return (ordered[middle - 1] + ordered[middle]) / 2.0

    @staticmethod
    def burst_starts(stamps, gap_threshold):
        """把同一方向的报文按"探测周期"聚成簇, 返回每簇的首包时间。

        实测每个保活周期里不止一个零长度包: 探测包 + 对端回它的 ACK 相隔 0.3~0.5 秒,
        直接求相邻间隔会得到 0.5 秒这种假间隔。按间隔把"一次交互"聚成一簇,
        簇首之间的间隔才是表格说的"保活包发送间隔"。
        """
        starts = []
        previous = None
        for stamp in sorted(stamps):
            if previous is None or stamp - previous > gap_threshold:
                starts.append(stamp)
            previous = stamp
        return starts

    @staticmethod
    def cycle_median(phase, way, gap_threshold):
        """一次保活交互到下一次的间隔中位数(阶段二/五的 keep_idle 判定用)。"""
        stamps = [packet["ts"] for packet in phase if packet["direction"] == way]
        starts = KeepAliveTrace.burst_starts(stamps, gap_threshold)
        return KeepAliveTrace.median(
            [current - previous for previous, current in zip(starts, starts[1:])])

    @staticmethod
    def analyze(tcpdump_output: str, markers: dict, keep_idle: int, keep_interval: int):
        """返回五阶段统计; 解析失败返回 None(不得静默当成 0 个包)。"""
        packets = KeepAliveTrace.parse_packets(tcpdump_output)
        if not packets:
            KnetChannel.knet_print_failed("解析抓包失败:没有解析到任何 tcp 报文")
            return None

        required = ["server_ip", "client_ip", "client_port", "client_port_new",
                    "t_start", "t_data_end", "t_disconnect", "t_restore", "t_data_end_new", "t_end"]
        missing = [key for key in required if markers.get(key) is None]
        if missing:
            KnetChannel.knet_print_failed(f"阶段标记缺失:{missing}")
            return None

        server_ip = markers["server_ip"]
        client_ip = markers["client_ip"]
        t_start = markers["t_start"]
        t_data_end = markers["t_data_end"]
        t_disconnect = markers["t_disconnect"]
        t_restore = markers["t_restore"]
        t_data_end_new = markers["t_data_end_new"]
        t_end = markers["t_end"]
        # 一次保活交互内部的包间隔远小于保活时间, 用半个 keep_idle 作为分簇门限
        cycle_gap = keep_idle / 2.0

        first_conn = KeepAliveTrace.select_conn(
            packets, server_ip, client_ip, markers["client_port"])

        phase1 = [packet for packet in first_conn
                  if packet["length"] > 0 and t_start <= packet["ts"] <= t_data_end]
        phase2 = [packet for packet in first_conn
                  if KeepAliveTrace.is_keepalive(packet) and t_data_end < packet["ts"] <= t_disconnect]
        probes = [packet for packet in first_conn
                  if KeepAliveTrace.is_keepalive(packet) and packet["direction"] == "s2c" and t_disconnect < packet["ts"] <= t_restore]
        # 阶段三 = 首探测(间隔 keep_idle), 阶段四 = 其后的重传(间隔 keep_interval)
        phase3 = probes[:1]
        phase4 = probes[1:]

        # 阶段五从"重连后的数据传输结束"算起, 否则新连接数据阶段的 ACK 会被当成保活包
        phase5 = [packet for packet in KeepAliveTrace.select_conn(packets, server_ip, client_ip, markers["client_port_new"])
                  if KeepAliveTrace.is_keepalive(packet) and t_data_end_new <= packet["ts"] <= t_end]

        phases = {"phase1": phase1, "phase2": phase2, "phase3": phase3,
                  "phase4": phase4, "phase5": phase5}

        result = {
            "phase_count": sum(1 for name in KeepAliveTrace.PHASE_NAMES if phases.get(name)),
            "server_probe_total": len(phase3) + len(phase4),
        }
        for name in KeepAliveTrace.PHASE_NAMES:
            phase = phases.get(name)
            result[name] = {
                "packets": len(phase),
                "directions": KeepAliveTrace.directions(phase),
                "s2c_median": KeepAliveTrace.median(KeepAliveTrace.intervals(phase, "s2c")),
                "c2s_median": KeepAliveTrace.median(KeepAliveTrace.intervals(phase, "c2s")),
                "s2c_cycle": KeepAliveTrace.cycle_median(phase, "s2c", cycle_gap),
                "c2s_cycle": KeepAliveTrace.cycle_median(phase, "c2s", cycle_gap),
            }
        return result
