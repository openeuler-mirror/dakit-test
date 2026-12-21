# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

from resources.DPU.system_fuc.knet.knet_api import KnetChannel


class KnetTelemetryApi():
    g_dpStatsKeysTcp = [
    "Accepts", "Closed", "ConnAttempt", "ConnDrops", "Connects", "DelayedAck",
    "Drops", "KeepDrops", "KeepProbe", "KeepTMO", "PersistDrops", "PersistTMO",
    "RcvAckBytes", "RcvAckPkts", "RcvAckTooMuch", "RcvDupAck", "RcvBadOff", "RcvBadSum",
    "RcvLocalAddr", "RcvNoTcpHash", "RcvErrAckFlags", "RcvNotSynInListen", "RcvInvalidWidInPassive",
    "RcvDupSyn", "RcvNonAckInSynRcv", "RcvInvalidAck", "RcvErrSeq", "RcvErrOpt", "RcvDataSyn",
    "RcvBytes", "RcvBytesPassive", "RcvBytesActive", "RcvDupBytes", "RcvDupPkts", "RcvAfterWndPkts",
    "RcvAfterWndBytes", "RcvPartDupBytes", "RcvPartDupPkts", "RcvOutOrderPkts", "RcvOutOrderBytes",
    "RcvShort", "RcvTotal", "RcvPkts", "RcvWndProbe", "RcvWndUpdate", "RcvRST",
    "RcvInvalidRST", "RcvSynEstab", "RcvFIN", "RcvRxmtFIN", "RexmtTMO", "RTTUpdated",
    "SegsTimed", "SndBytes", "SndBytesPassive", "SndBytesActive", "SndCtl", "SndPkts",
    "SndProbe", "SndRexmtBytes", "SndAcks", "SndRexmtPkts", "SndTotal", "SndWndUpdate",
    "TMODrop", "RcvExdWndRst", "DropCtlPkts", "DropDataPkts", "SndRST", "SndFIN",
    "FinWait2Drops", "RespChallAcks", "OnceDrivePassiveTsqCnt", "AgeDrops", "BbrSampleCnt",
    "BbrSlowBWCnt", "FrtoSpurios", "FrtoReal", "GenCtrlPktDrop"
    ]

    g_dpStatsKeysConn = [
    "Listen", "SynSent", "SynRcvd", "PAEstablished", "ACEstablished", "PACloseWait",
    "ACCloseWait", "PAFinWait1", "ACFinWait1", "PAClosing", "ACClosing", "PALastAck",
    "ACLastAck", "PAFinWait2", "ACFinWait2", "PATimeWait", "ACTimeWait", "Abort"
    ]

    g_dpStatsKeysPkt = [
    "LinkInPkts", "EthInPkts", "NetInPkts", "IcmpOutPkts", "ArpDeliverPkts",
    "IpBroadcastDeliverPkts", "NonFragDelverPkts", "UptoCtrlPlanePkts", "ReassInFragPkts",
    "ReassOutReassPkts", "NetOutPkts", "EthOutPkts", "FragInPkts", "FragOutPkts",
    "ArpMissResvPkts", "ArpSearchInPkts", "ArpHaveNormalPkts", "RcvIcmpPkts", "NetBadVersionPkts",
    "NetBadHdrLenPkts", "NetBadLenPkts", "NetTooShortPkts", "NetBadChecksumPkts",
    "NetNoProtoPkts", "NetNoRoutePkts", "TcpReassPkts", "UdpInPkts", "UdpOutPkts",
    "TcpInPkts", "SndBufInPkts", "SndBufOutPkts", "SndBufFreePkts", "RcvBufInPkts",
    "RcvBufOutPkts", "RcvBufFreePkts", "Ip6InPkts", "Ip6TooShortPkts", "Ip6BadVerPkts",
    "Ip6BadHeadLenPkts", "Ip6BadLenPkts", "Ip6MutiCastDeliverPkts", "Ip6ExtHdrCntErrPkts",
    "Ip6ExtHdrOverflowPkts", "Ip6HbhHdrErrPkts", "Ip6NoUpperProtoPkts",
    "Ip6ReassInFragPkts", "Ip6FragHdrErrPkts", "Ip6OutPkts", "Ip6FragOutPkts", "KernelFdirCacheMiss"
    ]

    g_dpStatsKeysAbn = [
    "AbnBase", "TimerCycle", "TimerNodeExist", "TimerExpiredInval", "TimerActiveExcept",
    "ConnByListenSk", "RepeatConn", "RefusedConn", "ConnInProg", "AcceptNoChild", "SetOptInval",
    "KpIdInval", "KpInInval", "KpCnInval", "MaxsegInval", "MaxsegDisStat", "DeferAcDisStat",
    "CongetsionAlgInval", "SetOptNotSup", "TcpInfoInval", "GetOptInval", "GetOptNotSup", "SndConnRefused",
    "SndCantSend", "SndConnClosed", "SndNoSpace", "SndbufNoMem", "RcvConnRefused", "RcvConnClosed",
    "WorkerMissMatch", "PortIntervalPutErr", "PortIntervalCntErr"
    ]

    g_dpStatsKeysMem = [
    "InitInitMem", "InitFreeMem", "CpdInitMem", "CpdFreeMem", "DebugInitMem", "DebugFreeMem",
    "NetdevInitMem", "NetdevFreeMem", "NamespaceInitMem", "NamespaceFreeMem", "PbufInitMem", "PbufFreeMem",
    "PmgrInitMem", "PmgrFreeMem", "ShmInitMem", "ShmFreeMem", "TbmInitMem", "TbmFreeMem",
    "UtilsInitMem", "UtilsFreeMem", "WorkerInitMem", "WorkerFreeMem", "FdInitMem", "FdFreeMem",
    "EpollInitMem", "EpollFreeMem", "PollInitMem", "PollFreeMem", "SelectInitMem", "SelectFreeMem",
    "SocketInitMem", "SocketFreeMem", "NetlinkInitMem", "NetlinkFreeMem", "EthInitMem", "EthFreeMem",
    "IpInitMem", "IpFreeMem", "Ip6InitMem", "Ip6FreeMem", "TcpInitMem", "TcpFreeMem",
    "UdpInitMem", "UdpFreeMem"
    ]

    g_dpStatsKeysPbuf = [
    "ipFragPktNum", "tcpReassPktNum", "sendBufPktNum", "recvBufPktNum"
    ]

    tcp_stats_cmd = "/knet/stack/tcp_stat"
    conn_stats_cmd = "/knet/stack/conn_stat"
    pkt_stats_cmd = "/knet/stack/pkt_stat"
    abn_stats_cmd = "/knet/stack/abn_stat"
    mem_stats_cmd = "/knet/stack/mem_stat"
    pbuf_stats_cmd = "/knet/stack/pbuf_stat"

    @staticmethod
    def knet_print(output):
        """
            CN_name: knet打印输出
            AW_desc: knet打印输出
        """
        KnetChannel.knet_print(output)

    def check_keys_exist_tcp(self, process_json):
        """
            CN_name: 校验json_data里 tcp stats里的字段是否都有
            AW_desc: 校验json_data里 tcp stats里的字段是否都有
        """
        json_data = process_json.get(self.tcp_stats_cmd, None)
        if not json_data:
            self.knet_print("校验tcp stats字段错误: 获取json失败")
            return False
        for key in self.g_dpStatsKeysTcp:
            if key not in json_data:
                self.knet_print(f"校验tcp stats字段错误: 获取key:{key}失败")
                self.knet_print(json_data)
                return False
        return True

    def check_keys_exist_conn(self, process_json):
        """
            CN_name: 校验json_data里 conn stats里的字段是否都有
            AW_desc: 校验json_data里 conn stats里的字段是否都有
        """
        json_data = process_json.get(self.conn_stats_cmd, None)
        if not json_data:
            self.knet_print("校验conn stats字段错误: 获取json失败")
            return False
        for key in self.g_dpStatsKeysConn:
            if key not in json_data:
                self.knet_print(f"校验conn stats字段错误: 获取key:{key}失败")
                self.knet_print(json_data)
                return False
        return True

    def check_keys_exist_pkt(self, process_json):
        """
            CN_name: 校验json_data里 pkts stats里的字段是否都有
            AW_desc: 校验json_data里 pkts stats里的字段是否都有
        """
        json_data = process_json.get(self.pkt_stats_cmd, None)
        if not json_data:
            self.knet_print("校验pkts stats字段错误: 获取json失败")
            return False
        for key in self.g_dpStatsKeysPkt:
            if key not in json_data:
                self.knet_print(f"校验pkts stats字段错误: 获取key:{key}失败")
                self.knet_print(json_data)
                return False
        return True

    def check_keys_exist_abn(self, process_json):
        """
            CN_name: 校验json_data里 abn stats里的字段是否都有
            AW_desc: 校验json_data里 abn stats里的字段是否都有
        """
        json_data = process_json.get(self.abn_stats_cmd, None)
        if not json_data:
            self.knet_print("校验abn stats字段错误: 获取json失败")
            return False
        for key in self.g_dpStatsKeysAbn:
            if key not in json_data:
                self.knet_print(f"校验abn stats字段错误: 获取key:{key}失败")
                self.knet_print(json_data)
                return False
        return True

    def check_keys_exist_mem(self, process_json):
        """
            CN_name: 校验json_data里 mem stats里的字段是否都有
            AW_desc: 校验json_data里 mem stats里的字段是否都有
        """
        json_data = process_json.get(self.mem_stats_cmd, None)
        if not json_data:
            self.knet_print("校验mem stats字段错误: 获取json失败")
            return False
        for key in self.g_dpStatsKeysMem:
            if key not in json_data:
                self.knet_print(f"校验mem stats字段错误: 获取key:{key}失败")
                self.knet_print(json_data)
                return False
        return True

    def check_keys_exist_pbuf(self, process_json):
        """
            CN_name: 校验json_data里 pbuf stats里的字段是否都有
            AW_desc: 校验json_data里 pbuf stats里的字段是否都有
        """
        json_data = process_json.get(self.pbuf_stats_cmd, None)
        if not json_data:
            self.knet_print("校验pbuf stats字段错误: 获取json失败")
            return False
        for key in self.g_dpStatsKeysPbuf:
            if key not in json_data:
                self.knet_print(f"校验pbuf stats字段错误: 获取key:{key}失败")
                self.knet_print(json_data)
                return False
        return True

    def check_stats_keys_exist_all(self, process_json):
        """
            CN_name: 校验json_data里所有stats里的字段是否都有
            AW_desc: 校验json_data里所有stats里的字段是否都有
        """
        check_funcs = [
            self.check_keys_exist_tcp,
            self.check_keys_exist_conn,
            self.check_keys_exist_pkt,
            self.check_keys_exist_abn,
            self.check_keys_exist_mem,
            self.check_keys_exist_pbuf
        ]
        if all(func(process_json) for func in check_funcs):
            return True
        else:
            return False

    @staticmethod
    def get_oldstats(channel: KnetChannel, run_type, pid=None):
        key = f"/knet/stack/{run_type}"
        value = ""
        if pid is not None:
            value = f"{pid}"

        json_data = channel.knet_telemetry_get_item(key, value)
        if json_data is None:
            KnetChannel.knet_print_failed(f"获取{key}信息失败")
            return None

        return json_data


knetTelemetryApi = KnetTelemetryApi()
