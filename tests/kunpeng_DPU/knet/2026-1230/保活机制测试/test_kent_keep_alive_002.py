# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

import time

import pytest

from conftest import KeepAliveClock, KeepAliveDemo, KeepAliveIp, KeepAliveTrace
from lib.base import BaseTestCase
from resources.DPU.system_fuc.knet.knet_api import KnetChannel

# 保活机制用例的编排与判定（口径见 knowledge/knet/automation/criteria.md C-18~C-21）
#
# S1 起服务端进程：只有 server 端加 LD_PRELOAD，走 knet 用户态协议栈
# S2 客户端业务口起 tcpdump，再起客户端进程：client 端不加 LD_PRELOAD，走内核协议栈，
#    否则客户端抓不到服务端发来的报文
# S3 等 keep_idle+2*keep_interval+5 秒让双方各发几轮保活，然后断开客户端：
#    KeepAliveIp.delete 删客户端地址 → KeepAliveDemo.disconnect 结束客户端进程（两步都要做）
#    顺序不能反：先 kill 会发 FIN，服务端收到 FIN 就停保活定时器，第三/四阶段不成立
# S4 等 DELETE_WAIT 秒，幂等重删并回读地址条数
#    不能用「输出里有没有 IP」判定：交互通道会回显命令，命令里本来就带 IP
# S5 等 RESTORE_WAIT 秒加回 IP，再起第二个客户端进程（新源端口，替代 S3 被结束的那个），
#    收到它自己的 DATA_END 后停抓包
#
# 抓包按客户端动作切成五段（见 conftest.KeepAliveTrace.analyze）：
#    数据 / 双向保活 / 仅服务端首探测 / 仅服务端重传 / 重连后双向保活
# 通道要 4 条：server、client 进程各占一条，tcpdump 占一条，时刻与 IP 操作必须走第 4 条


