# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

import socket
import fcntl
import os
import struct

# 定义常量（确保跨平台兼容）
IP_PKTINFO = 8  # Linux 特有，注意：macOS/BSD 不支持

# socket配置列表 —— 添加 level 字段
sock_info_configs = [
    {"family": "SockInfo", "name": "NOMARL", "type": socket.SOCK_STREAM, "level": None, "option": 0, "value": 0},
    {"family": "SockInfo", "name": "isReuseAddr", "type": socket.SOCK_STREAM, "level": socket.SOL_SOCKET, "option": socket.SO_REUSEADDR, "value": 1},
    {"family": "SockInfo", "name": "isBroadcast", "type": socket.SOCK_DGRAM, "level": socket.SOL_SOCKET, "option": socket.SO_BROADCAST, "value": 1},
    {"family": "SockInfo", "name": "isKeepAlive", "type": socket.SOCK_STREAM, "level": socket.SOL_SOCKET, "option": socket.SO_KEEPALIVE, "value": 1},
    {"family": "SockInfo", "name": "isLingerOnoff", "type": socket.SOCK_STREAM, "level": socket.SOL_SOCKET, "option": socket.SO_LINGER, "value": struct.pack('ii', 1, 10), "value2": 10},
    {"family": "SockInfo", "name": "isNonblock", "type": socket.SOCK_STREAM, "level": None, "option": 0, "value": 1},
    {"family": "SockInfo", "name": "rcvTimeout", "type": socket.SOCK_STREAM, "level": socket.SOL_SOCKET, "option": socket.SO_RCVTIMEO, "value": struct.pack('ll', 5, 0), "value2": 5000},
    {"family": "SockInfo", "name": "sndTimeout", "type": socket.SOCK_STREAM, "level": socket.SOL_SOCKET, "option": socket.SO_SNDTIMEO, "value": struct.pack('ll', 5, 0), "value2": 5000},
    {"family": "SockInfo", "name": "sndHiwat", "type": socket.SOCK_STREAM, "level": socket.SOL_SOCKET, "option": socket.SO_SNDBUF, "value": 8193},
    {"family": "SockInfo", "name": "rcvHiwat", "type": socket.SOCK_STREAM, "level": socket.SOL_SOCKET, "option": socket.SO_RCVBUF, "value": 8194},
    {"family": "SockInfo", "name": "priority", "type": socket.SOCK_STREAM, "level": socket.SOL_SOCKET, "option": socket.SO_PRIORITY, "value": 3},
    # {"family": "SockInfo", "name": "sndLowat", "type": socket.SOCK_STREAM, "level": socket.SOL_SOCKET, "option": socket.SO_SNDLOWAT, "value": 0}, # 选项不支持设置
    {"family": "SockInfo", "name": "rcvLowat", "type": socket.SOCK_STREAM, "level": socket.SOL_SOCKET, "option": socket.SO_RCVLOWAT, "value": 1024},

    {"family": "InetSkInfo", "name": "ttl", "type": socket.SOCK_STREAM, "level": socket.IPPROTO_IP, "option": socket.IP_TTL, "value": 64},
    {"family": "InetSkInfo", "name": "tos", "type": socket.SOCK_STREAM, "level": socket.IPPROTO_IP, "option": socket.IP_TOS, "value": 0x10},
    {"family": "InetSkInfo", "name": "isPktInfo", "type": socket.SOCK_DGRAM, "level": socket.IPPROTO_IP, "option": IP_PKTINFO, "value": 1},  # 通常用于 UDP
    
    {"family": "TcpBaseInfo", "name": "nodelay", "type": socket.SOCK_STREAM, "level": socket.IPPROTO_TCP, "option": socket.TCP_NODELAY, "value": 1},
    {"family": "TcpBaseInfo", "name": "cork", "type": socket.SOCK_STREAM, "level": socket.IPPROTO_TCP, "option": socket.TCP_CORK, "value": 1},
    {"family": "TcpBaseInfo", "name": "deferAccept", "type": socket.SOCK_STREAM, "level": socket.IPPROTO_TCP, "option": socket.TCP_DEFER_ACCEPT, "value": 1},
    
    {"family": "TcpTransInfo", "name": "mss", "type": socket.SOCK_STREAM, "level": socket.IPPROTO_TCP, "option": socket.TCP_MAXSEG, "value": 1461},
    {"family": "TcpTransInfo", "name": "keepIdle", "type": socket.SOCK_STREAM, "level": socket.IPPROTO_TCP, "option": socket.TCP_KEEPIDLE, "value": 60, "value2": 120}, # 实际值为设置值的两倍
    {"family": "TcpTransInfo", "name": "keepIntvl", "type": socket.SOCK_STREAM, "level": socket.IPPROTO_TCP, "option": socket.TCP_KEEPINTVL, "value": 12, "value2": 24}, # 实际值为设置值的两倍
    {"family": "TcpTransInfo", "name": "keepProbes", "type": socket.SOCK_STREAM, "level": socket.IPPROTO_TCP, "option": socket.TCP_KEEPCNT, "value": 12},
    {"family": "TcpTransInfo", "name": "userTimeout", "type": socket.SOCK_STREAM, "level": socket.IPPROTO_TCP, "option": socket.TCP_USER_TIMEOUT, "value": 30001},
    {"family": "TcpTransInfo", "name": "synRetries", "type": socket.SOCK_STREAM, "level": socket.IPPROTO_TCP, "option": socket.TCP_SYNCNT, "value": 5}, # 次数设置有限制，少于6
    # {"family": "TcpTransInfo", "name": "tcpKeepIdleLmit", "type": socket.SOCK_STREAM, "level": socket.IPPROTO_TCP, "option": socket.TCP_KEEPIDLE_LIMIT, "value": 1} # 选项不被支持
]

sockets = []
for config in sock_info_configs:
    sock = socket.socket(socket.AF_INET, config["type"])
    fd = sock.fileno()

    if isinstance(config['value'], bytes):
        print(f"family={config['family']}, name={config['name']}: fd={fd}, type={config['type']}, option={config['option']}, value={config['value2']}")
    elif config['name'] == "keepIdle" or config['name'] == "keepIntvl":
        print(f"family={config['family']}, name={config['name']}: fd={fd}, type={config['type']}, option={config['option']}, value={config['value2']}")
    else:
        print(f"family={config['family']}, name={config['name']}: fd={fd}, type={config['type']}, option={config['option']}, value={config['value']}")

    if config["name"] == "NOMARL":
        pass
    elif config["name"] == "isNonblock":
        flags = fcntl.fcntl(fd, fcntl.F_GETFL)
        fcntl.fcntl(fd, fcntl.F_SETFL, flags | os.O_NONBLOCK)
    else:
        sock.setsockopt(config["level"], config["option"], config["value"])
    
    sockets.append(sock)

input("press any key to exit...")

# 清理
for sock in sockets:
    sock.close()
