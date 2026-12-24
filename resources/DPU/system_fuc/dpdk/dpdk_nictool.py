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
"""网卡工具封装：ethtool / hinicadm3 / tcpdump / tshark / pcap 解析。"""
from __future__ import annotations
import re
import time
from resources.DPU.system_fuc.dpdk.dpdk_api import DpdkChannel, RET_ERR, RET_OK


class Nictool:
    """网卡工具封装：ethtool、hinicadm3、抓包与 pcap 解析。"""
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
                nictool = dpdkApi.Nictool(channel)
        """
        self.channel: DpdkChannel
        self.channel = dpdk_channel

    def ifconfig(self, dev):
        """
            CN_name: 查询网口收包数
            AW_desc: 查询网口 RX packets 计数
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).ifconfig("enp1s0f0")
        """
        retcode = -1
        if dev == "":
            retcode = 1
            retstr = "No device has been input!"
            return retcode, retstr

        # 1. 组装命令
        cmd = r"ifconfig {device}".format(device=dev)
        # 2. 发送命令
        self.channel.dpdk_send_cmd(cmd)
        ret = self.channel.dpdk_recv_output()
        # 3. 提取关键字段然后返回
        pattern = "RX packets"
        pat = pattern
        pattern = r"%s\s+(\S+)" % pat

        ret = re.findall(pattern, ret)
        return int(ret[0])

    def pdump(self, dev, core=4, prefix="dpdk1", filename="/home/dpdk_test/default.pcap"):
        """
            CN_name: 启动pdump抓包
            AW_desc: 启动pdump抓包
            Arg:
                dev
                    desc: 网口名
                    type: str
                core
                    desc: CPU 核列表
                    type: str
                prefix
                    desc: file-prefix
                    type: str
                filename
                    desc: pcap 文件名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).pdump("enp1s0f0", "str", "str", "/home/dpdk_test/default.pcap")
        """
        cmd = r" dpdk-pdump-pistar -l {core} --proc-type=auto --file-prefix={prefix} -- --pdump 'port=0,queue=*,tx-dev={filename}'".format(core=core, prefix=prefix, dev_name=dev, filename=filename)
        self.channel.dpdk_send_cmd(cmd)
        self.channel.dpdk_recv_output()
        time.sleep(1)
        return

    def tcpdump(self, dev, filename="/home/dpdk_test/default.pcap"):
        """
            CN_name: 启动tcpdump抓包
            AW_desc: 启动tcpdump抓包
            Arg:
                dev
                    desc: 网口名
                    type: str
                filename
                    desc: pcap 文件名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).tcpdump("enp1s0f0", "/home/dpdk_test/default.pcap")
        """
        cmd = r" tcpdump -i {dev_name} -w {filename}".format(dev_name=dev, filename=filename)
        self.channel.dpdk_send_cmd(cmd)
        time.sleep(1)
        return

    def tcpdump_close(self):
        """
            CN_name: 停止tcpdump
            AW_desc: 停止tcpdump
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).tcpdump_close()
        """
        cmd = "%c" % 3
        self.channel.dpdk_send_cmd(cmd)
        time.sleep(1)
        return

    def tshark(self, filename="/home/dpdk_test/default.pcap", src=None, dst=None, parameter="ID"):
        """
            CN_name: 解析pcap报文
            AW_desc: 解析pcap报文
            Arg:
                filename
                    desc: pcap 文件名
                    type: str
                src
                    desc: 源方向标志
                    type: str
                dst
                    desc: 目的 MAC
                    type: str
                parameter
                    desc: 附加参数
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).tshark("/home/dpdk_test/default.pcap", "str", "str", "str")
        """
        filter_list = []
        if src:
            filter_list.append(f"eth.src=={src}")
        if dst:
            filter_list.append(f"eth.dst=={dst}")
        filters = " && ".join(filter_list)
        cmd = (
        f'tshark -2 -r "{filename}" -R "{filters}" -V | '
        f'grep --color=never -E "{parameter}:"'
        )
        self.channel.dpdk_send_cmd(cmd)
        ret = self.channel.dpdk_recv_output()
        return ret

    def verify_pkt_is_same(self, dev, filename="/home/dpdk_test/default.pcap"):
        """
            CN_name: 校验收发报文一致
            AW_desc: 校验收发报文一致
            Arg:
                dev
                    desc: 网口名
                    type: str
                filename
                    desc: pcap 文件名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).verify_pkt_is_same("enp1s0f0", "/home/dpdk_test/default.pcap")
        """
        cmd = "%c" % 3
        self.channel.dpdk_send_cmd("cd /home/dpdk_test/")
        self.channel.dpdk_send_cmd("editcap -r {} sent.pcap 1-1".format(filename))
        self.channel.dpdk_send_cmd("editcap -r {} receive.pcap 2-2".format(filename))
        self.channel.dpdk_send_cmd("tshark -r sent.pcap -V > sent_full.txt")
        self.channel.dpdk_send_cmd("tshark -r receive.pcap -V > receive_full.txt")
        self.channel.dpdk_send_cmd("awk '!/Arrival Time|Epoch Time/' sent_full.txt > sent_filtered.txt")
        self.channel.dpdk_send_cmd("awk '!/Arrival Time|Epoch Time/' receive_full.txt > receive_filtered.txt")
        self.channel.dpdk_send_cmd("diff sent_filtered.txt receive_filtered.txt")
        ret = self.channel.dpdk_recv_output()

        if '<' in ret:
            return False
        else:
            return True

    def verify_pkt_is_same_two_port(self, dev, filename1="/home/dpdk_test/default1.pcap", filename2="/home/dpdk_test/default2.pcap"):
        """
            CN_name: 校验双端口报文一致
            AW_desc: 校验双端口报文一致
            Arg:
                dev
                    desc: 网口名
                    type: str
                filename1
                    desc: 第 1 个 pcap 文件名
                    type: str
                filename2
                    desc: 第 2 个 pcap 文件名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).verify_pkt_is_same_two_port("enp1s0f0", "str", "str")
        """
        cmd = "%c" % 3
        self.channel.dpdk_send_cmd("cd /home/dpdk_test/")
        self.channel.dpdk_send_cmd("editcap -r {} sent.pcap 1-1".format(filename1))
        self.channel.dpdk_send_cmd("editcap -r {} receive.pcap 1-1".format(filename2))
        self.channel.dpdk_send_cmd("tshark -r sent.pcap -V > sent_full.txt")
        self.channel.dpdk_send_cmd("tshark -r receive.pcap -V > receive_full.txt")
        self.channel.dpdk_send_cmd("awk '!/Arrival Time|Epoch Time/' sent_full.txt > sent_filtered.txt")
        self.channel.dpdk_send_cmd("awk '!/Arrival Time|Epoch Time/' receive_full.txt > receive_filtered.txt")
        self.channel.dpdk_send_cmd("diff sent_filtered.txt receive_filtered.txt")
        ret = self.channel.dpdk_recv_output()

        if '<' in ret:
            return False
        else:
            return True

    def hinicadm3_counter(self, dev, parameter, pattern="ID-001d:nic_fdir_rss_action_drop:"):
        """
            CN_name: 查询hinicadm计数
            AW_desc: 查询网口 RX packets 计数
            Arg:
                dev
                    desc: 网口名
                    type: str
                parameter
                    desc: 附加参数
                    type: str
                pattern
                    desc: 匹配模式
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).hinicadm3_counter("enp1s0f0", "str", "str")
        """
        # 1. 组装命令
        cmd = r"hinicadm3 counter -i {} {}".format(dev, parameter)
        # 2. 发送命令
        self.channel.dpdk_send_cmd(cmd)
        ret = self.channel.dpdk_recv_output()

        pat = pattern
        pattern = r"%s\s+(\S+)" % pat
        ret = re.findall(pattern, ret)
        return int(ret[0])

    def hinicadm3_table(self, dev="hinic0", inter=None, pattern=None, dotall=False):
        """
            CN_name: 查询hinicadm表项
            AW_desc: 查询hinicadm表项
            Arg:
                dev
                    desc: 网口名
                    type: str
                inter
                    desc: 表项索引
                    type: str
                pattern
                    desc: 匹配模式
                    type: str
                dotall
                    desc: 是否 DOTALL 匹配
                    type: bool
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).hinicadm3_table("enp1s0f0", "str", "str", True)
        """

        cmd = r"hinicadm3 table -i {} {}".format(dev, inter)
        self.channel.dpdk_send_cmd(cmd)
        ret = self.channel.dpdk_recv_output()
        if pattern:
            if dotall:
                ret = re.findall(pattern, ret, re.DOTALL)
            else:
                ret = re.findall(pattern, ret)

        return ret

    def hinicadm3_traffic_bifur(self, iface="enp3s0f0", queue_num=32):
        """
            CN_name: 配置流量分叉
            AW_desc: 配置流量分叉
            Arg:
                iface
                    desc: 网口名
                    type: str
                queue_num
                    desc: 队列号
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).hinicadm3_traffic_bifur("str", 0)
        """
        cmd = r"hinicadm3 traffic_bifur -i {} -t queue  -n {}".format(iface, queue_num)
        self.channel.dpdk_send_cmd(cmd)
        ret = self.channel.dpdk_recv_output()
        return ret

    def ethtool(self, dev, args=""):
        """
            CN_name: 执行ethtool命令
            AW_desc: 执行 ethtool <args> <dev> 并返回回显。
            Arg:
                dev
                    desc: 网口名
                    type: str
                args
                    desc: ethtool 参数
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).ethtool("enp1s0f0", "str")
        """
        return self.channel.dpdk_send_recv("ethtool {} {}".format(args, dev).strip())

    def ethtool_l(self, dev, key="", max_or_cur=None):
        """
            CN_name: 查询队列通道数
            AW_desc: ethtool -l：查询队列通道数，可按 key 取 max/cur。
            Arg:
                dev
                    desc: 网口名
                    type: str
                key
                    desc: 键名
                    type: str
                max_or_cur
                    desc: 取最大值或当前值
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).ethtool_l("enp1s0f0", "str", "str")
        """
        retstr = self.channel.dpdk_send_recv("ethtool -l {}".format(dev))
        retcode = RET_ERR if "No such device" in retstr else RET_OK
        if key and retcode == RET_OK:
            values = re.findall(r"{}:\s*([\w/]+)".format(key), retstr)
            if max_or_cur == "max" and values:
                retstr = values[0]
            elif max_or_cur == "cur" and len(values) > 1:
                retstr = values[1]
            else:
                retcode = -1
        return retcode, retstr

    def ethtool_set_feature(self, dev, feature, state="on"):
        """
            CN_name: 设置网卡特性
            AW_desc: ethtool -K <dev> <feature> on|off。
            Arg:
                dev
                    desc: 网口名
                    type: str
                feature
                    desc: 特性名
                    type: str
                state
                    desc: 开关状态
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).ethtool_set_feature("enp1s0f0", "str", "on")
        """
        ret = self.channel.dpdk_send_recv("ethtool -K {} {} {}".format(dev, feature, state))
        return (RET_ERR if "no such" in ret.lower() or "not found" in ret.lower() else RET_OK), ret

    def ethtool_get_feature(self, dev, feature):
        """
            CN_name: 查询网卡特性
            AW_desc: ethtool -k <dev> 中提取指定 feature 的 on/off。
            Arg:
                dev
                    desc: 网口名
                    type: str
                feature
                    desc: 特性名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).ethtool_get_feature("enp1s0f0", "str")
        """
        ret = self.channel.dpdk_send_recv("ethtool -k {}".format(dev))
        match = re.search(r"{}\s*:\s*(on|off)".format(feature), ret)
        return match.group(1) if match else ""

    def ethtool_get_indirection_table(self, dev):
        """
            CN_name: 查询RSS重定向表
            AW_desc: ethtool -x：查询 RSS 重定向表。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).ethtool_get_indirection_table("enp1s0f0")
        """
        return self.channel.dpdk_send_recv("ethtool -x {}".format(dev))

    def ethtool_get_rss_algorithm(self, dev):
        """
            CN_name: 查询RSS哈希算法
            AW_desc: ethtool -x 中提取 RSS 哈希算法。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).ethtool_get_rss_algorithm("enp1s0f0")
        """
        ret = self.channel.dpdk_send_recv("ethtool -x {}".format(dev))
        match = re.search(r"RSS hash function:\s*(.+)", ret)
        return match.group(1).strip() if match else ""

    def ethtool_set_fec(self, dev, fec):
        """
            CN_name: 设置FEC模式
            AW_desc: ethtool --set-fec <dev> encoding <fec>。
            Arg:
                dev
                    desc: 网口名
                    type: str
                fec
                    desc: FEC 模式
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).ethtool_set_fec("enp1s0f0", "str")
        """
        ret = self.channel.dpdk_send_recv("ethtool --set-fec {} encoding {}".format(dev, fec))
        return (RET_ERR if "Invalid" in ret or "not supported" in ret else RET_OK), ret

    def show_fec(self, dev="hinic0", port=0):
        """
            CN_name: 查询FEC状态
            AW_desc: hinicadm3 fec：查询 FEC 状态。
            Arg:
                dev
                    desc: 网口名
                    type: str
                port
                    desc: 端口号
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).show_fec("enp1s0f0", 0)
        """
        return self.channel.dpdk_send_recv("hinicadm3 fec -i {} -p {}".format(dev, port))

    def set_trust(self, dev, status):
        """
            CN_name: 设置信任模式
            AW_desc: ip link set <dev> trust <on|off>，dev 可带 'vf N' 后缀。
            Arg:
                dev
                    desc: 网口名
                    type: str
                status
                    desc: 状态
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).set_trust("enp1s0f0", "str")
        """
        retstr = self.channel.dpdk_send_recv("ip link set {} trust {}".format(dev, status))
        if "Cannot find device" in retstr or "not complete" in retstr \
                or "Permission denied" in retstr or "command not found" in retstr:
            return RET_ERR
        return RET_OK

    def set_cur_combined_num(self, dev, num):
        """
            CN_name: 设置合并队列数
            AW_desc: ethtool -L <dev> combined <num>。
            Arg:
                dev
                    desc: 网口名
                    type: str
                num
                    desc: 数量
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).set_cur_combined_num("enp1s0f0", 0)
        """
        ret = self.channel.dpdk_send_recv("ethtool -L {} combined {}".format(dev, num))
        return (RET_ERR if "Invalid" in ret or "cannot" in ret else RET_OK), ret

    def get_max_combined_num(self, dev):
        """
            CN_name: 获取最大合并队列数
            AW_desc: ethtool -l 中提取 Combined 的最大值。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).get_max_combined_num("enp1s0f0")
        """
        retcode, retstr = self.ethtool_l(dev, key="Combined", max_or_cur="max")
        return int(retstr) if retcode == RET_OK and str(retstr).isdigit() else -1

    def get_preset_combined_num(self, dev):
        """
            CN_name: 获取当前合并队列数
            AW_desc: ethtool -l 中提取 Combined 的当前值。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).get_preset_combined_num("enp1s0f0")
        """
        retcode, retstr = self.ethtool_l(dev, key="Combined", max_or_cur="cur")
        return int(retstr) if retcode == RET_OK and str(retstr).isdigit() else -1

    def set_rss_table_num(self, dev, num):
        """
            CN_name: 设置RSS表项数
            AW_desc: ethtool -X <dev> equal <num>。
            Arg:
                dev
                    desc: 网口名
                    type: str
                num
                    desc: 数量
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).set_rss_table_num("enp1s0f0", 0)
        """
        ret = self.channel.dpdk_send_recv("ethtool -X {} equal {}".format(dev, num))
        return (RET_ERR if "Invalid" in ret else RET_OK), ret

    def set_cur_ring_dpt(self, dev, rx=1024, tx=1024):
        """
            CN_name: 设置收发环深度
            AW_desc: ethtool -G <dev> rx <rx> tx <tx>。
            Arg:
                dev
                    desc: 网口名
                    type: str
                rx
                    desc: RX 环深度
                    type: int
                tx
                    desc: TX 环深度
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).set_cur_ring_dpt("enp1s0f0", 0, 0)
        """
        ret = self.channel.dpdk_send_recv("ethtool -G {} rx {} tx {}".format(dev, rx, tx))
        return (RET_ERR if "Invalid" in ret else RET_OK), ret

    def hinicadm3_info_log_all(self, dev="hinic0"):
        """
            CN_name: 抓取全量日志
            AW_desc: hinicadm3 log -i <dev> -a：抓取全量日志。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).hinicadm3_info_log_all("enp1s0f0")
        """
        return self.channel.dpdk_send_recv("hinicadm3 log -i {} -a".format(dev))

    def hinicadm3_counter_ipsurx_cs(self, dev="hinic0", pattern="rx_checksum_err_cnt"):
        """
            CN_name: 查询IPSU校验错误计数
            AW_desc: 查询 IPsec/IPSU RX 校验错误计数。
            Arg:
                dev
                    desc: 网口名
                    type: str
                pattern
                    desc: 匹配模式
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).hinicadm3_counter_ipsurx_cs("enp1s0f0", "str")
        """
        ret = self.channel.dpdk_send_recv("hinicadm3 counter -i {} -t 1 -x 66".format(dev))
        match = re.search(r"{}\s*[:=]\s*(\d+)".format(pattern), ret)
        return int(match.group(1)) if match else -1

    def dpdk_nic_get_hinicadm_counter(self, dev, parms=None, key_str=None):
        """
            CN_name: 获取hinicadm计数
            AW_desc: hinicadm3 counter 通用封装，返回匹配到的计数值。
            Arg:
                dev
                    desc: 网口名
                    type: str
                parms
                    desc: 参数
                    type: str
                key_str
                    desc: 键名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).dpdk_nic_get_hinicadm_counter("enp1s0f0", "str", "str")
        """
        cmd = "hinicadm3 counter -i {}".format(dev)
        if parms:
            cmd += " {}".format(parms)
        ret = self.channel.dpdk_send_recv(cmd)
        if key_str:
            matches = re.findall(r"{}\s+(\S+)".format(key_str), ret)
            if matches:
                return int(matches[0])
            return -1
        return ret

    def get_rx_cnt(self, dev):
        """
            CN_name: 获取RX计数
            AW_desc: ethtool -S <dev> 中 RX 包计数列表。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).get_rx_cnt("enp1s0f0")
        """
        return self.channel.dpdk_send_recv("ethtool -S {} | grep rx[0-9]*_packets".format(dev))

    def get_table_mac_info(self, devname, num=0, rule=False, table_type=9):
        """
            CN_name: 查询表项信息
            AW_desc: hinicadm3 table：查询 mac/fdir 表。
            Arg:
                devname
                    desc: 设备名
                    type: str
                num
                    desc: 数量
                    type: int
                rule
                    desc: 规则内容
                    type: bool
                table_type
                    desc: 表类型
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).get_table_mac_info("str", 0, rule, 0)
        """
        if rule and table_type == 9:
            found = re.findall(r"index=*:*\s+(\d+),", rule)
            if found:
                num = found[-1]
        ret = self.channel.dpdk_send_recv(
            "hinicadm3 table -i {} -t {} -x {}".format(devname, table_type, num))
        return (RET_ERR if "Invalid argument" in ret else RET_OK), ret

    def check_fdir(self, info, expect):
        """
            CN_name: 校验fdir结果
            AW_desc: 检查表查询结果中是否包含期望值。
            Arg:
                info
                    desc: 待检查的信息
                    type: str
                expect
                    desc: 期望值
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).check_fdir(info, expect)
        """
        values = expect if isinstance(expect, list) else [expect]
        for value in values:
            if value not in info:
                return RET_ERR, ""
        return RET_OK, ""

    def dpdk_get_tile_counter(self, interface="hinic0", index="21",
                             find_name="rx_unknown_unicast_no_egress"):
        """
            CN_name: 获取tile计数
            AW_desc: 查询 hinicadm3 counter 指定字段（委托给底层通道）。
            Arg:
                interface
                    desc: 网卡接口名
                    type: str
                index
                    desc: 索引
                    type: int
                find_name
                    desc: 字段名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).dpdk_get_tile_counter("str", 0, "str")
        """
        return self.channel.dpdk_get_tile_counter(interface, index, find_name)

    def tcpdump_count(self, filename="/home/dpdk_test/default.pcap"):
        """
            CN_name: 统计pcap报文数
            AW_desc: 统计 pcap 文件中的报文条数。
            Arg:
                filename
                    desc: pcap 文件名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).tcpdump_count("/home/dpdk_test/default.pcap")
        """
        ret = self.channel.dpdk_send_recv("tcpdump -r {} 2>/dev/null | wc -l".format(filename))
        numbers = re.findall(r"\b(\d+)\b", ret)
        return int(numbers[-1]) if numbers else -1

    def pcap_parse_local(self, filename="/home/dpdk_test/default.pcap", parameter="frame.len"):
        """
            CN_name: 解析pcap字段
            AW_desc: 用 tshark 从 pcap 中提取指定字段，返回字符串列表。
            Arg:
                filename
                    desc: pcap 文件名
                    type: str
                parameter
                    desc: 附加参数
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).pcap_parse_local("/home/dpdk_test/default.pcap", "str")
        """
        ret = self.channel.dpdk_send_recv(
            "tshark -r {} -T fields -e {} 2>/dev/null".format(filename, parameter))
        return [line.strip() for line in ret.splitlines() if line.strip()]

    def pcap_parse(self, filename="/home/dpdk_test/default.pcap", parameter="frame.len", filter_str=None):
        """
            CN_name: 带过滤解析pcap
            AW_desc: 带过滤条件的 tshark 字段提取。
            Arg:
                filename
                    desc: pcap 文件名
                    type: str
                parameter
                    desc: 附加参数
                    type: str
                filter_str
                    desc: 过滤表达式
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).pcap_parse("/home/dpdk_test/default.pcap", "str", "str")
        """
        cmd = "tshark -r {} -T fields -e {}".format(filename, parameter)
        if filter_str:
            cmd += " -Y \"{}\"".format(filter_str)
        ret = self.channel.dpdk_send_recv(cmd + " 2>/dev/null", pure_output=True)
        return [line.strip() for line in ret.splitlines() if line.strip()]

    def get_frame_length(self, filename="/home/dpdk_test/default.pcap"):
        """
            CN_name: 获取帧长度
            AW_desc: 从 pcap 中提取报文长度列表。
            Arg:
                filename
                    desc: pcap 文件名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).get_frame_length("/home/dpdk_test/default.pcap")
        """
        return [int(item) for item in self.pcap_parse_local(filename, "frame.len")
                if str(item).isdigit()]

    def get_checksum(self, filename="/home/dpdk_test/default.pcap"):
        """
            CN_name: 获取checksum
            AW_desc: 从 pcap 中提取校验和判定结果（[correct]/[incorrect]）。
            Arg:
                filename
                    desc: pcap 文件名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.Nictool(channel).get_checksum("/home/dpdk_test/default.pcap")
        """
        ret = self.channel.dpdk_send_recv(
            "tshark -r {} -V 2>/dev/null | grep -i -E 'checksum' ".format(filename))
        return re.findall(r"\[(correct|incorrect)\]", ret, re.IGNORECASE)


    def __getattr__(self, name):
        """
            CN_name: 兼容属性访问
            AW_desc: 兼容旧用例：进程等与网卡无关的通用能力回退到 DpdkChannel。
            Arg:
                name
                    desc: 进程名
                    type: str
            Examples:
                import dpdkApi
                getattr(nictool, "get_process_pids")
        """
        channel = self.__dict__.get("channel")
        if channel is not None:
            return getattr(channel, name)
        raise AttributeError(name)
