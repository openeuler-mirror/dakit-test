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


class TelemetrySockInfo():
    """
        返回值
        "/knet/stack/socket_info": {
            "SockInfo": {
                "protocol": "TCP", "isLingerOnoff": 0, "isNonblock": 1, "isReuseAddr": 1,  "isReusePort": 0,
                "isBroadcast": 0, "isKeepAlive": 0, "isBindDev": 0, "isDontRoute": 0, "options": 6, "error": 0, "pf": "AF_INET", 
                "linger": 0, "flags": 80, "state": 0, "rdSemCnt": 0, "wrSemCnt": 0, "rcvTimeout": -1, "sndTimeout": -1, "sndDataLen": 0, 
                "rcvDataLen": 0, "sndLowat": 1, "sndHiwat": 1048576, "rcvLowat": 1, "rcvHiwat": 1048576, "bandWidth": 0, "priority": 0, 
                "associateFd": 0, "notifyType": 1, "wid": -1
            }, 
            "InetSkInfo": {"ttl": 0, "tos": 0, "mtu": 0, "isIncHdr": 0, "isTos": 0, 
                "isTtl": 0, "isMtu": 0, "isPktInfo": 0, "isRcvTos": 0, "isRcvTtl": 0
            }, 
            "TcpBaseInfo": {"state": "Listen", "connType": 0, 
                "noVerifyCksum": 0, "ackNow": 0, "delayAckEnable": 1, "nodelay": 0, "rttRecord": 0, "cork": 0, "deferAccept": 0, 
                "flags": 0, "wid": -1, "txQueid": -1, "childCnt": 0, "backlog": 511, "accDataCnt": 0, "accDataMax": 2, "dupAckCnt": 0, 
                "caAlgId": 0, "caState": 0, "cwnd": 0, "ssthresh": 0, "seqRecover": 0, "reorderCnt": 3, "rttStartSeq": 0, "srtt": 0, 
                "rttval": 0, "tsVal": 0, "tsEcho": 0, "lastChallengeAckTime": 0, "fastMode": 0, "sndQueSize": 0, "rcvQueSize": 0, 
                "rexmitQueSize": 0, "reassQueSize": 0
            }, 
            "TcpTransInfo": {"lport": 0, "pport": 0, "synOpt": 15, "negOpt": 0, "rcvWs": 0, 
                "sndWs": 0, "rcvMss": 0, "mss": 1460, "iss": 0, "irs": 0, "sndUna": 0, "sndNxt": 0, "sndMax": 0, "sndWnd": 0, "sndUp": 0, 
                "sndWl1": 0, "sndSml": 0, "rcvNxt": 0, "rcvWnd": 0, "rcvMax": 0, "rcvWup": 0, "idleStart": 0, "keepIdle": 14400, 
                "keepIntvl": 150, "keepProbes": 9, "keepProbeCnt": 0, "keepIdleLimit": 0, "keepIdleCnt": 0, "backoff": 0, "maxRexmit": 0, 
                "rexmitCnt": 0, "userTimeout": 0, "userTimeStartFast": 0, "userTimeStartSlow": 0, "fastTimeoutTick": 32768, 
                "slowTimeoutTick": 32768, "delayAckTimoutTick": 32768, "synRetries": 0
            }
        }
    """
    SockInfo = [
        "protocol", "isLingerOnoff", "isNonblock", "isReuseAddr", "isReusePort", "isBroadcast", "isKeepAlive", "isBindDev", 
        "isDontRoute", "options", "error", "pf", "linger", "flags", "state",
        "rdSemCnt", "wrSemCnt", "rcvTimeout", "sndTimeout", "sndDataLen", "rcvDataLen", "sndLowat",
        "rcvLowat", "sndHiwat", "rcvHiwat", "bandWidth", "priority", "associateFd", "notifyType", 
        "wid"
    ]

    InetSkInfo = [
        "ttl", "tos", "mtu", "isIncHdr", "isTos", "isTtl", "isMtu", 
        "isPktInfo", "isRcvTos", "isRcvTtl"
    ]

    TcpBaseInfo = [
        "state", "connType", "noVerifyCksum", "ackNow", "delayAckEnable", "nodelay", "rttRecord", 
        "cork", "deferAccept", "flags", "wid", "txQueid", "childCnt", "backlog", 
        "accDataCnt", "accDataMax", "caAlgId", "caState", "dupAckCnt", "cwnd", "ssthresh", 
        "seqRecover", "reorderCnt", "rttStartSeq", "srtt", "rttval", "tsVal", "tsEcho", 
        "lastChallengeAckTime", "fastMode", "sndQueSize", "rcvQueSize", "rexmitQueSize", "reassQueSize"
    ]

    TcpTransInfo = [
        "lport", "pport", "synOpt", "negOpt", "rcvWs", "sndWs", "rcvMss",
        "mss", "iss", "irs", "sndUna", "sndNxt", "sndMax", "sndWnd", 
        "sndUp", "sndWl1", "sndSml", "rcvNxt", "rcvWnd", "rcvMax", "rcvWup", 
        "idleStart", "keepIdle", "keepIntvl", "keepProbes", "keepProbeCnt", "keepIdleLimit", "keepIdleCnt",
        "backoff", "maxRexmit", "rexmitCnt", "userTimeout", "userTimeStartFast", "userTimeStartSlow", "fastTimeoutTick",
        "slowTimeoutTick", "delayAckTimoutTick", "synRetries"
    ]

    @staticmethod
    def check_info_keys(info_dict, key_type_name):
        expected_keys = getattr(TelemetrySockInfo, key_type_name, None)
        
        if not expected_keys:
            KnetChannel.knet_print_failed(f"未知的检查标准类型: {key_type_name}")
            return False

        if len(info_dict) != len(expected_keys):
            KnetChannel.knet_print_failed(f"{key_type_name}字段数量不匹配: 需要{len(expected_keys)}个, 实际{len(info_dict)}个")
            return False

        # 顺序同步的,直接使用位置校验
        for index, value in enumerate(info_dict):
            if value != expected_keys[index]:
                KnetChannel.knet_print_failed(f"获取到错误的{key_type_name}字段:{value}")
                return False
        return True

    @staticmethod
    def check_value_correct(diction):
        for key, value in diction.items():
            if key not in ["SockInfo", "InetSkInfo", "TcpBaseInfo", "TcpTransInfo"]:
                KnetChannel.knet_print_failed(f"获取到错误的数据:{key}: {value}")
                return False

            # 字段太多了, 这里不一一做检查了, 后续每个字段单独测
        return True

    @staticmethod
    def get_socket_info(channel: KnetChannel, pid, fd):
        key = "/knet/stack/socket_info"
        
        value = ""
        if pid is None:
            value = f"{fd}"
        if fd is None:
            value += f"{pid}"
        else:
            value = f"{pid} {fd}"

        json_data = channel.knet_telemetry_get_item(key, value)
        if json_data is None:
            KnetChannel.knet_print_failed("获取单个连接详细信息失败")
            return None

        # 解析字段值校验
        ret = TelemetrySockInfo.check_value_correct(json_data)
        if ret is False:
            KnetChannel.knet_print_failed("解析字段值校验失败")
            return None
        return json_data

    @staticmethod
    def get_netstat_fd_list(channel: KnetChannel, pid, start, count):
        key = "/knet/stack/net_stat"
        
        if start is None and count is None:
            value = f"{pid}"
        elif start is None:
            value = f"{pid} {count}"
        elif count is None:
            value = f"{pid} {start}"
        else:
            value = f"{pid} {start} {count}"

        json_data = channel.knet_telemetry_get_item(key, value)
        if json_data is None:
            KnetChannel.knet_print_failed("获取所有连接信息失败")
            return None, None

        # 获取fd列表
        tcp_list = []
        udp_list = []
        for key, value in json_data.items():
            fd = re.search("osFd(\d+)", key).group(1)
            if value["proto"] == "TCP":
                tcp_list.append(int(fd))
            elif value["proto"] == "UDP":
                udp_list.append(int(fd))
            else:
                KnetChannel.knet_print_failed(f"获取到未知的协议类型:{value['proto']}")
                return None, None
        return tcp_list, udp_list


@pytest.fixture(scope="session")
def init_env():
    """
        knet 支持查看网卡带宽包率测试物理机
        前置条件：
            1.准备服务端和客户端
            2.服务端已安装好knet
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.kunpeng lab环境信息取"server_pf2"为服务端业务端口
            4.kunpeng lab环境信息取"client_pf2"为客户端业务端口
    """
    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])
    client_channel = KnetChannel(ssh_client)

    if env.virtualized:
        KnetChannel.knet_print_failed("仅限物理机")
        raise Exception()

    # 创建物理机channel
    server_channel = KnetChannel(ssh_host)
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

    # 配置服务器环境单端劫持
    if server_channel.knet_set_dpdk_bind_port(server_channel.int_info):
        KnetChannel.knet_print_failed("配置服务端环境失败!")
        raise Exception()

    server_channel.knet_get_self_config()
    server_channel.knet_set_interface_conf(server_channel.knet_comm_conf, server_channel.int_info)
    server_channel.knet_set_config(server_channel.knet_comm_conf)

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
