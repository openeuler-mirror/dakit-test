# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: BSD-3-Clause
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

# -*- encoding: utf-8 -*-
"""Scapy 报文构造与交互式发包封装。"""
from __future__ import annotations
import random
import time
from resources.DPU.system_fuc.dpdk.dpdk_api import DpdkChannel, RET_ERR, RET_OK


ETHER_IPV4_TYPE = '0x0800'
BROCAST_MAC = "ff:ff:ff:ff:ff:ff"
DEFAULT_SRC_MAC = ""

IPV4_VER = 4
IPV4_IHL = 5
IPV4_TTL = 64
DEFAULT_TOTAL_LEN = 114
DEFAULT_WIN_SIZE = 8192
DEFAULT_VLAN_TYPE = "0x8100"
DEFAULT_TCP_FLAGS = "0x002"

IPV6_VER = 6
ZERO_VALUE = 0
DEFAULT_HOP_LIMIT = 255
DEFAULT_PAY_LEN = 74
DEFAULT_NEXT_HEADER = 59

DEFAULT_VXLAN_FLAGS = 8
DEFAULT_GRE_PRESENT = 0


class Scapy:
    """Scapy 报文构造与交互式发包封装。"""
    def __init__(self, dpdk_channel: DpdkChannel, expect_str=None):
        """
            CN_name: 初始化
            AW_desc: 初始化
            Arg:
                dpdk_channel
                    desc: DpdkChannel 对象
                    type: DpdkChannel
                expect_str
                    desc: 期望结束符
                    type: str
            Examples:
                import dpdkApi
                scapy = dpdkApi.Scapy(channel)
        """
        self.channel = dpdk_channel
        if not expect_str:
            self.expect_str = ">>> \x1b[0m"
        else:
            self.expect_str = expect_str

    def run_scapy(self):
        """
            CN_name: 启动scapy会话
            AW_desc: 启动scapy会话
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).run_scapy()
        """
        # 1. 组装命令
        cmd = r"scapy"
        # 2. 发送命令
        self.channel.dpdk_send_cmd("scapy")
        self.channel.dpdk_recv_output(special_end=self.expect_str)
        return

    def send_packets(self, iface="enp1s0f0", inter=None, count=1, wait_time=10):
        """
            CN_name: 发送报文
            AW_desc: 发送报文
            Arg:
                iface
                    desc: 网口名
                    type: str
                inter
                    desc: 表项索引
                    type: str
                count
                    desc: 数量
                    type: int
                wait_time
                    desc: 等待时间(s)
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).send_packets("str", "str", 0, 0)
        """

        if inter:
            cmd = f"sendp(pkt,iface='{iface}',inter={inter},count={count})"
        else:
            cmd = f"sendp(pkt,iface='{iface}',count={count})"
        self.channel.dpdk_send_cmd(cmd)

        self.channel.dpdk_recv_output(special_end=self.expect_str, wait_time=wait_time)
        time.sleep(1)
        return

    def set_modifier(self, first_value="", value_type="ipv4", count=32, step=1):
        """
            CN_name: 设置字段跳变
            AW_desc: value_type：跳变类型
            Arg:
                first_value
                    desc: 起始值
                    type: str
                value_type
                    desc: 跳变类型
                    type: str
                count
                    desc: 数量
                    type: int
                step
                    desc: 步长
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_modifier("str", "str", 0, 0)
        """
        result_list = []
        if value_type == "ipv4":
            value_list = first_value.split(".")
            temp_value = value_list[0] + "." + value_list[1] + "." + value_list[2] + "."
            result_list = [temp_value + str(item) for item in range(int(value_list[3]), int(value_list[3]) + count * step)]

        elif value_type == "ipv6":
            value_list = first_value.split(":")
            temp_value = value_list[0] + ":" + value_list[1] + ":" + value_list[2] + ":" + value_list[3] + ":" + \
                         value_list[4] + ":" + value_list[5] + ":" + value_list[6] + ":"
            result_list = [temp_value + str(hex(item + int(value_list[7], 16))[2:]) for item in range(count)]

        elif value_type == "tcp" or value_type == "udp" or value_type == "sctp":
            result_list = [int(first_value) + item for item in range(count * step)]

        elif value_type == "seq":
            result_list = [int(first_value) + item * step for item in range(int(count))]

        return result_list

    def set_eth_header(self, eth_header: dict) -> tuple:
        """
            CN_name: 构造Eth头
            AW_desc: 构造Eth头
            Arg:
                eth_header
                    desc: Eth 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_eth_header({})
        """
        src_mac = eth_header.get("src", DEFAULT_SRC_MAC)
        dst_mac = eth_header.get("dst", BROCAST_MAC)
        header_type = eth_header.get("type", ETHER_IPV4_TYPE)
        eth_head = f"Ether(src='{src_mac}',dst='{dst_mac}')"

        return eth_head

    def set_padn_option_header(self, padn_header: dict) -> tuple:
        """
            CN_name: 构造PadN选项
            AW_desc: 构造PadN选项
            Arg:
                padn_header
                    desc: PadN 选项字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_padn_option_header({})
        """
        otype = padn_header.get("otype", 1)
        optlen = padn_header.get("optlen", None)
        optdata = padn_header.get("optdata", "b''")
        eth_head = f"PadN(otype={otype},optlen={optlen},optdata={optdata})"

        return eth_head

    def set_ip_header(self, ip_header: dict) -> tuple:
        """
            CN_name: 构造IPv4头
            AW_desc: 构造IPv4头
            Arg:
                ip_header
                    desc: IPv4 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_ip_header({})
        """
        version = ip_header.get("version", IPV4_VER)
        ip_header_lth = ip_header.get("ihl", None)
        tos = ip_header.get("tos", ZERO_VALUE)
        length = ip_header.get("len", None)
        id_num = ip_header.get("id", ZERO_VALUE)
        src_ip = ip_header.get("src", None)
        dst_ip = ip_header.get("dst", None)
        flags = ip_header.get("flags", ZERO_VALUE)
        frag = ip_header.get("frag", ZERO_VALUE)
        ttl = ip_header.get("ttl", IPV4_TTL)
        proto = ip_header.get("proto", ZERO_VALUE)
        chksum = ip_header.get("chksum", None)
        options = ip_header.get("options", [])

        if isinstance(src_ip, str) and isinstance(dst_ip, str):
            ip_head = f"IP(version={version},ihl={ip_header_lth},tos={tos},len={length},id={id_num}, src='{src_ip}'," \
                      f"dst='{dst_ip}',flags={flags},frag={frag}," \
                      f"ttl={ttl},chksum={chksum},options={options})"
        elif isinstance(src_ip, str) and not isinstance(dst_ip, str):
            ip_head = f"IP(version={version},ihl={ip_header_lth},tos={tos},len={length},id={id_num}, src='{src_ip}'," \
                      f"dst={dst_ip},flags={flags},frag={frag}," \
                      f"ttl={ttl},chksum={chksum},options={options})"
        elif not isinstance(src_ip, str) and isinstance(dst_ip, str):
            ip_head = f"IP(version={version},ihl={ip_header_lth},tos={tos},len={length},id={id_num}, src={src_ip}," \
                      f"dst='{dst_ip}',flags={flags},frag={frag}," \
                      f"ttl={ttl},chksum={chksum},options={options})"
        else:
            ip_head = f"IP(version={version},ihl={ip_header_lth},tos={tos},len={length},id={id_num}, src={src_ip}," \
                      f"dst={dst_ip},flags={flags},frag={frag}," \
                      f"ttl={ttl},chksum={chksum},options={options})"

        return ip_head

    def set_ipv6_header(self, ipv6_header: dict) -> tuple:
        """
            CN_name: 构造IPv6头
            AW_desc: 构造IPv6头
            Arg:
                ipv6_header
                    desc: IPv6 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_ipv6_header({})
        """
        if ipv6_header:
            version = ipv6_header.get("version", IPV6_VER)
            tra_class = ipv6_header.get("tc", ZERO_VALUE)
            flow_label = ipv6_header.get("fl", ZERO_VALUE)
            pay_len = ipv6_header.get("plen", None)
            next_hdr = ipv6_header.get("nh", None)
            hop_limit = ipv6_header.get("hlimt", None)
            src_ip = ipv6_header.get("src", None)
            dst_ip = ipv6_header.get("dst", None)

            if isinstance(src_ip, str) and isinstance(dst_ip, str):
                ipv6_head = f"IPv6(version={version},tc={tra_class},fl={flow_label},plen={pay_len},nh={next_hdr}," \
                            f"hlim={hop_limit},src='{src_ip}',dst='{dst_ip}')"
            elif isinstance(src_ip, str) and not isinstance(dst_ip, str):
                ipv6_head = f"IPv6(version={version},tc={tra_class},fl={flow_label},plen={pay_len},nh={next_hdr}," \
                            f"hlim={hop_limit},src='{src_ip}',dst={dst_ip})"
            elif not isinstance(src_ip, str) and isinstance(dst_ip, str):
                ipv6_head = f"IPv6(version={version},tc={tra_class},fl={flow_label},plen={pay_len},nh={next_hdr}," \
                            f"hlim={hop_limit},src={src_ip},dst='{dst_ip}')"
            else:
                ipv6_head = f"IPv6(version={version},tc={tra_class},fl={flow_label},plen={pay_len},nh={next_hdr}," \
                            f"hlim={hop_limit},src={src_ip},dst={dst_ip})"
        else:
            ipv6_head = f"IPv6()"

        return ipv6_head

    def set_ipv6_hopbyhop(self, ipv6_hopbyhop: dict) -> tuple:
        """
            CN_name: 构造IPv6逐跳扩展头
            AW_desc: 构造IPv6逐跳扩展头
            Arg:
                ipv6_hopbyhop
                    desc: 主机 IPv6_hopbyhop
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_ipv6_hopbyhop({})
        """
        nh = ipv6_hopbyhop.get("nh", ZERO_VALUE)
        options = ipv6_hopbyhop.get("options", [])
        ipv6_next_len = ipv6_hopbyhop.get("len", "None")
        autopad = ipv6_hopbyhop.get("autopad", 1)
        ipv6_hopbyhop = f"IPv6ExtHdrHopByHop(nh={nh},options={options},len={ipv6_next_len},autopad={autopad})"
        return ipv6_hopbyhop

    def set_ipv6_routing(self, ipv6_routing: dict) -> tuple:
        """
            CN_name: 构造IPv6路由扩展头
            AW_desc: 构造IPv6路由扩展头
            Arg:
                ipv6_routing
                    desc: 主机 IPv6_routing
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_ipv6_routing({})
        """
        nh = ipv6_routing.get("nh", ZERO_VALUE)
        type_value = ipv6_routing.get("type", ZERO_VALUE)
        ipv6_next_len = ipv6_routing.get("len", "None")
        segleft = ipv6_routing.get("segleft", "None")
        reserved = ipv6_routing.get("reserved", ZERO_VALUE)
        addresses = ipv6_routing.get("addresses", [])
        ipv6_routing = f"IPv6ExtHdrRouting(nh={nh},type={type_value},len={ipv6_next_len},segleft={segleft}," \
                       f"reserved={reserved},addresses={addresses})"
        return ipv6_routing

    def set_ipv6_destopt(self, ipv6_destopt: dict) -> tuple:
        """
            CN_name: 构造IPv6目的选项头
            AW_desc: 构造IPv6目的选项头
            Arg:
                ipv6_destopt
                    desc: 主机 IPv6_destopt
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_ipv6_destopt({})
        """
        nh = ipv6_destopt.get("nh", ZERO_VALUE)
        options = ipv6_destopt.get("options", [])
        ipv6_next_len = ipv6_destopt.get("len", "None")
        autopad = ipv6_destopt.get("autopad", 1)
        ipv6_destopt = f"IPv6ExtHdrDestOpt(nh={nh},options={options},len={ipv6_next_len},autopad={autopad})"
        return ipv6_destopt

    def set_ipv6_segmentrouting(self, ipv6_segmentrouting: dict) -> tuple:
        """
            CN_name: 构造IPv6段路由头
            AW_desc: 构造IPv6段路由头
            Arg:
                ipv6_segmentrouting
                    desc: 主机 IPv6_segmentrouting
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_ipv6_segmentrouting({})
        """
        nh = ipv6_segmentrouting.get("nh", ZERO_VALUE)
        ipv6_next_len = ipv6_segmentrouting.get("len", "None")
        type_value = ipv6_segmentrouting.get("type", 4)
        segleft = ipv6_segmentrouting.get("segleft", "None")
        lastentry = ipv6_segmentrouting.get("lastentry", "None")
        unused1 = ipv6_segmentrouting.get("unused1", ZERO_VALUE)
        protected = ipv6_segmentrouting.get("protected", ZERO_VALUE)
        oam = ipv6_segmentrouting.get("oam", ZERO_VALUE)
        alert = ipv6_segmentrouting.get("alert", ZERO_VALUE)
        hmac = ipv6_segmentrouting.get("hmac", ZERO_VALUE)
        unused2 = ipv6_segmentrouting.get("unused2", ZERO_VALUE)
        tag = ipv6_segmentrouting.get("tag", ZERO_VALUE)
        addresses = ipv6_segmentrouting.get("addresses", ['::1'])
        tlv_objects = ipv6_segmentrouting.get("tlv_objects", [])
        ipv6_segmentrouting = f"IPv6ExtHdrSegmentRouting(nh={nh},len={ipv6_next_len},type={type_value}," \
                              f"segleft={segleft}," \
                              f"lastentry={lastentry},unused1={unused1},protected={protected},oam={oam}," \
                              f"alert={alert},hmac={hmac},unused2={unused2},tag={tag}," \
                              f"addresses={addresses},tlv_objects={tlv_objects})"
        return ipv6_segmentrouting

    def set_tcp_header(self, tcp_header: dict) -> tuple:
        """
            CN_name: 构造TCP头
            AW_desc: 构造TCP头
            Arg:
                tcp_header
                    desc: TCP 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_tcp_header({})
        """
        sport = tcp_header.get("sport", ZERO_VALUE)
        dport = tcp_header.get("dport", ZERO_VALUE)
        seq = tcp_header.get("seq", ZERO_VALUE)
        ack = tcp_header.get("ack", ZERO_VALUE)
        dataofs = tcp_header.get("dataofs", "None")
        reserved = tcp_header.get("reserved", ZERO_VALUE)
        flags = tcp_header.get("flags", DEFAULT_TCP_FLAGS)
        window = tcp_header.get("window", DEFAULT_WIN_SIZE)
        chksum = tcp_header.get("chksum", "None")
        urgptr = tcp_header.get("urgptr", ZERO_VALUE)
        options = tcp_header.get("options", b'')

        tcp_head = f"TCP(sport={sport},dport={dport},seq={seq},ack={ack},dataofs={dataofs},reserved={reserved}," \
                   f"flags={flags},window={window},chksum={chksum},urgptr={urgptr},options={options})"

        return tcp_head

    def set_udp_header(self, udp_header: dict) -> tuple:
        """
            CN_name: 构造UDP头
            AW_desc: 构造UDP头
            Arg:
                udp_header
                    desc: UDP 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_udp_header({})
        """
        sport = udp_header.get("sport", ZERO_VALUE)
        dport = udp_header.get("dport", ZERO_VALUE)
        udp_len = udp_header.get("len", "None")
        chksum = udp_header.get("chksum", "None")

        udp_head = f"UDP(sport={sport},dport={dport},len={udp_len},chksum={chksum})"

        return udp_head

    def set_sctp_header(self, sctp_header: dict) -> tuple:
        """
            CN_name: 构造SCTP头
            AW_desc: 构造SCTP头
            Arg:
                sctp_header
                    desc: SCTP 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_sctp_header({})
        """
        sport = sctp_header.get("sport", ZERO_VALUE)
        dport = sctp_header.get("dport", ZERO_VALUE)
        tag = sctp_header.get("tag", "None")
        chksum = sctp_header.get("chksum", "None")

        sctp_head = f"SCTP(sport={sport},dport={dport},tag={tag},chksum={chksum})"

        return sctp_head

    def set_sctp_chunkdata(self, sctp_chunkdata: dict) -> tuple:
        """
            CN_name: 构造SCTP数据块
            AW_desc: 构造SCTP数据块
            Arg:
                sctp_chunkdata
                    desc: SCTP ChunkData 字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_sctp_chunkdata({})
        """

        sctp_type = sctp_chunkdata.get("type", ZERO_VALUE)
        reserved = sctp_chunkdata.get("reserved", "None")
        delay_sack = sctp_chunkdata.get("delay_sack", ZERO_VALUE)
        unordered = sctp_chunkdata.get("unordered", ZERO_VALUE)
        beginning = sctp_chunkdata.get("beginning", ZERO_VALUE)
        ending = sctp_chunkdata.get("ending", ZERO_VALUE)
        sctp_len = sctp_chunkdata.get("len", "None")
        tsn = sctp_chunkdata.get("tsn", "None")
        stream_id = sctp_chunkdata.get("stream_id", "None")
        stream_seq = sctp_chunkdata.get("stream_seq", "None")
        proto_id = sctp_chunkdata.get("proto_id", "None")
        data = sctp_chunkdata.get("data", "None")
        sctp_chunkdata = f"SCTPChunkData(type={sctp_type},reserved={reserved},delay_sack={delay_sack}," \
                         f"unordered={unordered},beginning={beginning},ending={ending},len={sctp_len}," \
                         f"tsn={tsn},stream_id={stream_id}, stream_seq={stream_seq},proto_id={proto_id},data={data})"
        return sctp_chunkdata

    def set_vlan_header(self, vlan_header: dict) -> tuple:
        """
            CN_name: 构造VLAN头
            AW_desc: 构造VLAN头
            Arg:
                vlan_header
                    desc: VLAN 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_vlan_header({})
        """
        prio = vlan_header.get("prio", ZERO_VALUE)
        vlan_id = vlan_header.get("id", ZERO_VALUE)
        vlan_num = vlan_header.get("vlan", ZERO_VALUE)
        vlan_type = vlan_header.get("type", DEFAULT_VLAN_TYPE)

        vlan_head = f"Dot1Q(prio={prio},id={vlan_id},vlan={vlan_num},type={vlan_type})"

        return vlan_head

    def set_gre_header(self, gre_header: dict) -> tuple:
        """
            CN_name: 构造GRE头
            AW_desc: 构造GRE头
            Arg:
                gre_header
                    desc: GRE 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_gre_header({})
        """
        if gre_header:
            key_present = gre_header.get("key_present", DEFAULT_GRE_PRESENT)
            key = gre_header.get("key", ZERO_VALUE)
            gre_head = f"GRE(key_present={key_present},key={key})"
        else:
            gre_head = f"GRE()"

        return gre_head

    def set_vxlan_header(self, vxlan_header: dict) -> tuple:
        """
            CN_name: 构造VXLAN头
            AW_desc: 构造VXLAN头
            Arg:
                vxlan_header
                    desc: VXLAN 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_vxlan_header({})
        """
        if vxlan_header:
            flags = vxlan_header.get("flags", DEFAULT_VXLAN_FLAGS)
            reserved0 = vxlan_header.get("reserved0", ZERO_VALUE)
            next_proto = vxlan_header.get("next_proto", ZERO_VALUE)
            reserved1 = vxlan_header.get("reserved1", ZERO_VALUE)
            gpflags = vxlan_header.get("gpflags", ZERO_VALUE)
            gpid = vxlan_header.get("gpid", ZERO_VALUE)
            vni = vxlan_header.get("vni", ZERO_VALUE)
            reserved2 = vxlan_header.get("reserved2", ZERO_VALUE)

            vxlan_head = f"VXLAN(flags={flags},reserved0={reserved0},NextProtocol={next_proto},reserved1={reserved1}," \
                         f"gpflags={gpflags},gpid={gpid},vni={vni},reserved2={reserved2})"
        else:
            vxlan_head = f"VXLAN()"

        return vxlan_head

    def set_ipv6_ext(self, ipv6_ext: dict) -> tuple:
        """
            CN_name: 构造IPv6扩展头
            AW_desc: 构造IPv6扩展头
            Arg:
                ipv6_ext
                    desc: 主机 IPv6_ext
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_ipv6_ext({})
        """
        nh = ipv6_ext.get("nh", ZERO_VALUE)
        ipv6_ext = f"IPv6ExtHdrHopByHop(nh={nh})"

        return ipv6_ext

    def set_ipv6_exthdrfragment(self, ipv6_exthdrfragment: dict) -> tuple:
        """
            CN_name: 构造IPv6分片头
            AW_desc: 构造IPv6分片头
            Arg:
                ipv6_exthdrfragment
                    desc: 主机 IPv6_exthdrfragment
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_ipv6_exthdrfragment({})
        """
        nh = ipv6_exthdrfragment.get("nh", ZERO_VALUE)
        res1 = ipv6_exthdrfragment.get("res1", ZERO_VALUE)
        offset = ipv6_exthdrfragment.get("offset", ZERO_VALUE)
        res2 = ipv6_exthdrfragment.get("res2", ZERO_VALUE)
        m = ipv6_exthdrfragment.get("m", ZERO_VALUE)
        id_value = ipv6_exthdrfragment.get("id", ZERO_VALUE)
        ipv6_exthdrfragment = f"IPv6ExtHdrFragment(nh={nh},res1={res1},offset={offset},res2={res2},m={m},id={id_value})"
        return ipv6_exthdrfragment

    def set_icmp_header(self, icmp_header: dict) -> tuple:
        """
            CN_name: 构造ICMP头
            AW_desc: 构造ICMP头
            Arg:
                icmp_header
                    desc: ICMP 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_icmp_header({})
        """
        icmp_type = icmp_header.get("type", 8)
        code = icmp_header.get("code", ZERO_VALUE)
        chksum = icmp_header.get("chksum", None)
        id_value = icmp_header.get("id", ZERO_VALUE)
        seq = icmp_header.get("seq", ZERO_VALUE)
        ts_ori = icmp_header.get("ts_ori", '25587508')
        ts_rx = icmp_header.get("ts_rx", '25587508')
        ts_tx = icmp_header.get("ts_tx", "'0.0.0.0'")
        gw = icmp_header.get("gw", '25587508')
        ptr = icmp_header.get("ptr", ZERO_VALUE)
        reserved = icmp_header.get("reserved", ZERO_VALUE)
        length = icmp_header.get("length", ZERO_VALUE)
        addr_mask = icmp_header.get("addr_mask", "'0.0.0.0'")
        nexthopmtu = icmp_header.get("nexthopmtu", ZERO_VALUE)
        unused = icmp_header.get("nexthopmtu", b'')
        icmp = f"ICMP(type={icmp_type},code={code},chksum={chksum},id={id_value},seq={seq},ts_ori={ts_ori},ts_rx={ts_rx}," \
               f"ts_tx={ts_tx},gw={gw},ptr={ptr},reserved={reserved},length={length},addr_mask={addr_mask}," \
               f"nexthopmtu={nexthopmtu},unused={unused})"
        return icmp

    def set_arp_header(self, arp_header: dict) -> tuple:
        """
            CN_name: 构造ARP头
            AW_desc: 构造ARP头
            Arg:
                arp_header
                    desc: ARP 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_arp_header({})
        """
        hwtype = arp_header.get("hw_type", 1)
        ptype = arp_header.get("ptype", 2048)
        hwlen = arp_header.get("hwlen", None)
        plen = arp_header.get("plen", None)
        op = arp_header.get("op", 1)
        hwsrc = arp_header.get("hwsrc", None)
        psrc = arp_header.get("psrc", None)
        hwdst = arp_header.get("hwdst", None)
        pdst = arp_header.get("pdst", None)
        arp = f"ARP(hwtype={hwtype},ptype={ptype},hwlen={hwlen},plen={plen},op={op},hwsrc={hwsrc},psrc={psrc}," \
              f"hwdst={hwdst},pdst={pdst})"
        return arp

    def set_vrrp_header(self, vrrp_header: dict) -> tuple:
        """
            CN_name: 构造VRRP头
            AW_desc: 构造VRRP头
            Arg:
                vrrp_header
                    desc: VRRP 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_vrrp_header({})
        """
        version = vrrp_header.get("version", 2)
        ptype = vrrp_header.get("type", 1)
        vrid = vrrp_header.get("vrid", 1)
        priority = vrrp_header.get("priority", 100)
        ipcount = vrrp_header.get("ipcount", None)
        authtype = vrrp_header.get("authtype", ZERO_VALUE)
        adv = vrrp_header.get("adv", 1)
        chksum = vrrp_header.get("chksum", None)
        addrlist = vrrp_header.get("addrlist", [])
        auth1 = vrrp_header.get("auth1", ZERO_VALUE)
        auth2 = vrrp_header.get("auth2", ZERO_VALUE)
        vrrp = f"VRRP(version={version},type={ptype},vrid={vrid},priority={priority},ipcount={ipcount}," \
               f"authtype={authtype},adv={adv},chksum={chksum},addrlist={addrlist},auth1={auth1},auth2={auth2})"
        return vrrp

    def set_icmpv6_request(self, icmpv6_header: dict) -> tuple:
        """
            CN_name: 构造ICMPv6请求
            AW_desc: 构造ICMPv6请求
            Arg:
                icmpv6_header
                    desc: ICMPv6 头字段字典
                    type: dict
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_icmpv6_request({})
        """
        icmpv6_type = icmpv6_header.get("type", 128)
        code = icmpv6_header.get("code", ZERO_VALUE)
        cksum = icmpv6_header.get("cksum", None)
        id_value = icmpv6_header.get("id", ZERO_VALUE)
        seq = icmpv6_header.get("seq", ZERO_VALUE)
        data = icmpv6_header.get("data", b'')
        icmpv6_request = f"ICMPv6EchoRequest(type={icmpv6_type},code={code},cksum={cksum},id={id_value}," \
                         f"seq={seq},data={data})"
        return icmpv6_request

    def set_data_value(self, data_str: str, data_len: int) -> tuple:
        """
            CN_name: 构造报文数据
            AW_desc: 构造报文数据
            Arg:
                data_str
                    desc: 数据内容
                    type: str
                data_len
                    desc: 数据长度
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_data_value("str", 0)
        """
        data_value = f"('{data_str}'*{data_len})"

        return data_value

    def constrct_complete_packet(self, pkt_list):
        """
            CN_name: 拼装完整报文
            AW_desc: 拼装完整报文
            Arg:
                pkt_list
                    desc: 报文分层列表
                    type: list
                payload
                    desc: payload 内容
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).constrct_complete_packet([], "str")
        """

        pkt_cmd = "pkt="
        for pkt in pkt_list:
            if pkt == pkt_list[-1]:
                pkt_cmd = pkt_cmd + pkt
            else:
                pkt_cmd = pkt_cmd + pkt + "/"
        self.channel.dpdk_send_cmd(pkt_cmd, self.expect_str)
        self.channel.dpdk_recv_output()
        return

    def scapy_build_packect(self, data: dict) -> list:
        """
            CN_name: 构造并下发完整报文
            AW_desc: 按 data 中的协议参数构造 Eth[+VLAN...][+IPv4/IPv6][+TCP/UDP]+payload 报文并下发。
            Arg:
                data
                    desc: 报文参数
                    type: dict
                    必填:
                        length: 整帧长度
                        eth_header: Eth头字段, 需包含 src/dst
                        ip_header 或 ipv6_header: 三层头字段, 需包含 src/dst
                    可选:
                        vlan_ids: VLAN ID 列表, 不传或空表示不带VLAN, 多个表示多层VLAN
                        tcp_header / udp_header: 四层头字段
                        data_value: payload 填充字符, 默认随机数字
            Examples:
                import dpdkApi
                data = {"length": 1500,
                        "eth_header": {"src": "", "dst": ""},
                        "ip_header": {"src": "", "dst": ""},
                        "vlan_ids": [100]}
                dpdkApi.Scapy(channel).scapy_build_packect(data)
        """
        # 1. 读取报文参数并计算各层长度
        pkt_len = data.get("length")
        if pkt_len is None:
            raise ValueError("data 缺少整帧长度字段 length")
        vlan_ids = data.get("vlan_ids") or []
        vlan_len = 4 * len(vlan_ids)
        ipv6_header = data.get("ipv6_header")
        ip_header = data.get("ip_header")
        if not ipv6_header and not ip_header:
            raise ValueError("data 缺少 ip_header 或 ipv6_header")
        eth_header = data.get("eth_header") or {}
        if not eth_header.get("src") or not eth_header.get("dst"):
            raise ValueError("data['eth_header'] 需要包含 src 和 dst")

        # 2. 构造Eth头, 带VLAN时外层type为0x8100
        eth_type = "0x86dd" if ipv6_header else "0x0800"
        eth_header = dict(eth_header)
        eth_header["type"] = "0x8100" if vlan_ids else eth_type
        pkt_header = [self.set_eth_header(eth_header)]

        # 3. 构造VLAN层, 外层type为0x8100, 最内层为三层协议类型
        vlan_header = dict(data.get("vlan_header") or {})
        for index, vlan_id in enumerate(vlan_ids):
            vlan_header["vlan"] = vlan_id
            vlan_header["type"] = "0x8100" if index < len(vlan_ids) - 1 else eth_type
            pkt_header.append(self.set_vlan_header(vlan_header))

        # 4. 构造三层头
        if ipv6_header:
            ipv6_header = dict(ipv6_header)
            if not ipv6_header.get("src") or not ipv6_header.get("dst"):
                raise ValueError("data['ipv6_header'] 需要包含 src 和 dst")
            ipv6_header["plen"] = pkt_len - 14 - vlan_len - 40
            pkt_header.append(self.set_ipv6_header(ipv6_header))
            l3_len = 40
        else:
            ip_header = dict(ip_header)
            if not ip_header.get("src") or not ip_header.get("dst"):
                raise ValueError("data['ip_header'] 需要包含 src 和 dst")
            ip_header["len"] = pkt_len - 14 - vlan_len
            pkt_header.append(self.set_ip_header(ip_header))
            l3_len = int(ip_header.get("ihl") or 5) * 4

        # 5. 构造四层头
        l4_len = 0
        if data.get("tcp_header"):
            pkt_header.append(self.set_tcp_header(data["tcp_header"]))
            l4_len = 20
        elif data.get("udp_header"):
            pkt_header.append(self.set_udp_header(data["udp_header"]))
            l4_len = 8

        # 6. 构造payload并拼装完整报文
        data_len = pkt_len - 14 - vlan_len - l3_len - l4_len
        if data_len < 0:
            raise ValueError("length 小于报文头长度")
        data_value = data.get("data_value", str(random.randint(0, 9)))
        pkt_header.append(self.set_data_value(data_value, data_len))

        self.constrct_complete_packet(pkt_header)
        return pkt_header

    def set_byte_value(self, data_str: str):
        """
            CN_name: 构造字节数据
            AW_desc: 把原始字符串作为报文 payload 片段返回（旧接口兼容）。
            Arg:
                data_str
                    desc: 数据内容
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).set_byte_value("str")
        """
        return RET_OK, "{}".format(data_str)

    def show_packet_info(self):
        """
            CN_name: 显示报文信息
            AW_desc: 在 scapy 会话里打印当前 pkt 的各字段。
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).show_packet_info()
        """
        self.channel.dpdk_send_cmd("pkt.show()")
        return self.channel.dpdk_recv_output(special_end=self.expect_str)

    def send_cmd(self, cmd, wait_rsp_timeout=20, expect_val=">>> "):
        """
            CN_name: 执行scapy命令
            AW_desc: 在 scapy 会话里执行任意命令。
            Arg:
                cmd
                    desc: 要执行的命令
                    type: str
                wait_rsp_timeout
                    desc: 等待响应超时(s)
                    type: int
                expect_val
                    desc: 期望结束符
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).send_cmd("show port info 0", 0, "str")
        """
        self.channel.dpdk_send_cmd(cmd, wait_rsp_timeout)
        retstr = self.channel.dpdk_recv_output(
            special_end=expect_val, wait_time=self.channel._wait_polls(wait_rsp_timeout))
        retcode = RET_OK
        for error in ("File", "OSError", "Errno"):
            if error in retstr:
                retcode = RET_ERR
                break
        return retcode, retstr

    def exit_scapy(self):
        """
            CN_name: 退出scapy会话
            AW_desc: 连续 Ctrl+C 后 exit() 退出 scapy 会话。
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).exit_scapy()
        """
        for _ in range(4):
            self.channel.dpdk_send_cmd("%c" % 3)
            retstr = self.channel.dpdk_recv_output(wait_time=2)
            if "KeyboardInterrupt" not in retstr:
                break
        self.channel.dpdk_send_cmd("exit()", 3)
        self.channel.dpdk_recv_output(wait_time=3)
        return RET_OK, ""

    def send_cmd_until_finish(self, cmd, wait_rsp_timeout=10, expect_val=">>> "):
        """
            CN_name: 执行命令直到结束
            AW_desc: 执行 scapy 命令，遇到续行提示时补回车直到结束。
            Arg:
                cmd
                    desc: 要执行的命令
                    type: str
                wait_rsp_timeout
                    desc: 等待响应超时(s)
                    type: int
                expect_val
                    desc: 期望结束符
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Scapy(channel).send_cmd_until_finish("show port info 0", 0, "str")
        """
        self.channel.dpdk_send_cmd(cmd, 3)
        retstr = self.channel.dpdk_recv_output(wait_time=3)
        for _ in range(4):
            if "..." in retstr:
                self.channel.dpdk_send_cmd("")
                retstr = self.channel.dpdk_recv_output(wait_time=2)
            elif "err" in retstr or "Err" in retstr:
                return RET_ERR, retstr
            else:
                self.channel.dpdk_send_cmd("")
                retstr = self.channel.dpdk_recv_output(
                    special_end=expect_val, wait_time=self.channel._wait_polls(wait_rsp_timeout))
        return (RET_OK if expect_val in retstr else RET_ERR), retstr