class TestKentKeepAlive002(BaseTestCase):
    """
    description: 保活机制测试，修改配置运行成功
    test_case_name: 保活机制测试，修改配置运行成功
    test_case_number: kent_keep_alive_002
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.host1作为server端，在vm1中修改脚本参数，保活时间为10秒，探测间隔时间为3秒，次数为10次，重新编译后，启动保活脚本，LD_PRELOAD=/usr/lib64/libknet_frame.so ./keepalive server
        S2.host2作为client端，启动抓包，启动client后启动保活的客户端脚本（同第一步也需要修改脚本参数） tcpdump -i enp132s0f0 -vvw keepalive.pcap ./keepalive client
        S3.修改保活时间为10秒，探测间隔为3秒，探测次数为10次，在脚本执行到发送保活包时断开客户端
        S4.等待30秒，执行删除客户端ip
        S5.等待50秒，恢复客户端ip，查看抓包结果
    results:
        E1.可启动保活脚本的server端
        E2.可启动保活脚本的client端
        E3.断开正常
        E4.删除成功
        E5.恢复成功，抓包结果为5个阶段 第一阶段为数据传输阶段，无保活包发送（启动服务端及客户端） 第二阶段为无数据阶段，无数据包，客户端及服务端相互有保活包发送（启动客户端及服务端），且保活包发送间隔为10秒 第三阶段为无数据阶段，只有服务端发送保活包（删除客户端进程） 第四阶段为无数据阶段，只有探测包发送，发送间隔为3秒，次数为10次 第五阶段为无数据阶段，重新连接结果同第二阶段
    tags:
        - pistar
    status: enable
    modify_records:
    """

    # 表格 S1-S3 要求的修改后配置: 保活时间 10 秒 / 探测间隔 3 秒 / 探测次数 10 次
    KEEP_IDLE = 10
    KEEP_INTERVAL = 3
    KEEP_COUNT = 10

    # 表格 S4/S5 的等待值
    DELETE_WAIT = 30
    RESTORE_WAIT = 50

    # 阶段二/五的保活包间隔判定容差, 阶段四的探测包间隔容差(criteria.md C-19)
    KEEP_IDLE_TOLERANCE = 1
    KEEP_INTERVAL_TOLERANCE = 0.5

    DATA_PHASE_TIMEOUT = 60

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格为2u8g")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)
        self.client_ops_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_deploy_path = self.server_channel.knet_deploy_path
        self.client_deploy_path = self.client_channel.knet_deploy_path
        self.server_ip = self.server_channel.int_info.ip
        self.client_ip = self.client_channel.int_info.ip
        self.client_dev = self.client_channel.int_info.logic
        self.pcap = self.client_channel.test_path + "kent_keep_alive_002.pcap"

    def test_kent_keep_alive_002(self):
        self.info("S1.host1作为server端，在vm1中修改脚本参数，保活时间为10秒，探测间隔时间为3秒，次数为10次，"
                  "重新编译后，启动保活脚本，LD_PRELOAD=/usr/lib64/libknet_frame.so ./keepalive server")
        # 参数通过 demo 命令行下发, 由 demo 对 SO_KEEPALIVE/TCP_KEEPIDLE/TCP_KEEPINTVL/TCP_KEEPCNT 逐项设置(C-18)
        server_output = KeepAliveDemo.start(
            self.server_channel, "server", self.server_deploy_path, self.server_ip, self.client_ip,
            keep_idle=self.KEEP_IDLE, keep_interval=self.KEEP_INTERVAL, keep_count=self.KEEP_COUNT)

        self.info("E1.可启动保活脚本的server端")
        self.assert_that(server_output).is_not_empty()
        self.assert_that(server_output).contains(KeepAliveDemo.MARKER_SERVER_READY)

        self.info("S2.host2作为client端，启动抓包，启动client后启动保活的客户端脚本（同第一步也需要修改脚本参数） "
                  "tcpdump -i enp132s0f0 -vvw keepalive.pcap ./keepalive client")
        t_start = KeepAliveClock.now(self.client_ops_channel)
        capture_output = self.client_channel2.knet_channel_start_process(
            f"tcpdump -i {self.client_dev} -s 0 -w {self.pcap} 'tcp'", "listening on", wait_time=10)
        client_output = KeepAliveDemo.start(
            self.client_channel, "client", self.client_deploy_path, self.server_ip, self.client_ip,
            keep_idle=self.KEEP_IDLE, keep_interval=self.KEEP_INTERVAL, keep_count=self.KEEP_COUNT,
            wait_time=10)
        _, client_port = KeepAliveDemo.marker_endpoint(
            client_output, KeepAliveDemo.MARKER_CLIENT_READY)

        self.info("E2.可启动保活脚本的client端")
        self.assert_that(capture_output).contains("listening on")
        self.assert_that(client_output).contains(KeepAliveDemo.MARKER_CLIENT_READY)
        self.assert_that(client_port).is_not_none()

        # 数据传输阶段结束的标志, 用于切分阶段一与阶段二
        # 该标记可能在 start() 的等待窗口内就打印出来了, 必须把已取回的输出带进轮询
        found, client_trace = KeepAliveDemo.wait_marker(
            self.client_channel, KeepAliveDemo.MARKER_CLIENT_DATA_END,
            timeout=self.DATA_PHASE_TIMEOUT, initial=client_output)
        self.assert_that(found).is_true()
        t_data_end = KeepAliveDemo.marker_ts(client_trace, KeepAliveDemo.MARKER_CLIENT_DATA_END)
        self.assert_that(t_data_end).is_not_none()

        self.info("S3.修改保活时间为10秒，探测间隔为3秒，探测次数为10次，在脚本执行到发送保活包时断开客户端")
        # C-21: 先等到第二阶段两个方向都出现保活包
        time.sleep(self.KEEP_IDLE + 2 * self.KEEP_INTERVAL + 5)
        # 断开客户端 = ① 删掉客户端地址 ② 结束客户端进程，两步都要做，顺序不能反：
        # 先 kill 的话内核会发 FIN，服务端收到 FIN 就停保活定时器，第三/四阶段不出现（C-18）
        t_before = KeepAliveClock.now(self.client_ops_channel)
        KeepAliveIp.delete(self.client_ops_channel, self.client_ip, self.client_dev)
        t_after = KeepAliveClock.now(self.client_ops_channel)
        # 服务端探测从"客户端地址被删掉"这一刻起无人应答, 断开时刻只按删除动作取
        t_disconnect = (t_before + t_after) / 2.0
        client_left = KeepAliveDemo.disconnect(self.client_ops_channel)

        self.info("E3.断开正常")
        self.assert_that(client_left).is_equal_to(0)

        self.info("S4.等待30秒，执行删除客户端ip")
        time.sleep(self.DELETE_WAIT)
        ip_count = KeepAliveIp.delete(self.client_ops_channel, self.client_ip, self.client_dev)

        self.info("E4.删除成功")
        self.assert_that(ip_count).is_equal_to(0)

        self.info("S5.等待50秒，恢复客户端ip，查看抓包结果")
        time.sleep(self.RESTORE_WAIT)
        t_before = KeepAliveClock.now(self.client_ops_channel)
        ip_count = KeepAliveIp.restore(self.client_ops_channel, self.client_ip, self.client_dev)
        t_after = KeepAliveClock.now(self.client_ops_channel)
        t_restore = (t_before + t_after) / 2.0

        # S3 起的那个客户端进程已在 S3 结束, 这里重新起一个(第二个客户端进程), 它会用新的源端口建新连接
        client_output = KeepAliveDemo.start(
            self.client_channel, "client", self.client_deploy_path, self.server_ip, self.client_ip,
            keep_idle=self.KEEP_IDLE, keep_interval=self.KEEP_INTERVAL, keep_count=self.KEEP_COUNT,
            wait_time=10)
        _, client_port_new = KeepAliveDemo.marker_endpoint(
            client_output, KeepAliveDemo.MARKER_CLIENT_READY)
        # 重连后的数据传输同样要结束, 阶段五从这一刻开始算, 否则数据阶段的 ACK 会被当成保活包
        found, client_trace = KeepAliveDemo.wait_marker(
            self.client_channel, KeepAliveDemo.MARKER_CLIENT_DATA_END,
            timeout=self.DATA_PHASE_TIMEOUT, initial=client_output)
        t_data_end_new = KeepAliveDemo.marker_ts(client_trace, KeepAliveDemo.MARKER_CLIENT_DATA_END)
        # 重连后再收足两轮保活包, 少一个间隔就取不到阶段五的间隔中位数
        time.sleep(2 * self.KEEP_IDLE + 5)

        t_end = KeepAliveClock.now(self.client_ops_channel)
        self.client_channel2.knet_channel_stop_process()
        trace_output = self.client_channel2.knet_send_recv(
            f"tcpdump -r {self.pcap} -tt -nn -v 'tcp'", wait_time=20)
        markers = {
            "server_ip": self.server_ip,
            "client_ip": self.client_ip,
            "client_port": client_port,
            "client_port_new": client_port_new,
            "t_start": t_start,
            "t_data_end": t_data_end,
            "t_disconnect": t_disconnect,
            "t_restore": t_restore,
            "t_data_end_new": t_data_end_new,
            "t_end": t_end,
        }
        trace = KeepAliveTrace.analyze(trace_output, markers, self.KEEP_IDLE, self.KEEP_INTERVAL)

        self.info("E5.恢复成功，抓包结果为5个阶段 第一阶段为数据传输阶段，无保活包发送（启动服务端及客户端） "
                  "第二阶段为无数据阶段，无数据包，客户端及服务端相互有保活包发送（启动客户端及服务端），"
                  "且保活包发送间隔为10秒 第三阶段为无数据阶段，只有服务端发送保活包（删除客户端进程） "
                  "第四阶段为无数据阶段，只有探测包发送，发送间隔为3秒，次数为10次 "
                  "第五阶段为无数据阶段，重新连接结果同第二阶段")
        # 恢复成功: 客户端业务口上重新出现该地址
        self.assert_that(ip_count).is_equal_to(1)
        # 重新连接成功: 新连接的源端口与它自己的数据阶段结束标记都必须拿到
        self.assert_that(client_port_new).is_not_none()
        self.assert_that(t_data_end_new).is_not_none()

        self.assert_that(trace).is_not_none()
        self.assert_that(trace.get("phase_count")).is_equal_to(5)

        # 第一阶段: 数据传输阶段, 有数据报文
        self.assert_that(trace["phase1"]["packets"]).is_greater_than(0)

        # 第二阶段: 无数据, 双方都有保活包, 每个方向的保活周期都约为保活时间
        # 一个周期里有探测包 + 对端 ACK(相隔 0.3~0.5 秒), 故看周期首包间隔(s2c_cycle), 不看相邻包间隔
        self.assert_that(trace["phase2"]["directions"]).is_equal_to(["c2s", "s2c"])
        self.assert_that(trace["phase2"]["s2c_cycle"]).is_not_none()
        self.assert_that(trace["phase2"]["s2c_cycle"]).is_between(
            self.KEEP_IDLE - self.KEEP_IDLE_TOLERANCE, self.KEEP_IDLE + self.KEEP_IDLE_TOLERANCE)
        self.assert_that(trace["phase2"]["c2s_cycle"]).is_not_none()
        self.assert_that(trace["phase2"]["c2s_cycle"]).is_between(
            self.KEEP_IDLE - self.KEEP_IDLE_TOLERANCE, self.KEEP_IDLE + self.KEEP_IDLE_TOLERANCE)

        # 第三阶段: 只有服务端发送保活包(首探测)
        self.assert_that(trace["phase3"]["directions"]).is_equal_to(["s2c"])
        self.assert_that(trace["phase3"]["packets"]).is_greater_than_or_equal_to(1)

        # 第四阶段: 只有探测包, 间隔约为探测间隔, 阶段三+四的探测总数等于探测次数
        self.assert_that(trace["phase4"]["s2c_median"]).is_not_none()
        self.assert_that(trace["phase4"]["s2c_median"]).is_between(
            self.KEEP_INTERVAL - self.KEEP_INTERVAL_TOLERANCE,
            self.KEEP_INTERVAL + self.KEEP_INTERVAL_TOLERANCE)
        self.assert_that(trace["server_probe_total"]).is_equal_to(self.KEEP_COUNT)

        # 第五阶段: 重新连接后同第二阶段
        self.assert_that(trace["phase5"]["directions"]).is_equal_to(["c2s", "s2c"])
        self.assert_that(trace["phase5"]["s2c_cycle"]).is_not_none()
        self.assert_that(trace["phase5"]["s2c_cycle"]).is_between(
            self.KEEP_IDLE - self.KEEP_IDLE_TOLERANCE, self.KEEP_IDLE + self.KEEP_IDLE_TOLERANCE)
        self.assert_that(trace["phase5"]["c2s_cycle"]).is_not_none()
        self.assert_that(trace["phase5"]["c2s_cycle"]).is_between(
            self.KEEP_IDLE - self.KEEP_IDLE_TOLERANCE, self.KEEP_IDLE + self.KEEP_IDLE_TOLERANCE)

    def teardown_method(self):
        # C-20: 先恢复客户端地址, 再结束进程与关通道, 否则下一轮用例连不上客户端
        KeepAliveIp.ensure_restored(self.client_ops_channel, self.client_dev, self.client_ip)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
        self.client_ops_channel.knet_channel_close()
